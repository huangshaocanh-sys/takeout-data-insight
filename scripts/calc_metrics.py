import argparse
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from takeout_analysis.metrics import METRICS_OUTPUT_FILES, calculate_all_metrics  # noqa: E402


def parse_args() -> argparse.Namespace:
    """解析指标统计脚本的命令行参数。"""
    parser = argparse.ArgumentParser(description="Calculate takeout platform metrics.")
    parser.add_argument(
        "--processed-dir",
        type=Path,
        default=Path("data/processed"),
        help="Directory where cleaned CSV files are stored.",
    )
    parser.add_argument(
        "--reports-dir",
        type=Path,
        default=Path("reports"),
        help="Directory where metric reports are saved.",
    )

    return parser.parse_args()


def main() -> None:
    """计算全部指标，打印报表路径和核心全局指标。"""
    args = parse_args()
    result = calculate_all_metrics(
        processed_dir=args.processed_dir,
        reports_dir=args.reports_dir,
    )
    global_metrics = result["global_metrics"]

    print("Report files:")
    for filename in METRICS_OUTPUT_FILES.values():
        print(f"- {args.reports_dir / filename}")

    print("Global metrics:")
    for metric_name in [
        "total_orders",
        "completed_orders",
        "cancelled_orders",
        "refunded_orders",
        "cancel_rate",
        "refund_rate",
        "total_gmv",
        "average_order_amount",
        "average_delivery_minutes",
        "review_count",
        "average_rating",
    ]:
        print(f"- {metric_name}: {global_metrics[metric_name]}")


if __name__ == "__main__":
    main()
