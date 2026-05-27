# Inventory Optimization Portfolio - Phase 1

Portfolio project for a supply planner workflow using the **M5 retail dataset**.  
Phase 1 builds the data foundation, converts raw retail demand into planner-friendly tables, simulates inventory snapshots, and flags stockout risk for dashboarding in Power BI.

## What this project does

- Ingests raw M5 sales, calendar, and sell-price files from `data/raw/`
- Normalizes the dataset into reusable dimensions and facts
- Aggregates daily sales into weekly demand history for planning analysis
- Simulates on-hand and inbound inventory because raw M5 does not provide inventory balances
- Validates raw input structure before running transforms
- Produces an audit summary so reconciliation issues are visible before dashboarding
- Calculates planner KPIs:
  - average weekly demand
  - rolling 4/8/13 week demand
  - weeks of cover
  - days of cover
  - estimated stockout date
  - demand status vs stock status separation
  - risk band (`Critical`, `Warning`, `Healthy`, `Excess`)
- Exports clean files for Power BI instead of pointing Power BI directly at Kaggle raw files

## Project structure

```text
PROJECT/INVENTORY OPTIMIZATION
|-- data/
|   |-- raw/
|   `-- processed/
|-- docs/
|-- exports/
|-- notebooks/
|-- src/
|-- tests/
|-- run_pipeline.py
`-- validate_outputs.py
```

## Required raw files

Place these Kaggle M5 files into [data/raw](./data/raw):

- `sales_train_validation.csv` or `sales_train_evaluation.csv`
- `calendar.csv`
- `sell_prices.csv`

The pipeline will fail fast if one of those files is missing.

## Setup

```powershell
cd "D:\PATI GROUP\DATA FOR ANTIGRAVITY\TrackingApp\PROJECT\INVENTORY OPTIMIZATION"
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Run the pipeline

```powershell
python run_pipeline.py
python validate_outputs.py
pytest
```

## Main outputs

Processed data:

- `data/processed/dim_item.csv`
- `data/processed/fact_demand_history.csv`
- `data/processed/weekly_demand.csv`
- `data/processed/inventory_snapshot.csv`

Power BI feeds:

- `exports/stock_risk_dashboard_feed.csv`
- `exports/planner_action_list.csv`
- `exports/audit_summary.csv`
- parquet copies for larger-model loading

## Inventory simulation note

M5 has rich demand history but does **not** provide actual inventory on hand or inbound purchase orders.  
For Phase 1, the project creates a deterministic simulated inventory snapshot using recent demand and a stable hash-based inventory profile. This keeps the portfolio reproducible while remaining honest about what is simulated.

The simulation is documented further in [docs/data_model.md](./docs/data_model.md).

## What I borrowed from the MeetupTravel ETL pattern

- Separate `validate -> transform -> audit -> export` stages instead of one monolithic script
- Fail-fast checks on raw source structure before running the heavy logic
- Explicit audit output to support trust and debugging
- Clean handoff artifacts for the downstream reporting layer

## Suggested Power BI pages

- Inventory health overview
- Stockout risk ranking
- Category and store drilldown
- Demand vs cover trend
- Planner action list

## Roadmap

- Phase 2: ABC-XYZ segmentation
- Phase 3: Safety stock and reorder point
- Phase 4: Demand forecasting benchmark with classical and ML models
- Phase 5: PO suggestion engine
