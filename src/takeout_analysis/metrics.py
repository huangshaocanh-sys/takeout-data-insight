import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


TABLE_NAMES = ["users", "merchants", "riders", "orders", "refunds", "reviews"]
METRICS_OUTPUT_FILES = {
    "global_metrics": "metrics_summary.json",
    "daily_metrics": "daily_metrics.csv",
    "merchant_metrics": "merchant_metrics.csv",
    "user_metrics": "user_metrics.csv",
}


def _safe_divide(numerator: float, denominator: float) -> float:
    """执行标量除法，分母为 0 或结果非法时返回 0。"""
    if denominator == 0 or pd.isna(denominator):
        return 0.0

    result = numerator / denominator
    if pd.isna(result) or np.isinf(result):
        return 0.0

    return float(result)


def _safe_divide_series(numerator: pd.Series, denominator: pd.Series) -> pd.Series:
    """执行向量化除法，分母为 0 或结果非法时返回 0。"""
    denominator_without_zero = denominator.replace(0, np.nan)
    result = numerator / denominator_without_zero

    return result.replace([np.inf, -np.inf], np.nan).fillna(0.0).astype(float)


def _to_datetime_if_present(df: pd.DataFrame, column: str) -> None:
    """如果字段存在，就原地转换为 datetime。"""
    if column in df.columns:
        df[column] = pd.to_datetime(df[column], errors="coerce")


def _to_numeric_if_present(df: pd.DataFrame, column: str) -> None:
    """如果字段存在，就原地转换为 numeric。"""
    if column in df.columns:
        df[column] = pd.to_numeric(df[column], errors="coerce")


def _prepare_loaded_table(table_name: str, df: pd.DataFrame) -> pd.DataFrame:
    """对读取后的 cleaned 表补充指标计算需要的基础类型转换。"""
    prepared = df.copy()

    datetime_columns = {
        "users": ["register_time"],
        "merchants": ["open_time"],
        "riders": ["join_time"],
        "orders": ["order_time"],
        "refunds": ["refund_time"],
        "reviews": ["review_time"],
    }
    numeric_columns = {
        "users": ["age"],
        "merchants": ["avg_price"],
        "orders": ["pay_amount", "delivery_fee", "discount_amount", "delivery_minutes"],
        "refunds": ["refund_amount"],
        "reviews": ["rating"],
    }

    for column in datetime_columns.get(table_name, []):
        _to_datetime_if_present(prepared, column)
    for column in numeric_columns.get(table_name, []):
        _to_numeric_if_present(prepared, column)

    return prepared


def _refund_order_summary(refunds: pd.DataFrame) -> pd.DataFrame:
    """按 order_id 聚合退款记录，得到订单粒度的退款次数和退款标记。"""
    if refunds.empty:
        return pd.DataFrame(columns=["order_id", "refund_count", "has_refund_record"])

    summary = (
        refunds.dropna(subset=["order_id"])
        .groupby("order_id", as_index=False)
        .agg(refund_count=("refund_id", "size"))
    )
    summary["has_refund_record"] = True

    return summary


def _review_order_summary(reviews: pd.DataFrame) -> pd.DataFrame:
    """按 order_id 聚合评价记录，得到订单粒度的平均评分。"""
    if reviews.empty:
        return pd.DataFrame(columns=["order_id", "rating"])

    return (
        reviews.dropna(subset=["order_id"])
        .groupby("order_id", as_index=False)
        .agg(rating=("rating", "mean"))
    )


def _orders_with_refund_flags(tables: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """将退款记录合并到订单表，并生成统一的退款订单标记。"""
    orders = tables["orders"].copy()
    refund_summary = _refund_order_summary(tables["refunds"])
    orders = orders.merge(refund_summary, on="order_id", how="left")
    orders["refund_count"] = orders["refund_count"].fillna(0).astype(int)
    orders["has_refund_record"] = orders["has_refund_record"].eq(True)
    orders["is_refund_order"] = orders["status"].eq("refunded") | orders["has_refund_record"]

    return orders


def _add_completed_helpers(df: pd.DataFrame) -> pd.DataFrame:
    """为指标聚合补充完成订单标记、GMV 金额和完成订单均值字段。"""
    enriched = df.copy()
    enriched["is_completed"] = enriched["status"].eq("completed")
    enriched["is_cancelled"] = enriched["status"].eq("cancelled")
    enriched["completed_gmv"] = enriched["pay_amount"].where(enriched["is_completed"], 0.0)
    enriched["completed_pay_amount"] = enriched["pay_amount"].where(enriched["is_completed"])
    enriched["completed_delivery_minutes"] = enriched["delivery_minutes"].where(
        enriched["is_completed"]
    )

    return enriched


def _serialize_metric_value(value: Any) -> Any:
    """将 numpy/pandas 标量转换为 JSON 友好的 Python 标量。"""
    if pd.isna(value):
        return None
    if isinstance(value, np.integer):
        return int(value)
    if isinstance(value, np.floating):
        return float(value)

    return value


def load_processed_tables(processed_dir: Path) -> dict[str, pd.DataFrame]:
    """读取 cleaned_users、cleaned_merchants、cleaned_riders、cleaned_orders、cleaned_refunds、cleaned_reviews。

    Args:
        processed_dir: 清洗后 CSV 文件所在目录，通常为 data/processed。

    Returns:
        以原始表名为键、DataFrame 为值的字典。

    Raises:
        FileNotFoundError: 当任一 cleaned_*.csv 文件不存在时抛出。
    """
    processed_dir = Path(processed_dir)
    tables = {}

    for table_name in TABLE_NAMES:
        csv_path = processed_dir / f"cleaned_{table_name}.csv"
        if not csv_path.is_file():
            raise FileNotFoundError(
                f"Missing processed table file for '{table_name}': {csv_path}"
            )
        tables[table_name] = _prepare_loaded_table(table_name, pd.read_csv(csv_path))

    return tables


def calculate_global_metrics(tables: dict[str, pd.DataFrame]) -> dict:
    """计算订单规模、履约、退款、GMV、配送和评价相关的全局指标。"""
    orders = _orders_with_refund_flags(tables)
    reviews = tables["reviews"]
    completed_orders_df = orders[orders["status"].eq("completed")]

    total_orders = int(len(orders))
    completed_orders = int(len(completed_orders_df))
    cancelled_orders = int(orders["status"].eq("cancelled").sum())
    refunded_orders = int(orders["is_refund_order"].sum())
    review_count = int(len(reviews))

    metrics = {
        "total_orders": total_orders,
        "completed_orders": completed_orders,
        "cancelled_orders": cancelled_orders,
        "refunded_orders": refunded_orders,
        "cancel_rate": _safe_divide(cancelled_orders, total_orders),
        "refund_rate": _safe_divide(refunded_orders, completed_orders),
        "total_gmv": float(completed_orders_df["pay_amount"].sum()),
        "average_order_amount": float(completed_orders_df["pay_amount"].mean())
        if completed_orders
        else 0.0,
        "average_delivery_minutes": float(completed_orders_df["delivery_minutes"].mean())
        if completed_orders
        else 0.0,
        "review_count": review_count,
        "average_rating": float(reviews["rating"].mean()) if review_count else 0.0,
    }

    return {key: _serialize_metric_value(value) for key, value in metrics.items()}


def calculate_daily_metrics(tables: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """按订单日期聚合订单数、GMV、取消率、退款率和平均配送时长。"""
    orders = _add_completed_helpers(_orders_with_refund_flags(tables))
    output_columns = [
        "date",
        "order_count",
        "completed_order_count",
        "cancelled_order_count",
        "refund_order_count",
        "gmv",
        "avg_order_amount",
        "cancel_rate",
        "refund_rate",
        "avg_delivery_minutes",
    ]
    if orders.empty:
        return pd.DataFrame(columns=output_columns)

    orders["date"] = orders["order_time"].dt.strftime("%Y-%m-%d")
    daily = (
        orders.dropna(subset=["date"])
        .groupby("date", as_index=False)
        .agg(
            order_count=("order_id", "size"),
            completed_order_count=("is_completed", "sum"),
            cancelled_order_count=("is_cancelled", "sum"),
            refund_order_count=("is_refund_order", "sum"),
            gmv=("completed_gmv", "sum"),
            avg_order_amount=("completed_pay_amount", "mean"),
            avg_delivery_minutes=("completed_delivery_minutes", "mean"),
        )
    )
    daily["avg_order_amount"] = daily["avg_order_amount"].fillna(0.0)
    daily["avg_delivery_minutes"] = daily["avg_delivery_minutes"].fillna(0.0)
    daily["cancel_rate"] = _safe_divide_series(daily["cancelled_order_count"], daily["order_count"])
    daily["refund_rate"] = _safe_divide_series(
        daily["refund_order_count"],
        daily["completed_order_count"],
    )

    return daily[output_columns].sort_values("date").reset_index(drop=True)


def calculate_merchant_metrics(tables: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """按商家聚合订单数、GMV、退款率、平均评分和平均配送时长。"""
    orders = _add_completed_helpers(_orders_with_refund_flags(tables))
    merchants = tables["merchants"][["merchant_id", "category", "city"]].copy()
    review_summary = _review_order_summary(tables["reviews"])
    output_columns = [
        "merchant_id",
        "category",
        "city",
        "order_count",
        "completed_order_count",
        "gmv",
        "avg_order_amount",
        "refund_order_count",
        "refund_rate",
        "avg_rating",
        "avg_delivery_minutes",
    ]
    if orders.empty:
        return pd.DataFrame(columns=output_columns)

    merged = orders.merge(merchants, on="merchant_id", how="left")
    merged = merged.merge(review_summary, on="order_id", how="left")
    merchant_metrics = (
        merged.groupby(["merchant_id", "category", "city"], as_index=False, dropna=False)
        .agg(
            order_count=("order_id", "size"),
            completed_order_count=("is_completed", "sum"),
            gmv=("completed_gmv", "sum"),
            avg_order_amount=("completed_pay_amount", "mean"),
            refund_order_count=("is_refund_order", "sum"),
            avg_rating=("rating", "mean"),
            avg_delivery_minutes=("completed_delivery_minutes", "mean"),
        )
        .sort_values("merchant_id")
        .reset_index(drop=True)
    )
    merchant_metrics["avg_order_amount"] = merchant_metrics["avg_order_amount"].fillna(0.0)
    merchant_metrics["avg_delivery_minutes"] = merchant_metrics["avg_delivery_minutes"].fillna(0.0)
    merchant_metrics["refund_rate"] = _safe_divide_series(
        merchant_metrics["refund_order_count"],
        merchant_metrics["completed_order_count"],
    )

    return merchant_metrics[output_columns]


def calculate_user_metrics(tables: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """按用户聚合订单数、完成订单数、GMV、退款次数和平均评分。"""
    orders = _add_completed_helpers(_orders_with_refund_flags(tables))
    users = tables["users"][["user_id", "gender", "age", "city"]].copy()
    review_summary = _review_order_summary(tables["reviews"])
    output_columns = [
        "user_id",
        "gender",
        "age",
        "city",
        "order_count",
        "completed_order_count",
        "gmv",
        "avg_order_amount",
        "refund_count",
        "avg_rating",
    ]
    if orders.empty:
        return pd.DataFrame(columns=output_columns)

    merged = orders.merge(users, on="user_id", how="left")
    merged = merged.merge(review_summary, on="order_id", how="left")
    user_metrics = (
        merged.groupby(["user_id", "gender", "age", "city"], as_index=False, dropna=False)
        .agg(
            order_count=("order_id", "size"),
            completed_order_count=("is_completed", "sum"),
            gmv=("completed_gmv", "sum"),
            avg_order_amount=("completed_pay_amount", "mean"),
            refund_count=("is_refund_order", "sum"),
            avg_rating=("rating", "mean"),
        )
        .sort_values("user_id")
        .reset_index(drop=True)
    )
    user_metrics["avg_order_amount"] = user_metrics["avg_order_amount"].fillna(0.0)

    return user_metrics[output_columns]


def calculate_all_metrics(processed_dir: Path, reports_dir: Path) -> dict[str, object]:
    """读取 cleaned 数据，计算全部指标并保存到 reports 目录。

    Args:
        processed_dir: cleaned_*.csv 文件所在目录。
        reports_dir: 指标报表输出目录。

    Returns:
        包含全局指标字典、每日指标表、商家指标表和用户指标表的字典。
    """
    reports_dir = Path(reports_dir)
    reports_dir.mkdir(parents=True, exist_ok=True)

    tables = load_processed_tables(processed_dir)
    global_metrics = calculate_global_metrics(tables)
    daily_metrics = calculate_daily_metrics(tables)
    merchant_metrics = calculate_merchant_metrics(tables)
    user_metrics = calculate_user_metrics(tables)

    with (reports_dir / METRICS_OUTPUT_FILES["global_metrics"]).open(
        "w",
        encoding="utf-8",
    ) as file:
        json.dump(global_metrics, file, ensure_ascii=False, indent=2)
    daily_metrics.to_csv(reports_dir / METRICS_OUTPUT_FILES["daily_metrics"], index=False)
    merchant_metrics.to_csv(reports_dir / METRICS_OUTPUT_FILES["merchant_metrics"], index=False)
    user_metrics.to_csv(reports_dir / METRICS_OUTPUT_FILES["user_metrics"], index=False)

    return {
        "global_metrics": global_metrics,
        "daily_metrics": daily_metrics,
        "merchant_metrics": merchant_metrics,
        "user_metrics": user_metrics,
    }
