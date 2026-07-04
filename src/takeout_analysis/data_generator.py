from pathlib import Path

import numpy as np
import pandas as pd


TABLE_COLUMNS = {
    "users": ["user_id", "gender", "age", "city", "register_time"],
    "merchants": ["merchant_id", "category", "city", "avg_price", "open_time"],
    "riders": ["rider_id", "city", "level", "join_time"],
    "orders": [
        "order_id",
        "user_id",
        "merchant_id",
        "rider_id",
        "order_time",
        "pay_amount",
        "delivery_fee",
        "discount_amount",
        "status",
        "delivery_minutes",
    ],
    "refunds": ["refund_id", "order_id", "refund_time", "refund_amount", "reason"],
    "reviews": ["review_id", "order_id", "rating", "comment_tag", "review_time"],
}

CITIES = ["北京", "上海", "广州", "深圳", "杭州", "成都", "武汉", "南京"]
GENDERS = ["male", "female", "unknown"]
MERCHANT_CATEGORIES = ["快餐", "奶茶", "烧烤", "川湘菜", "轻食", "面食", "甜品"]
RIDER_LEVELS = ["bronze", "silver", "gold", "platinum"]
ORDER_STATUSES = ["created", "paid", "completed", "cancelled", "refunded"]
REFUND_REASONS = ["商家缺货", "配送超时", "用户取消", "餐品问题", "其他"]
COMMENT_TAGS = ["满意", "配送快", "口味好", "包装差", "配送慢", "一般"]


def _entity_count(n_orders: int, ratio: float) -> int:
    """根据订单数量推导实体数量，并保证有订单时至少生成 1 条实体记录。"""
    if n_orders == 0:
        return 0
    return max(1, int(round(n_orders * ratio)))


def _id_values(prefix: str, count: int, width: int = 6) -> list[str]:
    """生成稳定、唯一、可读的业务主键。"""
    return [f"{prefix}{index:0{width}d}" for index in range(1, count + 1)]


def _random_datetime_strings(
    rng: np.random.Generator,
    count: int,
    start: str,
    end: str,
) -> list[str]:
    """在指定时间范围内生成可复现的秒级时间字符串。"""
    if count == 0:
        return []

    start_second = pd.Timestamp(start).value // 10**9
    end_second = pd.Timestamp(end).value // 10**9
    seconds = rng.integers(start_second, end_second, size=count)

    return pd.to_datetime(seconds, unit="s").strftime("%Y-%m-%d %H:%M:%S").tolist()


def _empty_table(name: str) -> pd.DataFrame:
    """按固定字段创建空表，保证小样本或零订单场景下结构稳定。"""
    return pd.DataFrame(columns=TABLE_COLUMNS[name])


def _generate_users(rng: np.random.Generator, n_users: int) -> pd.DataFrame:
    """生成用户表，包含用户基础画像和注册时间。"""
    if n_users == 0:
        return _empty_table("users")

    return pd.DataFrame(
        {
            "user_id": _id_values("U", n_users),
            "gender": rng.choice(GENDERS, size=n_users, p=[0.48, 0.48, 0.04]),
            "age": rng.integers(18, 66, size=n_users),
            "city": rng.choice(CITIES, size=n_users),
            "register_time": _random_datetime_strings(
                rng,
                n_users,
                start="2023-01-01 00:00:00",
                end="2025-12-31 23:59:59",
            ),
        }
    )


def _generate_merchants(rng: np.random.Generator, n_merchants: int) -> pd.DataFrame:
    """生成商家表，包含品类、城市、人均价格和开店时间。"""
    if n_merchants == 0:
        return _empty_table("merchants")

    return pd.DataFrame(
        {
            "merchant_id": _id_values("M", n_merchants),
            "category": rng.choice(MERCHANT_CATEGORIES, size=n_merchants),
            "city": rng.choice(CITIES, size=n_merchants),
            "avg_price": np.round(rng.uniform(15, 120, size=n_merchants), 2),
            "open_time": _random_datetime_strings(
                rng,
                n_merchants,
                start="2021-01-01 00:00:00",
                end="2025-12-31 23:59:59",
            ),
        }
    )


def _generate_riders(rng: np.random.Generator, n_riders: int) -> pd.DataFrame:
    """生成骑手表，包含骑手所在城市、等级和加入时间。"""
    if n_riders == 0:
        return _empty_table("riders")

    return pd.DataFrame(
        {
            "rider_id": _id_values("R", n_riders),
            "city": rng.choice(CITIES, size=n_riders),
            "level": rng.choice(RIDER_LEVELS, size=n_riders, p=[0.35, 0.35, 0.22, 0.08]),
            "join_time": _random_datetime_strings(
                rng,
                n_riders,
                start="2022-01-01 00:00:00",
                end="2025-12-31 23:59:59",
            ),
        }
    )


def _generate_orders(
    rng: np.random.Generator,
    n_orders: int,
    users: pd.DataFrame,
    merchants: pd.DataFrame,
    riders: pd.DataFrame,
) -> pd.DataFrame:
    """生成订单表，并保证订单外键来自用户、商家和骑手主表。"""
    if n_orders == 0:
        return _empty_table("orders")

    statuses = rng.choice(
        ORDER_STATUSES,
        size=n_orders,
        p=[0.03, 0.12, 0.70, 0.08, 0.07],
    )
    pay_amount = np.round(rng.gamma(shape=2.8, scale=18.0, size=n_orders) + 8, 2)
    delivery_fee = np.round(rng.uniform(2, 12, size=n_orders), 2)
    max_discount = np.minimum(pay_amount * 0.4, 30)
    discount_amount = np.round(rng.uniform(0, max_discount, size=n_orders), 2)
    delivery_minutes = rng.integers(15, 76, size=n_orders)
    delivery_minutes = np.where(
        np.isin(statuses, ["created", "paid", "cancelled"]),
        0,
        delivery_minutes,
    )

    return pd.DataFrame(
        {
            "order_id": _id_values("O", n_orders, width=8),
            "user_id": rng.choice(users["user_id"], size=n_orders),
            "merchant_id": rng.choice(merchants["merchant_id"], size=n_orders),
            "rider_id": rng.choice(riders["rider_id"], size=n_orders),
            "order_time": _random_datetime_strings(
                rng,
                n_orders,
                start="2025-01-01 00:00:00",
                end="2025-12-31 23:59:59",
            ),
            "pay_amount": pay_amount,
            "delivery_fee": delivery_fee,
            "discount_amount": discount_amount,
            "status": statuses,
            "delivery_minutes": delivery_minutes,
        }
    )


def _generate_refunds(rng: np.random.Generator, orders: pd.DataFrame) -> pd.DataFrame:
    """从 completed/refunded 订单中抽取一部分生成退款表。"""
    eligible_orders = orders[orders["status"].isin(["completed", "refunded"])].copy()
    if eligible_orders.empty:
        return _empty_table("refunds")

    n_refunds = min(len(eligible_orders), int(round(len(orders) * 0.08)))
    if n_refunds == 0:
        return _empty_table("refunds")

    selected_positions = rng.choice(eligible_orders.index.to_numpy(), size=n_refunds, replace=False)
    selected_orders = eligible_orders.loc[selected_positions].reset_index(drop=True)
    refund_amount = np.round(
        selected_orders["pay_amount"].to_numpy() * rng.uniform(0.2, 1.0, size=n_refunds),
        2,
    )
    refund_amount = np.minimum(refund_amount, selected_orders["pay_amount"].to_numpy())
    refund_times = pd.to_datetime(selected_orders["order_time"]) + pd.to_timedelta(
        rng.integers(30, 7 * 24 * 60, size=n_refunds),
        unit="m",
    )

    return pd.DataFrame(
        {
            "refund_id": _id_values("F", n_refunds),
            "order_id": selected_orders["order_id"],
            "refund_time": refund_times.dt.strftime("%Y-%m-%d %H:%M:%S"),
            "refund_amount": refund_amount,
            "reason": rng.choice(REFUND_REASONS, size=n_refunds),
        }
    )


def _generate_reviews(rng: np.random.Generator, orders: pd.DataFrame) -> pd.DataFrame:
    """从 completed 订单中抽取一部分生成评价表。"""
    completed_orders = orders[orders["status"] == "completed"].copy()
    if completed_orders.empty:
        return _empty_table("reviews")

    n_reviews = min(len(completed_orders), int(round(len(completed_orders) * 0.35)))
    if n_reviews == 0:
        return _empty_table("reviews")

    selected_positions = rng.choice(completed_orders.index.to_numpy(), size=n_reviews, replace=False)
    selected_orders = completed_orders.loc[selected_positions].reset_index(drop=True)
    review_times = pd.to_datetime(selected_orders["order_time"]) + pd.to_timedelta(
        rng.integers(30, 14 * 24 * 60, size=n_reviews),
        unit="m",
    )

    return pd.DataFrame(
        {
            "review_id": _id_values("V", n_reviews),
            "order_id": selected_orders["order_id"],
            "rating": rng.integers(1, 6, size=n_reviews),
            "comment_tag": rng.choice(COMMENT_TAGS, size=n_reviews),
            "review_time": review_times.dt.strftime("%Y-%m-%d %H:%M:%S"),
        }
    )


def generate_all(seed: int, n_orders: int, raw_dir: Path) -> dict[str, pd.DataFrame]:
    """生成第一阶段模拟原始数据并保存为 CSV。

    Args:
        seed: 传入 numpy.random.default_rng 的随机种子，用于保证结果可复现。
        n_orders: 要生成的订单数量。
        raw_dir: CSV 输出目录，通常为项目内的 data/raw。

    Returns:
        以表名为键、DataFrame 为值的字典，包含 users、merchants、riders、
        orders、refunds 和 reviews 六张表。

    Raises:
        ValueError: 当 n_orders 为负数时抛出。
    """
    if n_orders < 0:
        raise ValueError("n_orders must be greater than or equal to 0")

    raw_dir = Path(raw_dir)
    raw_dir.mkdir(parents=True, exist_ok=True)

    rng = np.random.default_rng(seed)
    users = _generate_users(rng, _entity_count(n_orders, 0.20))
    merchants = _generate_merchants(rng, _entity_count(n_orders, 0.02))
    riders = _generate_riders(rng, _entity_count(n_orders, 0.03))
    orders = _generate_orders(rng, n_orders, users, merchants, riders)
    refunds = _generate_refunds(rng, orders)
    reviews = _generate_reviews(rng, orders)

    tables = {
        "users": users,
        "merchants": merchants,
        "riders": riders,
        "orders": orders,
        "refunds": refunds,
        "reviews": reviews,
    }

    for table_name, dataframe in tables.items():
        dataframe.to_csv(raw_dir / f"{table_name}.csv", index=False)

    return tables
