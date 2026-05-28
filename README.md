# Inventory Optimization Portfolio

End-to-end supply planning portfolio using **Kaggle M5 retail dataset**.
Demonstrates Demand Planner skills: ETL pipelines, KPI engineering, ABC-XYZ classification, forecasting benchmarks, and time-phased MRP planning.

> **For recruiter:** This repo is the focused subset. See `docs/MRP-INSIGHTS-FROM-INDUSTRY.md` for the industrial-grade workflow analysis that informed design decisions.

## Phase status

| Phase | What it does | Status | Output |
|---|---|---|---|
| **1** | M5 demand pipeline + KPI engine + risk bands | ✅ | `exports/stock_risk_dashboard_feed.csv`, `planner_action_list.csv` |
| **2** | ABC-XYZ classification (9-cell strategy matrix) | ✅ | `exports/abc_xyz_classification.csv`, `abc_xyz_summary.csv` |
| **4** | 5-method forecast benchmark (Naive, MA, Holt-Winters, Prophet, XGBoost) | ✅ | `exports/forecast_benchmark.csv`, `forecast_benchmark_summary.csv` |
| **5** | **MRP planning engine** (time-phased, supply reply suggestion, MOQ/MPQ/MOV constraints) | ✅ | `exports/mrp_grid.csv`, `mrp_action_summary.csv`, `mrp_warnings.csv` |

## What Phase 5 (MRP engine) does — the centerpiece

Recreates the **core loop** of an industrial MRP system (the kind running inside SAP/Oracle for Fortune 500 manufacturers):

```
Input → Time-phased grid → Gap detection → Supply reply suggestion → Constraint chain → Output
```

### Key features

- **4 safety-stock planning models** config-driven per SKU:
  - `lot_for_lot` (default — coverage-based, used by 70% of ops teams worldwide)
  - `classical_z_fixed_lt` (Z × σ × √LT, classical industrial engineering)
  - `classical_z_demand_var`
  - `classical_z_full_var` (Z × √(LT·σ_d² + d²·σ_LT²) — MNC tier-1 standard)
- **Running gap formula** (industry-standard): `gap[t] = gap[t-1] + arrivals[t] - firm[t] - forecast[t]`
- **Time-phased availability** with pending IQC ETA (NOT naive sum of stock + IQC)
- **2-pass supply reply algorithm**: identify deficits → backshift orders by lead time
- **EXPEDITE detection**: flag deficits that can't be covered within LT
- **MOQ → MPQ → MOV constraint chain** (industry-correct ordering)
- **Multi-vendor / multi-factory** with location-based transit times

### Output schema

`exports/mrp_grid.csv` — 130,000 rows (5,000 SKU × 26 weeks):

| sku_id | week | firm | forecast | pending_arr | supply_reply | gap_before_reply | gap_after_reply | wos | safety_stock_target | signal | notes |
|---|---|---|---|---|---|---|---|---|---|---|---|

`signal` ∈ {`OK`, `DEFICIT`, `EXPEDITE`} for color-coded planner attention.

## What this project does NOT cover (intentional scope cut)

These belong in separate repos to avoid mega-repo bloat. See `docs/MRP-INSIGHTS-FROM-INDUSTRY.md` for full reasoning.

- Demand forecasting deep-dive with external features (price, promo, weather) → planned `demand-forecasting-deep`
- Supplier reliability scoring + slip tracking → planned `supplier-reliability-scoring`
- VMI/Building Stock Program ROI calculator → planned `vmi-roi-calculator`
- Excess/obsolete handling + substitution engine → planned `excess-inventory-management`

## Project structure

```
inventory-optimization-portfolio/
├── data/
│   ├── raw/                    # M5 Kaggle files (not committed — 300MB+)
│   ├── processed/              # Phase 1 outputs (gitignored)
│   └── synthetic/              # Phase 5 generated vendor/material/policy/pending (gitignored)
├── docs/
│   ├── POWER-BI-WALKTHROUGH.md         # 5-page dashboard guide with WHY
│   ├── ABC-XYZ-FRAMEWORK.md            # 9-cell strategy
│   ├── FORECAST-METHODOLOGY.md         # 5-method benchmark methodology
│   ├── MRP-INSIGHTS-FROM-INDUSTRY.md   # Field notes from manufacturing plant
│   ├── data_model.md
│   └── power_bi_handoff.md
├── exports/                    # All Power BI feeds + KPI tables (gitignored)
├── notebooks/                  # Jupyter walk-throughs
├── src/
│   ├── etl.py                  # Phase 1 — M5 → planner tables
│   ├── kpi_engine.py           # Phase 1 — stock risk + planner actions
│   ├── abc_xyz.py              # Phase 2 — Pareto + variability segmentation
│   ├── forecast_benchmark.py   # Phase 4 — 5-method benchmark
│   ├── mrp_engine.py           # Phase 5 — time-phased MRP
│   ├── synthetic_data.py       # Phase 5 — vendor/material/policy/pending generators
│   ├── audit.py
│   ├── config.py
│   ├── exporter.py
│   └── validators.py
├── tests/
├── run_pipeline.py             # Phase 1 entry point
├── run_abc_xyz.py              # Phase 2 entry point
├── run_forecast_benchmark.py   # Phase 4 entry point
└── run_mrp.py                  # Phase 5 entry point
```

## Required raw files (one-time setup)

Download Kaggle M5 dataset (https://www.kaggle.com/datasets/aryayadav0513/m5-forecasting-accuracy) and place 3 files into `data/raw/`:
- `sales_train_evaluation.csv` (or `sales_train_validation.csv`)
- `calendar.csv`
- `sell_prices.csv`

The pipeline will fail fast if one of those files is missing.

## Setup

```powershell
cd "D:\HOC_TAP\inventory-optimization-portfolio"
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Run the pipeline (in order)

```powershell
# Phase 1 — base pipeline (required for all later phases)
python run_pipeline.py
python validate_outputs.py

# Phase 2 — ABC-XYZ classification
python run_abc_xyz.py

# Phase 4 — Forecast benchmark (warning: slow, ~5 minutes for 30 SKU)
python run_forecast_benchmark.py --n-sample 30

# Phase 5 — MRP engine (5000 SKU × 26 weeks = ~2 minutes)
python run_mrp.py

# Tests
pytest
```

## Why this design choice?

Every major decision in this repo is justified in the corresponding docs file. Read those before judging code style choices — they capture *why* each formula/visual/architecture was picked.

- Power BI page choices → `docs/POWER-BI-WALKTHROUGH.md` (Phần 0: Tư duy thiết kế)
- Safety stock formula selection → `docs/MRP-INSIGHTS-FROM-INDUSTRY.md` (Coverage policy vs Classical SS)
- ABC threshold (80/95/100) → `docs/ABC-XYZ-FRAMEWORK.md`
- 5-method forecast benchmark rationale → `docs/FORECAST-METHODOLOGY.md`

## Honest disclosure

- **Inventory simulation** in Phase 1: M5 has no inventory data. Phase 1 generates deterministic simulated on-hand using recent demand + hash-based profiles. Documented in `docs/data_model.md`.
- **Vendor/Material master** in Phase 5: synthetic data generated per `src/synthetic_data.py` (10 vendors × 3 factories, realistic MOQ/MPQ/MOV distributions). Real deployment would pull from ERP master data.
- **Forecast benchmark**: sample 30 SKU stratified by category to keep runtime under 5 minutes. Full M5 (30K SKU) would take ~4 hours with Prophet.

## Story for interview

See "Phần G — Story-telling cho Interview" in `docs/POWER-BI-WALKTHROUGH.md` for STAR template, key talking points, and common recruiter questions.

## Acknowledgments

Field knowledge in `docs/MRP-INSIGHTS-FROM-INDUSTRY.md` distilled from conversations with a Material Control specialist at a US manufacturing plant (anonymized). Their insights on behavioral over-ordering (stop-line PTSD → 5-6 WOS instead of 2), MOV trap (low-value parts force 12 WOS over-orders), and Building Stock Program (VMI/Consignment) elevated this project from textbook to field-grade.
