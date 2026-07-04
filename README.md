# 外卖平台订单数据分析与异常检测系统

## 第一阶段功能

第一阶段是一个本地 Python 数据分析工程，使用 NumPy + Pandas 完成外卖平台订单数据的模拟、清洗、指标统计、规则异常检测和 Markdown 报告导出。

当前已实现：

1. 生成 6 张模拟业务表：`users`、`merchants`、`riders`、`orders`、`refunds`、`reviews`。
2. 清洗原始 CSV，并输出 `cleaned_*.csv`。
3. 计算全局、每日、商家和用户指标。
4. 使用规则检测订单级、商家级和日期级异常。
5. 一键运行完整 pipeline，并输出 `reports/report.md`。

## 当前范围边界

当前阶段只做本地 Python 数据分析项目：

1. 不接数据库。
2. 不做前端。
3. 不做机器学习模型。
4. 不做大模型、RAG 或 Agent。
5. 数据输入和输出使用 CSV / JSON / Markdown 文件。

## 安装依赖

建议使用项目独立虚拟环境：

```bash
python -m venv .venv
```

Windows PowerShell：

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

已激活虚拟环境时也可以运行：

```bash
pip install -r requirements.txt
```

## 一键运行

从项目根目录运行：

```bash
python scripts/run_pipeline.py --seed 42 --n-orders 50000
```

默认参数：

```text
seed=42
n_orders=10000
raw_dir=data/raw
processed_dir=data/processed
reports_dir=reports
```

也可以分别运行单步脚本：

```bash
python scripts/generate_data.py --seed 42 --n-orders 10000
python scripts/clean_data.py
python scripts/calc_metrics.py
python scripts/detect_anomalies.py
```

## 输出文件说明

```text
data/raw/
├── users.csv
├── merchants.csv
├── riders.csv
├── orders.csv
├── refunds.csv
└── reviews.csv

data/processed/
├── cleaned_users.csv
├── cleaned_merchants.csv
├── cleaned_riders.csv
├── cleaned_orders.csv
├── cleaned_refunds.csv
└── cleaned_reviews.csv

reports/
├── metrics_summary.json
├── daily_metrics.csv
├── merchant_metrics.csv
├── user_metrics.csv
├── anomaly_orders.csv
├── anomaly_merchants.csv
├── anomaly_daily.csv
└── report.md
```

`metrics_summary.json` 是全局指标概览，`daily_metrics.csv` 是每日指标，`merchant_metrics.csv` 是商家指标，`user_metrics.csv` 是用户指标。`anomaly_*.csv` 是规则异常检测结果，`report.md` 是本次 pipeline 的 Markdown 汇总报告。

## 目录结构

```text
.
├── data/
│   ├── raw/              # 原始数据
│   └── processed/        # 清洗后数据
├── reports/              # 指标、异常和 Markdown 报告
├── scripts/              # 可执行脚本
├── src/
│   └── takeout_analysis/ # 项目业务代码
├── tests/                # pytest 测试
├── AGENTS.md             # 长期开发规则
├── pyproject.toml        # 项目和测试配置
├── README.md             # 项目说明
└── requirements.txt      # Python 依赖
```

## 测试方式

```bash
pytest -q
```

## 下一阶段可扩展方向

1. 接入 SQLite 或 MySQL，增加持久化查询能力。
2. 增加 Streamlit 可视化，展示核心指标和异常明细。
3. 增加更复杂异常检测模型，在当前规则检测基础上扩展统计模型或机器学习方法。
