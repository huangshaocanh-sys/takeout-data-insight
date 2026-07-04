from takeout_analysis.pipeline import run_pipeline


def test_run_pipeline_completes_and_writes_outputs(tmp_path):
    """小数据量下 pipeline 应完整跑通，并输出核心报表和异常文件。"""
    raw_dir = tmp_path / "raw"
    processed_dir = tmp_path / "processed"
    reports_dir = tmp_path / "reports"

    result = run_pipeline(
        seed=42,
        n_orders=200,
        raw_dir=raw_dir,
        processed_dir=processed_dir,
        reports_dir=reports_dir,
    )

    assert (reports_dir / "report.md").is_file()
    assert (reports_dir / "metrics_summary.json").is_file()
    assert (reports_dir / "anomaly_orders.csv").is_file()
    assert (reports_dir / "anomaly_merchants.csv").is_file()
    assert (reports_dir / "anomaly_daily.csv").is_file()

    assert result["parameters"] == {"seed": 42, "n_orders": 200}
    assert result["row_counts"]["orders"] == 200
    assert result["row_counts"]["users"] > 0
    assert result["row_counts"]["merchants"] > 0
    assert result["row_counts"]["riders"] > 0
    assert "total_orders" in result["global_metrics"]
    assert result["global_metrics"]["total_orders"] == 200
    assert "anomaly_orders" in result["anomaly_counts"]
    assert result["output_paths"]["markdown_report"] == reports_dir / "report.md"

    report_text = (reports_dir / "report.md").read_text(encoding="utf-8")
    assert "外卖平台订单数据分析与异常检测系统" in report_text
    assert "## 异常检测摘要" in report_text
