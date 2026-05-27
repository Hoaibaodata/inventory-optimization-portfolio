from __future__ import annotations

from pathlib import Path

import pandas as pd

from .config import ProjectPaths
from .etl import Phase1Dataset


def export_phase1_outputs(
    project_root: Path,
    dataset: Phase1Dataset,
    stock_risk: pd.DataFrame,
    planner_actions: pd.DataFrame,
    audit_summary: pd.DataFrame,
) -> dict[str, Path]:
    paths = ProjectPaths.from_root(project_root)
    paths.processed_dir.mkdir(parents=True, exist_ok=True)
    paths.export_dir.mkdir(parents=True, exist_ok=True)

    written: dict[str, Path] = {}

    file_map = {
        "dim_item": (dataset.dim_item, paths.processed_dir / "dim_item.csv"),
        "fact_demand_history": (dataset.demand_history, paths.processed_dir / "fact_demand_history.csv"),
        "weekly_demand": (dataset.weekly_demand, paths.processed_dir / "weekly_demand.csv"),
        "inventory_snapshot": (dataset.inventory_snapshot, paths.processed_dir / "inventory_snapshot.csv"),
        "stock_risk_dashboard_feed": (stock_risk, paths.export_dir / "stock_risk_dashboard_feed.csv"),
        "planner_action_list": (planner_actions, paths.export_dir / "planner_action_list.csv"),
        "audit_summary": (audit_summary, paths.export_dir / "audit_summary.csv"),
    }

    for name, (frame, path) in file_map.items():
        frame.to_csv(path, index=False)
        written[name] = path

    parquet_targets = {
        "weekly_demand_parquet": (dataset.weekly_demand, paths.processed_dir / "weekly_demand.parquet"),
        "stock_risk_dashboard_feed_parquet": (stock_risk, paths.export_dir / "stock_risk_dashboard_feed.parquet"),
    }
    for name, (frame, path) in parquet_targets.items():
        frame.to_parquet(path, index=False)
        written[name] = path

    return written
