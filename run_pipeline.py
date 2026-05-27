from __future__ import annotations

from pathlib import Path

from src.audit import build_audit_summary
from src.etl import build_phase1_dataset
from src.exporter import export_phase1_outputs
from src.kpi_engine import build_planner_action_list, compute_stock_risk
from src.validators import ValidationError, validate_raw_inputs


def main() -> None:
    project_root = Path(__file__).resolve().parent
    try:
        validate_raw_inputs(project_root)
        dataset = build_phase1_dataset(project_root)
        stock_risk = compute_stock_risk(dataset.weekly_demand, dataset.inventory_snapshot)
        planner_actions = build_planner_action_list(stock_risk)
        audit_summary = build_audit_summary(
            dataset.demand_history,
            dataset.weekly_demand,
            dataset.inventory_snapshot,
            stock_risk,
        )
        written = export_phase1_outputs(
            project_root,
            dataset,
            stock_risk,
            planner_actions,
            audit_summary,
        )

        print("Phase 1 pipeline completed.")
        for name, path in written.items():
            print(f"- {name}: {path}")
    except ValidationError as exc:
        print("Pipeline stopped before transform.")
        print(f"Validation error: {exc}")
        print("Place the required M5 files into data/raw and rerun.")
        raise SystemExit(1) from exc


if __name__ == "__main__":
    main()
