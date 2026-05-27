from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class ProjectPaths:
    root: Path
    raw_dir: Path
    processed_dir: Path
    export_dir: Path

    @classmethod
    def from_root(cls, root: Path) -> "ProjectPaths":
        return cls(
            root=root,
            raw_dir=root / "data" / "raw",
            processed_dir=root / "data" / "processed",
            export_dir=root / "exports",
        )


RAW_FILE_CANDIDATES = {
    "sales": [
        "sales_train_validation.csv",
        "sales_train_evaluation.csv",
    ],
    "calendar": ["calendar.csv"],
    "prices": ["sell_prices.csv"],
}


SIMULATION_DEFAULTS = {
    "critical_cover_weeks": 1.5,
    "warning_cover_weeks": 3.0,
    "excess_cover_weeks": 8.0,
    "low_demand_weekly_units": 0.5,
    "planner_action_limit": 50,
}


ETL_DEFAULTS = {
    "sample_sku_limit": 5000,
    "sample_random_seed": 42,
}
