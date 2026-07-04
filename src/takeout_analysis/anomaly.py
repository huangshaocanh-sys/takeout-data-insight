from pathlib import Path

import numpy as np
import pandas as pd


ORDER_ANOMALY_COLUMNS = [
    "order_id",
    "user_id",
    "merchant_id",
    "rider_id",
    "order_time",
    "pay_amount",
    "delivery_minutes",
    "status",
    "anomaly_reason",
]
MERCHANT_ANOMALY_COLUMNS = [
    "merchant_id",
    "category",
    "city",
    "order_count",
    "gmv",
    "refund_rate",
    "avg_rating",
    "avg_delivery_minutes",
    "anomaly_reason",
]
DAILY_ANOMALY_COLUMNS = [
    "date",
    "order_count",
    "gmv",
    "cancel_rate",
    "refund_rate",
    "anomaly_reason",
]
ANOMALY_OUTPUT_FILES = {
    "order_anomalies": "anomaly_orders.csv",
    "merchant_anomalies": "anomaly_merchants.csv",
    "daily_anomalies": "anomaly_daily.csv",
}


def _numeric_series(df: pd.DataFrame, column: str) -> pd.Series:
    """读取数值字段，缺失或非法值转为 NaN，inf 也按 NaN 处理。"""
    if column not in df.columns:
        return pd.Series(np.nan, index=df.index, dtype="float64")

    return pd.to_numeric(df[column], errors="coerce").replace([np.inf, -np.inf], np.nan)


def _bool_series(df: pd.DataFrame, column: str) -> pd.Series:
    """读取布尔标记字段，兼容 CSV 中的 bool、数字和字符串。"""
    if column not in df.columns:
        return pd.Series(False, index=df.index, dtype="bool")

    series = df[column]
    if pd.api.types.is_bool_dtype(series):
        return series.fillna(False).astype(bool)
    if pd.api.types.is_numeric_dtype(series):
        return series.fillna(0).ne(0)

    return series.fillna("").astype(str).str.lower().isin({"true", "1", "yes", "y"})


def _safe_threshold(series: pd.Series, method: str, quantile: float | None = None) -> float:
    """计算分位数或均值加标准差阈值，无法计算时返回 inf。"""
    valid_values = series.dropna()
    if valid_values.empty:
        return float("inf")

    if method == "quantile":
        threshold = valid_values.quantile(quantile)
    elif method == "mean_plus_2std":
        standard_deviation = valid_values.std()
        if pd.isna(standard_deviation):
            return float("inf")
        threshold = valid_values.mean() + 2 * standard_deviation
    else:
        raise ValueError(f"Unsupported threshold method: {method}")

    if pd.isna(threshold) or np.isinf(threshold):
        return float("inf")

    return float(threshold)


def _append_reason(reasons: pd.Series, condition: pd.Series, reason: str) -> pd.Series:
    """按布尔条件追加异常原因，多条原因使用分号拼接。"""
    condition = condition.fillna(False).astype(bool)
    updated = np.where(
        condition & reasons.eq(""),
        reason,
        np.where(condition, reasons + ";" + reason, reasons),
    )

    return pd.Series(updated, index=reasons.index, dtype="object")


def _select_output_columns(df: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    """按指定字段输出，缺失字段补为空值，保证空结果也有稳定表头。"""
    output = df.copy()
    for column in columns:
        if column not in output.columns:
            output[column] = pd.NA

    return output[columns].reset_index(drop=True)


def _read_required_csv(path: Path, label: str) -> pd.DataFrame:
    """读取必需 CSV 文件，缺失时抛出清晰异常。"""
    if not path.is_file():
        raise FileNotFoundError(f"Missing required {label} file: {path}")

    return pd.read_csv(path)


def detect_order_anomalies(orders: pd.DataFrame) -> pd.DataFrame:
    """检测订单级异常，包含高金额、长配送、优惠异常和清洗阶段标记异常。"""
    if orders.empty:
        return pd.DataFrame(columns=ORDER_ANOMALY_COLUMNS)

    detected = orders.copy()
    detected["pay_amount"] = _numeric_series(detected, "pay_amount")
    detected["delivery_minutes"] = _numeric_series(detected, "delivery_minutes")
    detected["discount_amount"] = _numeric_series(detected, "discount_amount")
    if "order_time" in detected.columns:
        detected["order_time"] = pd.to_datetime(detected["order_time"], errors="coerce")

    pay_amount_threshold = _safe_threshold(detected["pay_amount"], method="quantile", quantile=0.99)
    delivery_time_threshold = _safe_threshold(
        detected["delivery_minutes"],
        method="quantile",
        quantile=0.95,
    )

    reasons = pd.Series("", index=detected.index, dtype="object")
    reasons = _append_reason(reasons, detected["pay_amount"].gt(pay_amount_threshold), "high_amount")
    reasons = _append_reason(
        reasons,
        detected["delivery_minutes"].gt(delivery_time_threshold),
        "long_delivery_time",
    )
    reasons = _append_reason(
        reasons,
        detected["discount_amount"].gt(detected["pay_amount"]),
        "discount_gt_pay",
    )
    reasons = _append_reason(reasons, _bool_series(detected, "is_amount_invalid"), "invalid_amount")
    reasons = _append_reason(
        reasons,
        _bool_series(detected, "is_delivery_time_invalid"),
        "invalid_delivery_time",
    )
    reasons = _append_reason(reasons, _bool_series(detected, "is_status_invalid"), "invalid_status")

    anomalies = detected.loc[reasons.ne("")].copy()
    anomalies["anomaly_reason"] = reasons.loc[reasons.ne("")]

    return _select_output_columns(anomalies, ORDER_ANOMALY_COLUMNS)


def detect_merchant_anomalies(merchant_metrics: pd.DataFrame) -> pd.DataFrame:
    """检测商家级异常，包含高退款率、低评分和慢配送商家。"""
    if merchant_metrics.empty:
        return pd.DataFrame(columns=MERCHANT_ANOMALY_COLUMNS)

    detected = merchant_metrics.copy()
    detected["refund_rate"] = _numeric_series(detected, "refund_rate")
    detected["avg_rating"] = _numeric_series(detected, "avg_rating")
    detected["order_count"] = _numeric_series(detected, "order_count")
    detected["avg_delivery_minutes"] = _numeric_series(detected, "avg_delivery_minutes")
    detected["gmv"] = _numeric_series(detected, "gmv")

    refund_rate_threshold = _safe_threshold(detected["refund_rate"], method="mean_plus_2std")
    delivery_time_threshold = _safe_threshold(
        detected["avg_delivery_minutes"],
        method="mean_plus_2std",
    )

    reasons = pd.Series("", index=detected.index, dtype="object")
    reasons = _append_reason(
        reasons,
        detected["refund_rate"].gt(refund_rate_threshold),
        "high_refund_rate",
    )
    reasons = _append_reason(
        reasons,
        detected["avg_rating"].lt(3) & detected["order_count"].ge(20),
        "low_rating_with_enough_orders",
    )
    reasons = _append_reason(
        reasons,
        detected["avg_delivery_minutes"].gt(delivery_time_threshold),
        "slow_delivery_merchant",
    )

    anomalies = detected.loc[reasons.ne("")].copy()
    anomalies["anomaly_reason"] = reasons.loc[reasons.ne("")]

    return _select_output_columns(anomalies, MERCHANT_ANOMALY_COLUMNS)


def detect_daily_anomalies(daily_metrics: pd.DataFrame) -> pd.DataFrame:
    """检测日期级异常，包含订单量暴跌、高取消率和高退款率。"""
    if daily_metrics.empty:
        return pd.DataFrame(columns=DAILY_ANOMALY_COLUMNS)

    detected = daily_metrics.copy()
    if "date" in detected.columns:
        detected["date"] = pd.to_datetime(detected["date"], errors="coerce")
        detected = detected.sort_values("date").reset_index(drop=True)

    detected["order_count"] = _numeric_series(detected, "order_count")
    detected["gmv"] = _numeric_series(detected, "gmv")
    detected["cancel_rate"] = _numeric_series(detected, "cancel_rate")
    detected["refund_rate"] = _numeric_series(detected, "refund_rate")

    order_rolling_mean = detected["order_count"].rolling(window=7, min_periods=1).mean()
    cancel_rolling_mean = detected["cancel_rate"].rolling(window=7, min_periods=1).mean()
    cancel_rolling_std = detected["cancel_rate"].rolling(window=7, min_periods=1).std().fillna(0)
    refund_rolling_mean = detected["refund_rate"].rolling(window=7, min_periods=1).mean()
    refund_rolling_std = detected["refund_rate"].rolling(window=7, min_periods=1).std().fillna(0)

    reasons = pd.Series("", index=detected.index, dtype="object")
    reasons = _append_reason(
        reasons,
        detected["order_count"].lt(order_rolling_mean * 0.5),
        "low_order_count",
    )
    reasons = _append_reason(
        reasons,
        detected["cancel_rate"].gt(cancel_rolling_mean + 2 * cancel_rolling_std),
        "high_cancel_rate",
    )
    reasons = _append_reason(
        reasons,
        detected["refund_rate"].gt(refund_rolling_mean + 2 * refund_rolling_std),
        "high_refund_rate",
    )

    anomalies = detected.loc[reasons.ne("")].copy()
    anomalies["anomaly_reason"] = reasons.loc[reasons.ne("")]
    if "date" in anomalies.columns:
        anomalies["date"] = anomalies["date"].dt.strftime("%Y-%m-%d")

    return _select_output_columns(anomalies, DAILY_ANOMALY_COLUMNS)


def detect_all_anomalies(processed_dir: Path, reports_dir: Path) -> dict[str, pd.DataFrame]:
    """读取 cleaned_orders 和指标报表，检测异常并输出三类异常 CSV。

    Args:
        processed_dir: cleaned_orders.csv 所在目录。
        reports_dir: daily_metrics.csv、merchant_metrics.csv 和 user_metrics.csv 所在目录，
            同时也是异常 CSV 输出目录。

    Returns:
        包含订单、商家和日期异常 DataFrame 的字典。
    """
    processed_dir = Path(processed_dir)
    reports_dir = Path(reports_dir)
    reports_dir.mkdir(parents=True, exist_ok=True)

    orders = _read_required_csv(processed_dir / "cleaned_orders.csv", "processed orders")
    daily_metrics = _read_required_csv(reports_dir / "daily_metrics.csv", "daily metrics")
    merchant_metrics = _read_required_csv(reports_dir / "merchant_metrics.csv", "merchant metrics")
    _read_required_csv(reports_dir / "user_metrics.csv", "user metrics")

    anomaly_tables = {
        "order_anomalies": detect_order_anomalies(orders),
        "merchant_anomalies": detect_merchant_anomalies(merchant_metrics),
        "daily_anomalies": detect_daily_anomalies(daily_metrics),
    }

    for table_name, dataframe in anomaly_tables.items():
        dataframe.to_csv(reports_dir / ANOMALY_OUTPUT_FILES[table_name], index=False)

    return anomaly_tables
