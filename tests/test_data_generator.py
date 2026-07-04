import pandas as pd

from takeout_analysis.data_generator import generate_all


EXPECTED_TABLES = {"users", "merchants", "riders", "orders", "refunds", "reviews"}


def test_generate_all_creates_six_tables_and_csv_files(tmp_path):
    """生成结果应包含 6 张表，并将对应 CSV 写入 raw_dir。"""
    raw_dir = tmp_path / "raw"
    tables = generate_all(seed=42, n_orders=200, raw_dir=raw_dir)

    assert set(tables) == EXPECTED_TABLES
    for table_name in EXPECTED_TABLES:
        assert (raw_dir / f"{table_name}.csv").is_file()


def test_orders_have_unique_ids_and_valid_foreign_keys(tmp_path):
    """订单主键应唯一，且用户、商家、骑手外键都来自对应主表。"""
    tables = generate_all(seed=42, n_orders=300, raw_dir=tmp_path / "raw")
    orders = tables["orders"]

    assert orders["order_id"].is_unique
    assert orders["user_id"].isin(tables["users"]["user_id"]).all()
    assert orders["merchant_id"].isin(tables["merchants"]["merchant_id"]).all()
    assert orders["rider_id"].isin(tables["riders"]["rider_id"]).all()


def test_generated_amounts_and_ratings_are_valid(tmp_path):
    """支付金额、退款金额和评分应满足基础业务约束。"""
    tables = generate_all(seed=42, n_orders=500, raw_dir=tmp_path / "raw")
    orders = tables["orders"]
    refunds = tables["refunds"]
    reviews = tables["reviews"]

    assert (orders["pay_amount"] >= 0).all()

    refund_orders = refunds.merge(
        orders[["order_id", "pay_amount"]],
        on="order_id",
        how="left",
    )
    assert (refund_orders["refund_amount"] <= refund_orders["pay_amount"]).all()

    assert reviews["rating"].between(1, 5).all()


def test_generate_all_is_reproducible_with_fixed_seed(tmp_path):
    """固定 seed 和订单数量时，多次生成的表内容应完全一致。"""
    first = generate_all(seed=7, n_orders=120, raw_dir=tmp_path / "raw_first")
    second = generate_all(seed=7, n_orders=120, raw_dir=tmp_path / "raw_second")

    for table_name in EXPECTED_TABLES:
        pd.testing.assert_frame_equal(first[table_name], second[table_name])
