import argparse
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from takeout_analysis.pipeline import run_pipeline  # noqa: E402


def _resolve_project_path(path: Path) -> Path:
    """将相对路径解析到项目根目录，避免从 scripts 目录运行时输出错位。"""
    if path.is_absolute():
        return path

    return PROJECT_ROOT / path


def parse_args() -> argparse.Namespace:
    """解析一键 pipeline 脚本的命令行参数。"""
    parser = argparse.ArgumentParser(description="Run the full takeout analysis pipeline.")
    parser.add_argument("--seed", type=int, default=42, help="Random seed for raw data generation.")
    parser.add_argument("--n-orders", type=int, default=10000, help="Number of orders to generate.")
    parser.add_argument(
        "--raw-dir",
        type=Path,
        default=Path("data/raw"),
        help="Directory where raw CSV files are saved.",
    )
    parser.add_argument(
        "--processed-dir",
        type=Path,
        default=Path("data/processed"),
        help="Directory where cleaned CSV files are saved.",
    )
    parser.add_argument(
        "--reports-dir",
        type=Path,
        default=Path("reports"),
        help="Directory where reports are saved.",
    )

    return parser.parse_args()


def main() -> None:
    """运行完整数据分析 pipeline。"""
    args = parse_args()
    run_pipeline(
        seed=args.seed,
        n_orders=args.n_orders,
        raw_dir=_resolve_project_path(args.raw_dir),
        processed_dir=_resolve_project_path(args.processed_dir),
        reports_dir=_resolve_project_path(args.reports_dir),
    )


if __name__ == "__main__":
    main()
