from __future__ import annotations

from pathlib import Path

import pandas as pd

from .config import RAW_FILE_CANDIDATES, ProjectPaths


class ValidationError(Exception):
    """Raised when raw inputs do not meet minimum Phase 1 expectations."""


def _ensure_columns(frame: pd.DataFrame, required: list[str], label: str) -> None:
    missing = [col for col in required if col not in frame.columns]
    if missing:
        raise ValidationError(f"{label} missing required columns: {missing}")


def validate_raw_inputs(project_root: Path) -> None:
    paths = ProjectPaths.from_root(project_root)
    required_files = {
        key: any((paths.raw_dir / name).exists() for name in candidates)
        for key, candidates in RAW_FILE_CANDIDATES.items()
    }
    missing_groups = [key for key, exists in required_files.items() if not exists]
    if missing_groups:
        raise ValidationError(
            "Missing raw input groups in data/raw: " + ", ".join(missing_groups)
        )

    sales_path = next((paths.raw_dir / name for name in RAW_FILE_CANDIDATES["sales"] if (paths.raw_dir / name).exists()), None)
    calendar_path = paths.raw_dir / RAW_FILE_CANDIDATES["calendar"][0]
    prices_path = paths.raw_dir / RAW_FILE_CANDIDATES["prices"][0]

    sales_cols = pd.read_csv(sales_path, nrows=0).columns.tolist()
    calendar_cols = pd.read_csv(calendar_path, nrows=0).columns.tolist()
    price_cols = pd.read_csv(prices_path, nrows=0).columns.tolist()

    _ensure_columns(
        pd.DataFrame(columns=sales_cols),
        ["id", "item_id", "dept_id", "cat_id", "store_id", "state_id"],
        "sales",
    )
    if not any(col.startswith("d_") for col in sales_cols):
        raise ValidationError("sales file has no d_* demand columns")

    _ensure_columns(
        pd.DataFrame(columns=calendar_cols),
        ["d", "date", "wm_yr_wk", "wday", "month", "year"],
        "calendar",
    )
    _ensure_columns(
        pd.DataFrame(columns=price_cols),
        ["store_id", "item_id", "wm_yr_wk", "sell_price"],
        "sell_prices",
    )
