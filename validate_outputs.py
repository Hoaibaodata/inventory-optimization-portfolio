from __future__ import annotations

from pathlib import Path

import pandas as pd


def main() -> None:
    root = Path(__file__).resolve().parent
    processed_dir = root / "data" / "processed"
    export_dir = root / "exports"

    weekly = pd.read_csv(processed_dir / "weekly_demand.csv", parse_dates=["week_start_date", "week_end_date"])
    history = pd.read_csv(processed_dir / "fact_demand_history.csv", parse_dates=["date", "week_start_date", "week_end_date"])
    inventory = pd.read_csv(processed_dir / "inventory_snapshot.csv", parse_dates=["snapshot_date", "latest_week_end_date"])
    stock_risk = pd.read_csv(export_dir / "stock_risk_dashboard_feed.csv", parse_dates=["snapshot_date", "latest_week_end_date", "estimated_stockout_date"])
    audit = pd.read_csv(export_dir / "audit_summary.csv")

    daily_total = history["units_sold"].sum()
    weekly_total = weekly["weekly_units_sold"].sum()
    print(f"Daily total units:   {daily_total:,.0f}")
    print(f"Weekly total units:  {weekly_total:,.0f}")
    print(f"Reconciliation gap:  {daily_total - weekly_total:,.6f}")
    print(f"Unique sku-store keys (weekly): {weekly['sku_store_id'].nunique():,}")
    print(f"Unique sku-store keys (inventory): {inventory['sku_store_id'].nunique():,}")
    print("Risk band counts:")
    print(stock_risk["risk_band"].value_counts(dropna=False).to_string())
    print("Audit summary:")
    print(audit.to_string(index=False))


if __name__ == "__main__":
    main()
