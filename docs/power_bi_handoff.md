# Power BI Handoff

## Recommended data sources

Load these exported files into Power BI:

- `data/processed/dim_item.csv`
- `data/processed/weekly_demand.csv`
- `data/processed/inventory_snapshot.csv`
- `exports/stock_risk_dashboard_feed.csv`
- `exports/planner_action_list.csv`
- `exports/audit_summary.csv`

Do not point Power BI directly to raw Kaggle files. The Python pipeline handles reshaping and business logic first.

## Recommended model relationships

- `dim_item[sku_store_id]` 1:* `weekly_demand[sku_store_id]`
- `dim_item[sku_store_id]` 1:* `inventory_snapshot[sku_store_id]`
- `dim_item[sku_store_id]` 1:* `stock_risk_dashboard_feed[sku_store_id]`
- `dim_item[sku_store_id]` 1:* `planner_action_list[sku_store_id]`

## Suggested report pages

### 1. Inventory Health Overview

- KPI cards:
  - total SKU-store combinations
  - critical item count
  - warning item count
  - estimated inventory value at risk
- stacked column by `risk_band`
- matrix by `cat_id` and `state_id`

### 2. Stockout Risk Ranking

- table ranked by:
  - `risk_band`
  - `weeks_of_cover`
  - `estimated_stockout_date`
- slicers:
  - category
  - department
  - state
  - store

### 3. Demand vs Cover Trend

- line chart: weekly demand for selected SKU-store
- combo chart: demand and weeks of cover
- bookmarks for critical vs excess views

### 4. Planner Action List

- action table using `planner_signal`
- conditional formatting for urgency

## Example DAX ideas

- `Critical Items = CALCULATE(COUNTROWS(stock_risk_dashboard_feed), stock_risk_dashboard_feed[risk_band] = "Critical")`
- `Avg Weeks Of Cover = AVERAGE(stock_risk_dashboard_feed[weeks_of_cover])`
- `Inventory Value At Risk = CALCULATE(SUM(stock_risk_dashboard_feed[inventory_value_estimate]), stock_risk_dashboard_feed[risk_band] IN {"Critical","Warning"})`
