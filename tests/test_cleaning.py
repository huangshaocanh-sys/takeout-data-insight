from pathlib import Path

import pandas as pd
import pytest

from takeout_analysis.cleaning import clean_all, clean_orders, load_raw_tables
from takeout_analysis.data_generator import generate_all


def test_clean_orders_deduplicates_order_id():
    """重复 order_id 应保留第一条。"""
    orders = pd.DataFrame(
        {
            "order_id": ["O1", "O1", "O2"],
            "user_id": ["U1", "U2", "U3"],
            "merchant_id": ["M1", "M2", "M3"],
            "rider_id": ["R1", "R2", "R3"],
            "order_time": ["2025-01-01 10:00:00"] * 3,
            "pay_amount": [10, 20, 30],
            "delivery_fee": [3, 4, 5],
            "discount_amount": [1, 2, 3],
            "status": ["completed", "paid", "completed"],
            "delivery_minutes": [30, 40, 50],
        }
    )

    cleaned = clean_orders(orders)

    assert cleaned["order_id"].tolist() == ["O1", "O2"]
    assert cleaned.loc[0, "user_id"] == "U1"


def test_clean_orders_marks_invalid_amount_delivery_time_and_status():
    """非法金额、配送时长和状态应只标记，不删除。"""
    orders = pd.DataFrame(
        {
            "order_id": ["O1", "O2", "O3"],
            "user_id": ["U1", "U2", "U3"],
            "merchant_id": ["M1", "M2", "M3"],
            "rider_id": ["R1", "R2", "R3"],
            "order_time": ["2025-01-01 10:00:00"] * 3,
            "pay_amount": [-1, 20, 30],
            "delivery_fee": [3, 4, 5],
            "discount_amount": [0, 2, 3],
            "status": ["completed", "unknown", "completed"],
            "delivery_minutes": [30, 0, -5],
        }
    )

    cleaned = clean_orders(orders)

    assert cleaned.loc[0, "is_amount_invalid"]
    assert cleaned.loc[1, "is_delivery_time_invalid"]
    assert cleaned.loc[2, "is_delivery_time_invalid"]
    assert cleaned.loc[1, "is_status_invalid"]
    assert len(cleaned) == 3


def test_clean_orders_converts_time_field_to_datetime():
    """订单时间字段应转换为 datetime。"""
    orders = pd.DataFrame(
        {
            "order_id": ["O1"],
            "user_id": ["U1"],
            "merchant_id": ["M1"],
            "rider_id": ["R1"],
            "order_time": ["2025-01-01 10:00:00"],
            "pay_amount": ["10.5"],
            "delivery_fee": ["3.0"],
            "discount_amount": ["1.0"],
            "status": ["completed"],
            "delivery_minutes": ["30"],
        }
    )

    cleaned = clean_orders(orders)

    assert pd.api.types.is_datetime64_any_dtype(cleaned["order_time"])


def test_clean_all_writes_cleaned_csv_files(tmp_path):
    """clean_all 应输出 6 个 cleaned_*.csv 文件。"""
    raw_dir = tmp_path / "raw"
    processed_dir = tmp_path / "processed"
    generate_all(seed=42, n_orders=50, raw_dir=raw_dir)

    tables = clean_all(raw_dir=raw_dir, processed_dir=processed_dir)

    assert set(tables) == {"users", "merchants", "riders", "orders", "refunds", "reviews"}
    for table_name in tables:
        assert (processed_dir / f"cleaned_{table_name}.csv").is_file()


def test_load_raw_tables_raises_clear_error_when_file_missing(tmp_path):
    """任一原始表不存在时，应抛出带表名和路径的清晰异常。"""
    raw_dir = tmp_path / "raw"
    raw_dir.mkdir()
    (raw_dir / "users.csv").write_text("user_id,gender,age,city,register_time\n", encoding="utf-8")

    with pytest.raises(FileNotFoundError, match=r"Missing raw table file for 'merchants'"):
        load_raw_tables(raw_dir)
