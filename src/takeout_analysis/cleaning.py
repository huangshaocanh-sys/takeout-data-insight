from pathlib import Path

import pandas as pd


TABLE_NAMES = ["users", "merchants", "riders", "orders", "refunds", "reviews"]
VALID_ORDER_STATUSES = {"created", "paid", "completed", "cancelled", "refunded"}


def _drop_empty_ids(df: pd.DataFrame, id_column: str) -> pd.DataFrame:
    """删除主键为空的记录，并按主键保留第一条记录。"""
    cleaned = df.copy()
    id_values = cleaned[id_column]
    has_id = id_values.notna() & id_values.astype(str).str.strip().ne("")

    return cleaned.loc[has_id].drop_duplicates(subset=id_column, keep="first").reset_index(drop=True)


def _to_datetime(series: pd.Series) -> pd.Series:
    """将字段转换为 pandas datetime，无法解析的值转为 NaT。"""
    return pd.to_datetime(series, errors="coerce")


def _to_float(series: pd.Series) -> pd.Series:
    """将字段转换为 float，无法解析的值转为 NaN。"""
    return pd.to_numeric(series, errors="coerce").astype(float)


def _to_integer(series: pd.Series) -> pd.Series:
    """将字段转换为 pandas nullable integer，无法解析的值转为 NA。"""
    numeric_values = pd.to_numeric(series, errors="coerce")

    return numeric_values.round().astype("Int64")


def load_raw_tables(raw_dir: Path) -> dict[str, pd.DataFrame]:
    """读取 users、merchants、riders、orders、refunds、reviews 六张原始 CSV 表。

    Args:
        raw_dir: 原始 CSV 文件所在目录，通常为 data/raw。

    Returns:
        以表名为键、DataFrame 为值的字典。

    Raises:
        FileNotFoundError: 当任一必需原始 CSV 文件不存在时抛出。
    """
    raw_dir = Path(raw_dir)
    tables = {}

    for table_name in TABLE_NAMES:
        csv_path = raw_dir / f"{table_name}.csv"
        if not csv_path.is_file():
            raise FileNotFoundError(f"Missing raw table file for '{table_name}': {csv_path}")
        tables[table_name] = pd.read_csv(csv_path)

    return tables


def clean_users(df: pd.DataFrame) -> pd.DataFrame:
    """清洗 users 表，处理 user_id、age 和 register_time 字段。"""
    cleaned = _drop_empty_ids(df, "user_id")
    cleaned["age"] = _to_integer(cleaned["age"])
    cleaned["is_age_invalid"] = cleaned["age"].lt(0) | cleaned["age"].gt(100)
    cleaned["register_time"] = _to_datetime(cleaned["register_time"])

    return cleaned


def clean_merchants(df: pd.DataFrame) -> pd.DataFrame:
    """清洗 merchants 表，处理 merchant_id、avg_price 和 open_time 字段。"""
    cleaned = _drop_empty_ids(df, "merchant_id")
    cleaned["avg_price"] = _to_float(cleaned["avg_price"])
    cleaned["is_avg_price_invalid"] = cleaned["avg_price"].lt(0)
    cleaned["open_time"] = _to_datetime(cleaned["open_time"])

    return cleaned


def clean_riders(df: pd.DataFrame) -> pd.DataFrame:
    """清洗 riders 表，处理 rider_id 去重和 join_time 类型转换。"""
    cleaned = _drop_empty_ids(df, "rider_id")
    cleaned["join_time"] = _to_datetime(cleaned["join_time"])

    return cleaned


def clean_orders(df: pd.DataFrame) -> pd.DataFrame:
    """清洗 orders 表，转换金额和时间字段，并标记非法金额、配送时长和状态。"""
    cleaned = _drop_empty_ids(df, "order_id")
    cleaned["order_time"] = _to_datetime(cleaned["order_time"])
    cleaned["pay_amount"] = _to_float(cleaned["pay_amount"])
    cleaned["delivery_fee"] = _to_float(cleaned["delivery_fee"])
    cleaned["discount_amount"] = _to_float(cleaned["discount_amount"])
    cleaned["delivery_minutes"] = _to_float(cleaned["delivery_minutes"])

    cleaned["is_amount_invalid"] = cleaned["pay_amount"].lt(0)
    cleaned["is_delivery_time_invalid"] = cleaned["delivery_minutes"].le(0)
    cleaned["is_discount_invalid"] = cleaned["discount_amount"].lt(0) | cleaned[
        "discount_amount"
    ].gt(cleaned["pay_amount"])
    cleaned["is_status_invalid"] = ~cleaned["status"].isin(VALID_ORDER_STATUSES)

    return cleaned


def clean_refunds(df: pd.DataFrame) -> pd.DataFrame:
    """清洗 refunds 表，处理 refund_id、refund_time 和 refund_amount 字段。"""
    cleaned = _drop_empty_ids(df, "refund_id")
    cleaned["refund_time"] = _to_datetime(cleaned["refund_time"])
    cleaned["refund_amount"] = _to_float(cleaned["refund_amount"])
    cleaned["is_refund_amount_invalid"] = cleaned["refund_amount"].lt(0)

    return cleaned


def clean_reviews(df: pd.DataFrame) -> pd.DataFrame:
    """清洗 reviews 表，处理 review_id、review_time 和 rating 字段。"""
    cleaned = _drop_empty_ids(df, "review_id")
    cleaned["review_time"] = _to_datetime(cleaned["review_time"])
    cleaned["rating"] = _to_integer(cleaned["rating"])
    cleaned["is_rating_invalid"] = ~cleaned["rating"].between(1, 5)

    return cleaned


def clean_all(raw_dir: Path, processed_dir: Path) -> dict[str, pd.DataFrame]:
    """读取 raw 数据，清洗后写入 data/processed 下的 cleaned_*.csv 文件。

    Args:
        raw_dir: 原始 CSV 文件目录。
        processed_dir: 清洗后 CSV 文件输出目录。

    Returns:
        以原始表名为键、清洗后 DataFrame 为值的字典。
    """
    processed_dir = Path(processed_dir)
    processed_dir.mkdir(parents=True, exist_ok=True)

    raw_tables = load_raw_tables(raw_dir)
    cleaned_tables = {
        "users": clean_users(raw_tables["users"]),
        "merchants": clean_merchants(raw_tables["merchants"]),
        "riders": clean_riders(raw_tables["riders"]),
        "orders": clean_orders(raw_tables["orders"]),
        "refunds": clean_refunds(raw_tables["refunds"]),
        "reviews": clean_reviews(raw_tables["reviews"]),
    }

    for table_name, dataframe in cleaned_tables.items():
        dataframe.to_csv(processed_dir / f"cleaned_{table_name}.csv", index=False)

    return cleaned_tables
