import argparse
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from takeout_analysis.anomaly import detect_all_anomalies  # noqa: E402


def parse_args() -> argparse.Namespace:
    """解析规则异常检测脚本的命令行参数。"""
    parser = argparse.ArgumentParser(description="Detect rule-based anomalies.")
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
        help="Directory where metric reports and anomaly reports are stored.",
    )

    return parser.parse_args()


def main() -> None:
    """执行三类规则异常检测，并打印异常数量。"""
    args = parse_args()
    anomaly_tables = detect_all_anomalies(
        processed_dir=args.processed_dir,
        reports_dir=args.reports_dir,
    )

    print(f"order_anomalies: {len(anomaly_tables['order_anomalies'])}")
    print(f"merchant_anomalies: {len(anomaly_tables['merchant_anomalies'])}")
    print(f"daily_anomalies: {len(anomaly_tables['daily_anomalies'])}")


if __name__ == "__main__":
    main()
