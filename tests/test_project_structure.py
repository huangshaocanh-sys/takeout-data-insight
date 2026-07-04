from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_core_directories_exist():
    """核心目录应存在，确保第一阶段项目骨架完整。"""
    expected_directories = [
        "data/raw",
        "data/processed",
        "reports",
        "scripts",
        "src/takeout_analysis",
        "tests",
    ]

    for directory in expected_directories:
        path = PROJECT_ROOT / directory
        assert path.is_dir(), f"Missing directory: {directory}"


def test_package_init_exists():
    """包入口文件应存在，确保 src/takeout_analysis 可作为包使用。"""
    package_init = PROJECT_ROOT / "src" / "takeout_analysis" / "__init__.py"

    assert package_init.is_file()
