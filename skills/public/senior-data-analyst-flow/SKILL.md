---
name: senior-data-analyst-flow
description: End-to-end business analytics workflow for CSV/Excel datasets including business goal intake, KPI framing, data quality assessment, professional cleaning, exploratory analysis, executive visualizations, and strategic recommendations; use when users ask for senior-level data analyst support, EDA, anomaly detection, KPI breakdowns, or business insight generation.
---

# Senior Data Analyst Flow

## Overview
Use this skill to run a structured six-stage analytics workflow that starts with business context and ends with decision-ready recommendations.
Use the bundled script for deterministic preprocessing, EDA summaries, and chart exports.

## Workflow

### 1) Collect business context before touching data
Ask and record:
- Business goal: `What business question are you trying to answer?`
- KPI focus: `Which KPIs matter most (Revenue, Conversion, Retention, Cost, etc.)?`
- Data source: request CSV/XLSX upload path.

Do not start analysis until these three inputs are available.

### 2) Run Data Understanding (EDA Level 1)
Run:
```bash
python skills/public/senior-data-analyst-flow/scripts/analyze_dataset.py \
  --input <file.csv|file.xlsx> \
  --output-dir <output_folder> \
  --business-goal "..." \
  --kpis "Revenue,Retention"
```

Report at minimum:
- Shape (rows, columns)
- Column dtypes
- Numeric vs categorical columns
- Missing value percentage
- Duplicate rows
- Invalid date formats when date-like columns exist
- First 5 rows preview

### 3) Run Data Cleaning (professional standard)
The script applies:
- Duplicate removal
- Missing value handling
  - Numeric -> median imputation
  - Categorical -> mode, fallback `Unknown`
- Text cleanup
  - Trim spaces
  - Normalize letter-case for low-cardinality categories
- Date standardization to `YYYY-MM-DD`
- Outlier flagging by IQR (does not delete rows by default)

Always summarize cleaning actions numerically.

### 4) Run Exploratory Analysis (EDA Level 2)
Deliver:
- Descriptive stats (mean, median, std, min, max)
- KPI aggregation
  - Revenue by region/product when relevant columns exist
  - Monthly trend using date + revenue
- Correlation matrix for numeric columns
- Anomaly scan (spikes, drops, IQR outliers)

### 5) Deliver visualization options
Generate and offer:
- Bar chart: revenue by region
- Line chart: monthly trend
- Scatter: discount vs revenue
- Box plot: outlier detection

If chart prerequisites are missing, explicitly state which required columns are absent.

### 6) Produce senior-level insights
Return:
- Top 5 insights tied to measured evidence
- Strategic recommendations mapped to findings
- Next-step options:
  1. Dashboard view
  2. Downloadable PowerPoint
  3. Cleaned dataset export

## Output contract
For every run, produce:
- `summary.md` (human-readable report)
- `cleaned_dataset.csv`
- `eda_metrics.json`
- charts under `charts/` when columns permit

## Resources

### scripts/
- `analyze_dataset.py`: deterministic runner for intake metadata capture, cleaning, EDA, anomalies, and charts.

### references/
- `output-template.md`: concise response template for presenting findings to business stakeholders.
