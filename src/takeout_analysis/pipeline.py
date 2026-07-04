from pathlib import Path
from typing import Any

from takeout_analysis.anomaly import detect_all_anomalies
from takeout_analysis.cleaning import clean_all
from takeout_analysis.data_generator import generate_all
from takeout_analysis.metrics import calculate_all_metrics


PROJECT_NAME = "外卖平台订单数据分析与异常检测系统"


def _display_path(path: Path) -> str:
    """尽量用相对当前目录的路径展示输出位置。"""
    path = Path(path)
    try:
        return path.relative_to(Path.cwd()).as_posix()
    except ValueError:
        return str(path)


def _run_step(step_label: str, action):
    """运行 pipeline 单步，失败时抛出带步骤信息的异常。"""
    print(step_label)
    try:
        return action()
    except Exception as exc:
        raise RuntimeError(f"Pipeline failed while {step_label}") from exc


def _format_metric(value: Any) -> str:
    """将报告中的指标值格式化为稳定、易读的文本。"""
    if isinstance(value, float):
        return f"{value:.4f}"

    return str(value)


def build_markdown_report(reports_dir: Path, pipeline_result: dict) -> str:
    """根据 pipeline 运行结果生成 reports/report.md 的 Markdown 内容。

    Args:
        reports_dir: 报告输出目录。
        pipeline_result: run_pipeline 返回的结果字典。

    Returns:
        可直接写入 report.md 的 Markdown 文本。
    """
    reports_dir = Path(reports_dir)
    parameters = pipeline_result["parameters"]
    row_counts = pipeline_result["row_counts"]
    global_metrics = pipeline_result["global_metrics"]
    anomaly_counts = pipeline_result["anomaly_counts"]

    metric_names = [
        "total_orders",
        "completed_orders",
        "cancel_rate",
        "refund_rate",
        "total_gmv",
        "average_order_amount",
        "average_delivery_minutes",
        "average_rating",
    ]

    lines = [
        f"# {PROJECT_NAME}",
        "",
        "## 本次运行参数",
        "",
        f"- seed: `{parameters['seed']}`",
        f"- n_orders: `{parameters['n_orders']}`",
        "",
        "## 数据规模",
        "",
        "| 表 | 行数 |",
        "| --- | ---: |",
    ]
    for table_name in ["users", "merchants", "riders", "orders", "refunds", "reviews"]:
        lines.append(f"| {table_name} | {row_counts[table_name]} |")

    lines.extend(
        [
            "",
            "## 核心全局指标",
            "",
            "| 指标 | 值 |",
            "| --- | ---: |",
        ]
    )
    for metric_name in metric_names:
        lines.append(f"| {metric_name} | {_format_metric(global_metrics[metric_name])} |")

    lines.extend(
        [
            "",
            "## 异常检测摘要",
            "",
            "| 异常类型 | 数量 |",
            "| --- | ---: |",
            f"| anomaly_orders | {anomaly_counts['anomaly_orders']} |",
            f"| anomaly_merchants | {anomaly_counts['anomaly_merchants']} |",
            f"| anomaly_daily | {anomaly_counts['anomaly_daily']} |",
            "",
            "## 业务解释",
            "",
            "- 订单级异常：单笔订单在金额、配送时长、优惠金额或清洗标记上命中规则。",
            "- 商家级异常：商家在退款率、评分或平均配送时长上明显偏离整体表现。",
            "- 日期级异常：某天订单量、取消率或退款率相对近 7 日滚动表现出现异常波动。",
            "",
            "## 下一阶段建议",
            "",
            "- 接入 SQLite 或 MySQL，沉淀更接近真实业务的数据存储层。",
            "- 增加 Streamlit 可视化，用交互页面查看指标和异常明细。",
            "- 增加更复杂异常检测模型，在规则检测基础上探索统计模型或机器学习方法。",
            "",
            "## 输出文件",
            "",
        ]
    )
    output_paths = pipeline_result["output_paths"]
    for output_name in [
        "metrics_summary",
        "daily_metrics",
        "merchant_metrics",
        "user_metrics",
        "anomaly_orders",
        "anomaly_merchants",
        "anomaly_daily",
    ]:
        lines.append(f"- {output_name}: `{_display_path(Path(output_paths[output_name]))}`")
    lines.append(f"- markdown_report: `{_display_path(reports_dir / 'report.md')}`")

    return "\n".join(lines) + "\n"


def run_pipeline(
    seed: int,
    n_orders: int,
    raw_dir: Path,
    processed_dir: Path,
    reports_dir: Path,
) -> dict:
    """执行生成、清洗、指标统计、异常检测和 Markdown 报告输出完整流程。

    Args:
        seed: 模拟数据生成的随机种子。
        n_orders: 模拟订单数量。
        raw_dir: 原始 CSV 输出目录。
        processed_dir: 清洗后 CSV 输出目录。
        reports_dir: 指标、异常和 Markdown 报告输出目录。

    Returns:
        包含运行参数、输出路径、表行数、核心指标和异常数量的结果字典。
    """
    raw_dir = Path(raw_dir)
    processed_dir = Path(processed_dir)
    reports_dir = Path(reports_dir)

    raw_tables = _run_step(
        "Step 1/4 generating raw data",
        lambda: generate_all(seed=seed, n_orders=n_orders, raw_dir=raw_dir),
    )
    _run_step(
        "Step 2/4 cleaning data",
        lambda: clean_all(raw_dir=raw_dir, processed_dir=processed_dir),
    )
    metrics_result = _run_step(
        "Step 3/4 calculating metrics",
        lambda: calculate_all_metrics(processed_dir=processed_dir, reports_dir=reports_dir),
    )
    anomaly_result = _run_step(
        "Step 4/4 detecting anomalies",
        lambda: detect_all_anomalies(processed_dir=processed_dir, reports_dir=reports_dir),
    )

    row_counts = {table_name: len(dataframe) for table_name, dataframe in raw_tables.items()}
    anomaly_counts = {
        "anomaly_orders": len(anomaly_result["order_anomalies"]),
        "anomaly_merchants": len(anomaly_result["merchant_anomalies"]),
        "anomaly_daily": len(anomaly_result["daily_anomalies"]),
    }
    output_paths = {
        "raw_dir": raw_dir,
        "processed_dir": processed_dir,
        "reports_dir": reports_dir,
        "metrics_summary": reports_dir / "metrics_summary.json",
        "daily_metrics": reports_dir / "daily_metrics.csv",
        "merchant_metrics": reports_dir / "merchant_metrics.csv",
        "user_metrics": reports_dir / "user_metrics.csv",
        "anomaly_orders": reports_dir / "anomaly_orders.csv",
        "anomaly_merchants": reports_dir / "anomaly_merchants.csv",
        "anomaly_daily": reports_dir / "anomaly_daily.csv",
        "markdown_report": reports_dir / "report.md",
    }
    pipeline_result = {
        "parameters": {"seed": seed, "n_orders": n_orders},
        "output_paths": output_paths,
        "row_counts": row_counts,
        "global_metrics": metrics_result["global_metrics"],
        "anomaly_counts": anomaly_counts,
    }

    markdown_content = build_markdown_report(
        reports_dir=reports_dir,
        pipeline_result=pipeline_result,
    )
    report_path = output_paths["markdown_report"]
    reports_dir.mkdir(parents=True, exist_ok=True)
    report_path.write_text(markdown_content, encoding="utf-8")
    print(f"report saved to {_display_path(report_path)}")

    return pipeline_result
