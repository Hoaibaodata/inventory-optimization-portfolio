from __future__ import annotations

import pandas as pd

from src.kpi_engine import build_planner_action_list, compute_stock_risk


def _sample_weekly() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "sku_store_id": ["SKU_A_CA_1"] * 4 + ["SKU_B_TX_1"] * 4,
            "item_id": ["SKU_A"] * 4 + ["SKU_B"] * 4,
            "dept_id": ["FOODS_1"] * 8,
            "cat_id": ["FOODS"] * 8,
            "store_id": ["CA_1"] * 4 + ["TX_1"] * 4,
            "state_id": ["CA"] * 4 + ["TX"] * 4,
            "wm_yr_wk": [1, 2, 3, 4, 1, 2, 3, 4],
            "week_start_date": pd.to_datetime(
                ["2024-01-01", "2024-01-08", "2024-01-15", "2024-01-22"] * 2
            ),
            "week_end_date": pd.to_datetime(
                ["2024-01-07", "2024-01-14", "2024-01-21", "2024-01-28"] * 2
            ),
            "year": [2024] * 8,
            "month": [1] * 8,
            "weekly_units_sold": [10, 12, 11, 13, 0, 0, 0, 0],
        }
    )


def _sample_inventory() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "sku_store_id": ["SKU_A_CA_1", "SKU_B_TX_1"],
            "item_id": ["SKU_A", "SKU_B"],
            "dept_id": ["FOODS_1", "FOODS_1"],
            "cat_id": ["FOODS", "FOODS"],
            "store_id": ["CA_1", "TX_1"],
            "state_id": ["CA", "TX"],
            "avg_sell_price": [5.0, 2.0],
            "latest_sell_price": [5.5, 2.1],
            "avg_weekly_demand": [11.5, 0.0],
            "last_4w_demand": [46.0, 0.0],
            "last_8w_demand": [46.0, 0.0],
            "last_13w_demand": [46.0, 0.0],
            "demand_std_13w": [1.29, 0.0],
            "latest_week_end_date": pd.to_datetime(["2024-01-28", "2024-01-28"]),
            "hash_ratio": [0.1, 0.9],
            "inventory_profile": ["critical", "excess"],
            "simulated_cover_weeks": [0.8, 10.0],
            "simulated_on_hand_units": [6.0, 20.0],
            "simulated_inbound_units": [10.0, 0.0],
            "snapshot_date": pd.to_datetime(["2024-01-28", "2024-01-28"]),
        }
    )


def test_compute_stock_risk_assigns_critical_and_excess_bands() -> None:
    stock_risk = compute_stock_risk(_sample_weekly(), _sample_inventory())
    bands = dict(zip(stock_risk["sku_store_id"], stock_risk["risk_band"]))
    assert bands["SKU_A_CA_1"] == "Critical"
    assert bands["SKU_B_TX_1"] == "Excess"


def test_planner_action_list_sorts_critical_items_first() -> None:
    stock_risk = compute_stock_risk(_sample_weekly(), _sample_inventory())
    planner = build_planner_action_list(stock_risk)
    assert planner.iloc[0]["sku_store_id"] == "SKU_A_CA_1"
