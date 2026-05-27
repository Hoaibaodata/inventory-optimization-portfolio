from __future__ import annotations

import math

import pandas as pd


def build_audit_summary(
    demand_history: pd.DataFrame,
    weekly_demand: pd.DataFrame,
    inventory_snapshot: pd.DataFrame,
    stock_risk: pd.DataFrame,
) -> pd.DataFrame:
    daily_total = float(demand_history["units_sold"].sum())
    weekly_total = float(weekly_demand["weekly_units_sold"].sum())
    reconciliation_gap = daily_total - weekly_total

    rows = [
        {"check_name": "daily_vs_weekly_units_gap", "metric_value": reconciliation_gap, "status": "PASS" if math.isclose(reconciliation_gap, 0.0, abs_tol=1e-6) else "FAIL"},
        {"check_name": "unique_sku_store_weekly", "metric_value": float(weekly_demand["sku_store_id"].nunique()), "status": "INFO"},
        {"check_name": "unique_sku_store_inventory", "metric_value": float(inventory_snapshot["sku_store_id"].nunique()), "status": "INFO"},
        {"check_name": "null_stockout_dates", "metric_value": float(stock_risk["estimated_stockout_date"].isna().sum()), "status": "INFO"},
    ]
    return pd.DataFrame(rows)
