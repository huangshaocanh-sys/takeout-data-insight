import pandas as pd

from takeout_analysis.anomaly import (
    detect_all_anomalies,
    detect_daily_anomalies,
    detect_merchant_anomalies,
    detect_order_anomalies,
)


def _base_orders(count: int = 100) -> pd.DataFrame:
    """构造稳定的订单异常检测基础数据。"""
    return pd.DataFrame(
        {
            "order_id": [f"O{i:03d}" for i in range(count)],
            "user_id": ["U1"] * count,
            "merchant_id": ["M1"] * count,
            "rider_id": ["R1"] * count,
            "order_time": ["2025-01-01 10:00:00"] * count,
            "pay_amount": [10.0] * count,
            "delivery_minutes": [20.0] * count,
            "discount_amount": [0.0] * count,
            "status": ["completed"] * count,
            "is_amount_invalid": [False] * count,
            "is_delivery_time_invalid": [False] * count,
            "is_status_invalid": [False] * count,
        }
    )


def test_high_amount_order_is_marked():
    """超高金额订单应标记 high_amount。"""
    orders = _base_orders()
    high_amount_order = orders.iloc[[0]].copy()
    high_amount_order["order_id"] = ["O999"]
    high_amount_order["pay_amount"] = [1000.0]
    orders = pd.concat([orders, high_amount_order], ignore_index=True)

    anomalies = detect_order_anomalies(orders)
    reason = anomalies.loc[anomalies["order_id"] == "O999", "anomaly_reason"].iloc[0]

    assert "high_amount" in reason


def test_long_delivery_time_order_is_marked():
    """超长配送时间订单应标记 long_delivery_time。"""
    orders = _base_orders()
    long_delivery_order = orders.iloc[[0]].copy()
    long_delivery_order["order_id"] = ["O998"]
    long_delivery_order["delivery_minutes"] = [300.0]
    orders = pd.concat([orders, long_delivery_order], ignore_index=True)

    anomalies = detect_order_anomalies(orders)
    reason = anomalies.loc[anomalies["order_id"] == "O998", "anomaly_reason"].iloc[0]

    assert "long_delivery_time" in reason


def test_discount_greater_than_pay_is_marked():
    """优惠金额大于支付金额时应标记 discount_gt_pay。"""
    orders = _base_orders(1)
    orders.loc[0, "discount_amount"] = 20.0

    anomalies = detect_order_anomalies(orders)

    assert anomalies.loc[0, "anomaly_reason"] == "discount_gt_pay"


def test_high_refund_rate_merchant_is_marked():
    """退款率显著高于整体商家的商家应标记 high_refund_rate。"""
    merchant_metrics = pd.DataFrame(
        {
            "merchant_id": [f"M{i:02d}" for i in range(11)],
            "category": ["快餐"] * 11,
            "city": ["上海"] * 11,
            "order_count": [30] * 11,
            "gmv": [1000.0] * 11,
            "refund_rate": [0.0] * 10 + [1.0],
            "avg_rating": [4.5] * 11,
            "avg_delivery_minutes": [30.0] * 11,
        }
    )

    anomalies = detect_merchant_anomalies(merchant_metrics)
    reason = anomalies.loc[anomalies["merchant_id"] == "M10", "anomaly_reason"].iloc[0]

    assert "high_refund_rate" in reason


def test_low_rating_with_enough_orders_merchant_is_marked():
    """评分低且订单数足够的商家应标记 low_rating_with_enough_orders。"""
    merchant_metrics = pd.DataFrame(
        {
            "merchant_id": ["M1", "M2"],
            "category": ["快餐", "奶茶"],
            "city": ["上海", "杭州"],
            "order_count": [25, 5],
            "gmv": [1000.0, 200.0],
            "refund_rate": [0.1, 0.1],
            "avg_rating": [2.8, 2.5],
            "avg_delivery_minutes": [30.0, 30.0],
        }
    )

    anomalies = detect_merchant_anomalies(merchant_metrics)

    assert anomalies["merchant_id"].tolist() == ["M1"]
    assert anomalies.loc[0, "anomaly_reason"] == "low_rating_with_enough_orders"


def test_daily_low_order_count_is_marked():
    """日期订单量暴跌应标记 low_order_count。"""
    daily_metrics = pd.DataFrame(
        {
            "date": pd.date_range("2025-01-01", periods=8, freq="D").strftime("%Y-%m-%d"),
            "order_count": [100, 100, 100, 100, 100, 100, 100, 10],
            "gmv": [1000.0] * 8,
            "cancel_rate": [0.1] * 8,
            "refund_rate": [0.1] * 8,
        }
    )

    anomalies = detect_daily_anomalies(daily_metrics)

    assert anomalies.loc[0, "date"] == "2025-01-08"
    assert anomalies.loc[0, "anomaly_reason"] == "low_order_count"


def test_detect_all_anomalies_writes_three_csv_files(tmp_path):
    """detect_all_anomalies 应输出 3 个异常 CSV。"""
    processed_dir = tmp_path / "processed"
    reports_dir = tmp_path / "reports"
    processed_dir.mkdir()
    reports_dir.mkdir()

    orders = _base_orders()
    orders.loc[0, "discount_amount"] = 20.0
    orders.to_csv(processed_dir / "cleaned_orders.csv", index=False)

    daily_metrics = pd.DataFrame(
        {
            "date": pd.date_range("2025-01-01", periods=8, freq="D").strftime("%Y-%m-%d"),
            "order_count": [100, 100, 100, 100, 100, 100, 100, 10],
            "gmv": [1000.0] * 8,
            "cancel_rate": [0.1] * 8,
            "refund_rate": [0.1] * 8,
        }
    )
    merchant_metrics = pd.DataFrame(
        {
            "merchant_id": ["M1"],
            "category": ["快餐"],
            "city": ["上海"],
            "order_count": [25],
            "gmv": [1000.0],
            "refund_rate": [0.1],
            "avg_rating": [2.8],
            "avg_delivery_minutes": [30.0],
        }
    )
    user_metrics = pd.DataFrame({"user_id": ["U1"], "order_count": [1]})
    daily_metrics.to_csv(reports_dir / "daily_metrics.csv", index=False)
    merchant_metrics.to_csv(reports_dir / "merchant_metrics.csv", index=False)
    user_metrics.to_csv(reports_dir / "user_metrics.csv", index=False)

    result = detect_all_anomalies(processed_dir=processed_dir, reports_dir=reports_dir)

    assert (reports_dir / "anomaly_orders.csv").is_file()
    assert (reports_dir / "anomaly_merchants.csv").is_file()
    assert (reports_dir / "anomaly_daily.csv").is_file()
    assert set(result) == {"order_anomalies", "merchant_anomalies", "daily_anomalies"}


def test_empty_inputs_do_not_crash():
    """空输入应返回空异常表，而不是抛出异常。"""
    order_anomalies = detect_order_anomalies(pd.DataFrame())
    merchant_anomalies = detect_merchant_anomalies(pd.DataFrame())
    daily_anomalies = detect_daily_anomalies(pd.DataFrame())

    assert order_anomalies.empty
    assert merchant_anomalies.empty
    assert daily_anomalies.empty
    assert "anomaly_reason" in order_anomalies.columns
    assert "anomaly_reason" in merchant_anomalies.columns
    assert "anomaly_reason" in daily_anomalies.columns
