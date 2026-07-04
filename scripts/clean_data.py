import argparse
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from takeout_analysis.cleaning import clean_all  # noqa: E402


def parse_args() -> argparse.Namespace:
    """解析清洗脚本的命令行参数。"""
    parser = argparse.ArgumentParser(description="Clean raw takeout platform CSV data.")
    parser.add_argument(
        "--raw-dir",
        type=Path,
        default=Path("data/raw"),
        help="Directory where raw CSV files are stored.",
    )
    parser.add_argument(
        "--processed-dir",
        type=Path,
        default=Path("data/processed"),
        help="Directory where cleaned CSV files are saved.",
    )

    return parser.parse_args()


def main() -> None:
    """清洗 6 张原始 CSV 表，并打印每张清洗后表的行数和保存路径。"""
    args = parse_args()
    tables = clean_all(raw_dir=args.raw_dir, processed_dir=args.processed_dir)

    for table_name, dataframe in tables.items():
        csv_path = args.processed_dir / f"cleaned_{table_name}.csv"
        print(f"cleaned_{table_name}: {len(dataframe)} rows -> {csv_path}")


if __name__ == "__main__":
    main()
