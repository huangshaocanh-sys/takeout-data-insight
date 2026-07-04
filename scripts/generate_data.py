import argparse
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from takeout_analysis.data_generator import generate_all  # noqa: E402


def parse_args() -> argparse.Namespace:
    """解析模拟数据生成脚本的命令行参数。"""
    parser = argparse.ArgumentParser(description="Generate raw takeout platform CSV data.")
    parser.add_argument("--seed", type=int, default=42, help="Random seed for reproducible data.")
    parser.add_argument("--n-orders", type=int, default=10000, help="Number of orders to generate.")
    parser.add_argument(
        "--raw-dir",
        type=Path,
        default=Path("data/raw"),
        help="Directory where generated CSV files are saved.",
    )

    return parser.parse_args()


def main() -> None:
    """生成 6 张原始 CSV 表，并打印每张表的行数和保存路径。"""
    args = parse_args()
    tables = generate_all(seed=args.seed, n_orders=args.n_orders, raw_dir=args.raw_dir)

    for table_name, dataframe in tables.items():
        csv_path = args.raw_dir / f"{table_name}.csv"
        print(f"{table_name}: {len(dataframe)} rows -> {csv_path}")


if __name__ == "__main__":
    main()
