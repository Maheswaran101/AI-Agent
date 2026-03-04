#!/usr/bin/env python3
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd


def load_dataset(path: Path) -> pd.DataFrame:
    if path.suffix.lower() == ".csv":
        return pd.read_csv(path)
    if path.suffix.lower() in {".xlsx", ".xls"}:
        return pd.read_excel(path)
    raise ValueError("Input must be CSV or Excel (.csv/.xlsx/.xls)")


def split_columns(df: pd.DataFrame):
    numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
    categorical_cols = [c for c in df.columns if c not in numeric_cols]
    return numeric_cols, categorical_cols


def detect_invalid_dates(df: pd.DataFrame):
    invalid = {}
    for col in df.columns:
        if "date" in col.lower() or "month" in col.lower():
            parsed = pd.to_datetime(df[col], errors="coerce")
            invalid_count = int(parsed.isna().sum())
            if invalid_count:
                invalid[col] = invalid_count
    return invalid


def eda_level1(df: pd.DataFrame):
    n_rows, n_cols = df.shape
    missing_pct = float((df.isna().sum().sum() / max(1, n_rows * n_cols)) * 100)
    duplicate_rows = int(df.duplicated().sum())
    duplicate_pct = float((duplicate_rows / max(1, n_rows)) * 100)
    numeric_cols, categorical_cols = split_columns(df)
    return {
        "rows": n_rows,
        "columns": n_cols,
        "dtypes": {k: str(v) for k, v in df.dtypes.to_dict().items()},
        "numeric_columns": numeric_cols,
        "categorical_columns": categorical_cols,
        "missing_values_pct": round(missing_pct, 2),
        "duplicate_rows": duplicate_rows,
        "duplicate_rows_pct": round(duplicate_pct, 2),
        "invalid_date_values": detect_invalid_dates(df),
        "preview": df.head(5).to_dict(orient="records"),
    }


def clean_data(df: pd.DataFrame):
    before_rows = len(df)
    before_missing = int(df.isna().sum().sum())

    df = df.drop_duplicates().copy()
    removed_duplicates = before_rows - len(df)

    numeric_cols, categorical_cols = split_columns(df)

    for col in numeric_cols:
        if df[col].isna().any():
            df[col] = df[col].fillna(df[col].median())

    for col in categorical_cols:
        if pd.api.types.is_object_dtype(df[col]):
            df[col] = df[col].astype(str).str.strip()
            non_null_mode = df[col].replace("", np.nan).mode()
            fill = non_null_mode.iloc[0] if not non_null_mode.empty else "Unknown"
            df[col] = df[col].replace("", np.nan).fillna(fill)
            if df[col].nunique(dropna=True) <= 30:
                df[col] = df[col].str.lower().str.title()

        if "date" in col.lower() or "month" in col.lower():
            parsed = pd.to_datetime(df[col], errors="coerce")
            if parsed.notna().any():
                df[col] = parsed.dt.strftime("%Y-%m-%d")

    outlier_flags = {}
    for col in numeric_cols:
        series = df[col].dropna()
        if len(series) < 4:
            continue
        q1, q3 = series.quantile(0.25), series.quantile(0.75)
        iqr = q3 - q1
        lower, upper = q1 - 1.5 * iqr, q3 + 1.5 * iqr
        flagged = int(((df[col] < lower) | (df[col] > upper)).sum())
        if flagged:
            outlier_flags[col] = flagged

    after_missing = int(df.isna().sum().sum())

    return df, {
        "duplicate_rows_removed": removed_duplicates,
        "missing_values_handled": before_missing - after_missing,
        "date_formats_standardized": True,
        "category_inconsistencies_resolved": True,
        "outliers_flagged": outlier_flags,
    }


def find_column(df: pd.DataFrame, candidates):
    cmap = {c.lower(): c for c in df.columns}
    for cand in candidates:
        if cand in cmap:
            return cmap[cand]
    for col in df.columns:
        low = col.lower()
        if any(cand in low for cand in candidates):
            return col
    return None


def eda_level2(df: pd.DataFrame):
    numeric_cols, _ = split_columns(df)
    stats = {}
    if numeric_cols:
        desc = df[numeric_cols].describe().T
        for col, row in desc.iterrows():
            stats[col] = {
                "mean": round(float(row.get("mean", np.nan)), 4),
                "median": round(float(df[col].median()), 4),
                "std": round(float(row.get("std", np.nan)), 4),
                "min": round(float(row.get("min", np.nan)), 4),
                "max": round(float(row.get("max", np.nan)), 4),
            }

    revenue_col = find_column(df, ["revenue", "sales", "amount"])
    region_col = find_column(df, ["region", "area", "territory"])
    product_col = find_column(df, ["product", "sku", "item"])
    date_col = find_column(df, ["date", "month"])

    kpi = {}
    if revenue_col and region_col:
        kpi["revenue_by_region"] = (
            df.groupby(region_col, dropna=False)[revenue_col].sum().sort_values(ascending=False).to_dict()
        )
    if revenue_col and product_col:
        kpi["revenue_by_product"] = (
            df.groupby(product_col, dropna=False)[revenue_col].sum().sort_values(ascending=False).head(20).to_dict()
        )
    if revenue_col and date_col:
        temp = df.copy()
        temp[date_col] = pd.to_datetime(temp[date_col], errors="coerce")
        temp = temp.dropna(subset=[date_col])
        if not temp.empty:
            temp["year_month"] = temp[date_col].dt.to_period("M").astype(str)
            kpi["monthly_trend"] = temp.groupby("year_month")[revenue_col].sum().to_dict()

    corr = df[numeric_cols].corr(numeric_only=True).round(4).fillna(0).to_dict() if len(numeric_cols) >= 2 else {}

    anomalies = {}
    if revenue_col:
        rev = df[revenue_col].dropna()
        if len(rev) > 3:
            q1, q3 = rev.quantile(0.25), rev.quantile(0.75)
            iqr = q3 - q1
            lower, upper = q1 - 1.5 * iqr, q3 + 1.5 * iqr
            anomalies["revenue_outliers"] = int(((df[revenue_col] < lower) | (df[revenue_col] > upper)).sum())
            anomalies["revenue_spikes_gt_95pct"] = int((df[revenue_col] > rev.quantile(0.95)).sum())
            anomalies["revenue_drops_lt_5pct"] = int((df[revenue_col] < rev.quantile(0.05)).sum())

    return {
        "descriptive_statistics": stats,
        "kpi_aggregation": kpi,
        "correlation_matrix": corr,
        "anomaly_detection": anomalies,
    }




def generate_charts(df: pd.DataFrame, out_dir: Path):
    chart_dir = out_dir / "charts"
    chart_dir.mkdir(parents=True, exist_ok=True)
    try:
        import plotly.express as px
    except Exception:
        return {"warning": "plotly not available; charts skipped"}

    revenue_col = find_column(df, ["revenue", "sales", "amount"])
    region_col = find_column(df, ["region", "area", "territory"])
    product_col = find_column(df, ["product", "sku", "item"])
    date_col = find_column(df, ["date", "month"])
    discount_col = find_column(df, ["discount", "disc_pct", "promo"])

    made = {}
    if revenue_col and region_col:
        data = df.groupby(region_col, dropna=False)[revenue_col].sum().reset_index()
        fig = px.bar(data, x=region_col, y=revenue_col, title="Revenue by Region")
        out = chart_dir / "revenue_by_region.html"
        fig.write_html(out)
        made["bar_revenue_by_region"] = str(out)

    if revenue_col and date_col:
        temp = df.copy()
        temp[date_col] = pd.to_datetime(temp[date_col], errors="coerce")
        temp = temp.dropna(subset=[date_col])
        if not temp.empty:
            temp["year_month"] = temp[date_col].dt.to_period("M").astype(str)
            trend = temp.groupby("year_month")[revenue_col].sum().reset_index()
            fig = px.line(trend, x="year_month", y=revenue_col, title="Monthly Revenue Trend")
            out = chart_dir / "monthly_trend.html"
            fig.write_html(out)
            made["line_monthly_trend"] = str(out)

    if revenue_col and discount_col:
        fig = px.scatter(df, x=discount_col, y=revenue_col, title="Discount vs Revenue")
        out = chart_dir / "discount_vs_revenue.html"
        fig.write_html(out)
        made["scatter_discount_vs_revenue"] = str(out)

    if revenue_col:
        fig = px.box(df, y=revenue_col, title="Revenue Outlier Detection")
        out = chart_dir / "revenue_boxplot.html"
        fig.write_html(out)
        made["box_revenue_outliers"] = str(out)

    if revenue_col and product_col and len(made) < 4:
        data = df.groupby(product_col, dropna=False)[revenue_col].sum().nlargest(20).reset_index()
        fig = px.bar(data, x=product_col, y=revenue_col, title="Revenue by Product")
        out = chart_dir / "revenue_by_product.html"
        fig.write_html(out)
        made["bar_revenue_by_product"] = str(out)

    return made
def write_summary(path: Path, business_goal: str, kpis: str, l1: dict, cleaning: dict, l2: dict):
    lines = [
        "# Dataset Summary",
        f"- Business Goal: {business_goal}",
        f"- KPI Focus: {kpis}",
        f"- Rows: {l1['rows']}",
        f"- Columns: {l1['columns']}",
        f"- Missing Values: {l1['missing_values_pct']}%",
        f"- Duplicate Rows: {l1['duplicate_rows_pct']}%",
        "",
        "# Cleaning Completed",
        f"- {cleaning['duplicate_rows_removed']} duplicate rows removed",
        f"- {cleaning['missing_values_handled']} missing values handled",
        "- Date formats standardized",
        "- Category inconsistencies resolved",
        "",
        "# Key Observations",
    ]

    kpi = l2.get("kpi_aggregation", {})
    if kpi.get("revenue_by_region"):
        top_region = max(kpi["revenue_by_region"], key=kpi["revenue_by_region"].get)
        lines.append(f"- Top region by revenue: {top_region}")
    if l2.get("anomaly_detection"):
        lines.append(f"- Anomalies: {json.dumps(l2['anomaly_detection'])}")

    path.write_text("\n".join(lines), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="Run senior data analyst flow on CSV/XLSX data.")
    parser.add_argument("--input", required=True, help="Path to CSV/XLSX file")
    parser.add_argument("--output-dir", required=True, help="Directory for outputs")
    parser.add_argument("--business-goal", default="Not provided")
    parser.add_argument("--kpis", default="Not provided")
    args = parser.parse_args()

    input_path = Path(args.input)
    out = Path(args.output_dir)
    out.mkdir(parents=True, exist_ok=True)

    df = load_dataset(input_path)
    l1 = eda_level1(df)
    cleaned, cleaning = clean_data(df)
    l2 = eda_level2(cleaned)
    charts = generate_charts(cleaned, out)

    cleaned.to_csv(out / "cleaned_dataset.csv", index=False)
    (out / "eda_metrics.json").write_text(json.dumps({"eda_level_1": l1, "cleaning": cleaning, "eda_level_2": l2, "charts": charts}, indent=2), encoding="utf-8")
    write_summary(out / "summary.md", args.business_goal, args.kpis, l1, cleaning, l2)

    print("Analysis completed")
    print(f"Rows: {l1['rows']}, Columns: {l1['columns']}")
    print(f"Outputs: {out}")


if __name__ == "__main__":
    main()
