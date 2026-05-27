# Data Model Notes

## Canonical tables

### `dim_item`

Reference table at the SKU-store grain.

Fields:

- `sku_store_id`
- `item_id`
- `dept_id`
- `cat_id`
- `store_id`
- `state_id`
- `avg_sell_price`
- `latest_sell_price`

### `fact_demand_history`

Daily demand history after melting M5 `d_*` columns.

Fields:

- `sku_store_id`
- `item_id`
- `dept_id`
- `cat_id`
- `store_id`
- `state_id`
- `d`
- `date`
- `wm_yr_wk`
- `wday`
- `month`
- `year`
- `units_sold`
- `week_start_date`
- `week_end_date`

### `weekly_demand`

Weekly planning table used by KPI logic and future forecasting phases.

Fields:

- `sku_store_id`
- `item_id`
- `dept_id`
- `cat_id`
- `store_id`
- `state_id`
- `wm_yr_wk`
- `week_start_date`
- `week_end_date`
- `year`
- `month`
- `weekly_units_sold`

### `inventory_snapshot`

Simulated inventory position at the latest available week.

Fields:

- `sku_store_id`
- `avg_weekly_demand`
- `last_4w_demand`
- `last_8w_demand`
- `last_13w_demand`
- `demand_std_13w`
- `inventory_profile`
- `simulated_cover_weeks`
- `simulated_on_hand_units`
- `simulated_inbound_units`
- `snapshot_date`

### `stock_risk_dashboard_feed`

Planner-facing KPI output for dashboarding.

Fields:

- `risk_band`
- `demand_status`
- `available_units`
- `weeks_of_cover`
- `days_of_cover`
- `estimated_stockout_date`
- `stockout_week_label`
- `planner_signal`
- `inventory_value_estimate`

## Inventory simulation logic

M5 does not include physical stock balances. To keep Phase 1 useful for supply planning, the project derives a reproducible inventory snapshot:

1. Take the latest 13 weeks of weekly demand for each SKU-store.
2. Calculate average weekly demand and demand volatility.
3. Assign each SKU-store a stable inventory profile using a hash of `sku_store_id`.
4. Convert the profile into target cover weeks:
   - `critical`: 0.8 weeks
   - `warning`: 2.2 weeks
   - `healthy`: 5.0 weeks
   - `excess`: 10.0 weeks
5. Simulate:
   - `simulated_on_hand_units`
   - `simulated_inbound_units` for riskier items

This is a portfolio assumption, not a claim about real company inventory.

## Why weekly grain first

Supply planners typically reason in weekly buckets for:

- 3 to 8 week planning windows
- replenishment timing
- risk review meetings
- supplier follow-up cadence

Weekly grain also sets up cleanly for the future forecasting phase.
