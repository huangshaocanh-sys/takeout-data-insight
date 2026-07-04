import json

import numpy as np
import pandas as pd
import pytest

from takeout_analysis.metrics import (
    calculate_all_metrics,
    calculate_daily_metrics,
    calculate_global_metrics,
    calculate_merchant_metrics,
    calculate_user_metrics,
)


TABLE_NAMES = ["users", "merchants", "riders", "orders", "refunds", "reviews"]


@pytest.fixture
def small_tables():
    """构造可手工校验的指标测试数据。"""
    return {
        "users": pd.DataFrame(
            {
                "user_id": ["U1", "U2"],
                "gender": ["female", "male"],
                "age": [28, 35],
                "city": ["上海", "杭州"],
            }
        ),
        "merchants": pd.DataFrame(
            {
                "merchant_id": ["M1", "M2"],
                "category": ["快餐", "奶茶"],
                "city": ["上海", "杭州"],
            }
        ),
        "riders": pd.DataFrame({"rider_id": ["R1"], "city": ["上海"], "level": ["gold"]}),
        "orders": pd.DataFrame(
            {
                "order_id": ["O1", "O2", "O3", "O4"],
                "user_id": ["U1", "U1", "U2", "U2"],
                "merchant_id": ["M1", "M1", "M2", "M2"],
                "rider_id": ["R1", "R1", "R1", "R1"],
                "order_time": pd.to_datetime(
                    [
                        "2025-01-01 10:00:00",
                        "2025-01-01 11:00:00",
                        "2025-01-01 12:00:00",
                        "2025-01-02 10:00:00",
                    ]
                ),
                "pay_amount": [100.0, 50.0, 80.0, 40.0],
                "delivery_fee": [5.0, 4.0, 6.0, 3.0],
                "discount_amount": [10.0, 0.0, 5.0, 0.0],
                "status": ["completed", "cancelled", "refunded", "completed"],
                "delivery_minutes": [30.0, 0.0, 40.0, 20.0],
            }
        ),
        "refunds": pd.DataFrame(
            {
                "refund_id": ["F1"],
                "order_id": ["O4"],
                "refund_time": pd.to_datetime(["2025-01-02 12:00:00"]),
                "refund_amount": [10.0],
            }
        ),
        "reviews": pd.DataFrame(
            {
                "review_id": ["V1", "V2"],
                "order_id": ["O1", "O4"],
                "rating": [5, 3],
                "review_time": pd.to_datetime(["2025-01-01 13:00:00", "2025-01-02 13:00:00"]),
            }
        ),
    }


def test_calculate_global_metrics_on_small_tables(small_tables):
    """全局指标应在手工数据上得到可验证结果。"""
    metrics = calculate_global_metrics(small_tables)

    assert metrics["total_orders"] == 4
    assert metrics["completed_orders"] == 2
    assert metrics["cancelled_orders"] == 1
    assert metrics["refunded_orders"] == 2
    assert metrics["total_gmv"] == 140.0
    assert metrics["average_order_amount"] == 70.0
    assert metrics["average_delivery_minutes"] == 25.0
    assert metrics["review_count"] == 2
    assert metrics["average_rating"] == 4.0


def test_global_cancel_rate_and_refund_rate_are_correct(small_tables):
    """取消率和退款率应按指定分母计算。"""
    metrics = calculate_global_metrics(small_tables)

    assert metrics["cancel_rate"] == pytest.approx(0.25)
    assert metrics["refund_rate"] == pytest.approx(1.0)


def test_daily_metrics_contains_date_field(small_tables):
    """每日指标应包含 date 字段。"""
    daily_metrics = calculate_daily_metrics(small_tables)

    assert "date" in daily_metrics.columns
    assert daily_metrics["date"].tolist() == ["2025-01-01", "2025-01-02"]


def test_merchant_metrics_contains_merchant_id_and_gmv(small_tables):
    """商家指标应包含 merchant_id 和 gmv。"""
    merchant_metrics = calculate_merchant_metrics(small_tables)

    assert {"merchant_id", "gmv"}.issubset(merchant_metrics.columns)
    assert merchant_metrics.loc[merchant_metrics["merchant_id"] == "M1", "gmv"].iloc[0] == 100.0


def test_user_metrics_contains_user_id_and_order_count(small_tables):
    """用户指标应包含 user_id 和 order_count。"""
    user_metrics = calculate_user_metrics(small_tables)

    assert {"user_id", "order_count"}.issubset(user_metrics.columns)
    assert user_metrics.loc[user_metrics["user_id"] == "U1", "order_count"].iloc[0] == 2


def test_division_by_zero_does_not_return_inf(small_tables):
    """没有完成订单时，除零指标不应产生 inf。"""
    tables = {table_name: dataframe.copy() for table_name, dataframe in small_tables.items()}
    tables["orders"]["status"] = ["cancelled", "cancelled", "cancelled", "cancelled"]

    global_metrics = calculate_global_metrics(tables)
    daily_metrics = calculate_daily_metrics(tables)
    merchant_metrics = calculate_merchant_metrics(tables)

    assert global_metrics["refund_rate"] == 0.0
    for dataframe in [daily_metrics, merchant_metrics]:
        numeric_values = dataframe.select_dtypes(include=[np.number]).to_numpy()
        assert not np.isinf(numeric_values).any()


def test_calculate_all_metrics_writes_report_files(tmp_path, small_tables):
    """calculate_all_metrics 应输出 4 个 reports 文件。"""
    processed_dir = tmp_path / "processed"
    reports_dir = tmp_path / "reports"
    processed_dir.mkdir()

    for table_name in TABLE_NAMES:
        small_tables[table_name].to_csv(processed_dir / f"cleaned_{table_name}.csv", index=False)

    result = calculate_all_metrics(processed_dir=processed_dir, reports_dir=reports_dir)

    assert (reports_dir / "metrics_summary.json").is_file()
    assert (reports_dir / "daily_metrics.csv").is_file()
    assert (reports_dir / "merchant_metrics.csv").is_file()
    assert (reports_dir / "user_metrics.csv").is_file()
    assert set(result) == {
        "global_metrics",
        "daily_metrics",
        "merchant_metrics",
        "user_metrics",
    }

    with (reports_dir / "metrics_summary.json").open(encoding="utf-8") as file:
        saved_metrics = json.load(file)
    assert saved_metrics["total_orders"] == 4
