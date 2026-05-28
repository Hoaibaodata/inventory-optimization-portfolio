# MRP Engine — VBA Setup

> **Scope:** Simplified MRP engine in VBA. 20 SKU × 13 weeks (vs Python's 5000 × 26).
> **Why simplified:** VBA loops 130K cells in ~5-10 sec; Python pandas does it in 2 sec via vectorization. For VBA-only environment, this scope is realistic.

## Bước 1 — Generate starter

```powershell
cd "D:\HOC_TAP\inventory-optimization-portfolio\vba_version"
python generate_starter_xlsx.py
```

## Bước 2 — Save As .xlsm

`MRP_Engine.xlsx` → Save As → **Excel Macro-Enabled Workbook** → `MRP_Engine.xlsm`

## Bước 3 — Import 5 modules

Alt+F11 → Import 5 .bas: M0, M1, M2, M3, M4, M5

## Bước 4 — Tạo 4 nút trên Dashboard

| Caption | Macro |
|---|---|
| 🚀 **Run Full MRP** | `Action_RunFullMRP` |
| 📥 Generate Sample | `Action_GenerateSample` |
| 📊 Run MRP | `Action_RunMRP` |
| 🔄 Reset MRP Grid | `Action_ResetMRPGrid` |

## Bước 5 — Chạy thử

Bấm **Run Full MRP** → expect:

- Sheet `SKU_Master`: 20 SKU với MOQ/MPQ/MOV/vendor
- Sheet `Vendors`: 3 vendors (TQ/US/VN với transit time khác nhau)
- Sheet `Demand_Forecast`: matrix SKU × W01..W13
- Sheet `On_Hand`: 20 SKU với initial stock
- Sheet `Pending_PO`: ~30% SKU có pending arrivals
- Sheet `Policy`: planning model per SKU (mix lot_for_lot + classical Z variants)
- Sheet `MRP_Grid`: **6 row per SKU × 13 columns**:
  - **Forecast** (blue) — demand dự báo
  - **Firm** (blue) — demand đã chốt
  - **Pending** (yellow) — IQC arrivals
  - **Supply Reply** (green) — orders engine suggests
  - **Gap** (orange) — running balance, RED if negative
  - **WOS** (purple) — weeks of cover

Layout mimics Milwaukee plant Excel screenshots from the field-knowledge doc.

## UDFs Available

```excel
=SS_LotForLot(target_wos, avg_weekly_demand)
=SS_ClassicalZFixedLT(service_level, sigma_d, lt_weeks)
=SS_ClassicalZFullVar(service_level, sigma_d, lt_weeks, avg_d, sigma_lt_weeks)
=ComputeSafetyStock(model_name, avg_d, sigma_d, lt_weeks, sigma_lt_weeks, [target_wos], [service_level])
=ApplyOrderConstraints(qty_needed, moq, mpq, [mov], [unit_price])
=CheckMOVViolation(qty, unit_price, mov)
```

Use them directly in Excel cells without buttons.

## Logic giống Python version

- 2-pass MRP: identify deficit → backshift orders by LT
- Time-phased availability: pending arrives WEEK ETA (not naive sum)
- EXPEDITE detection: deficit before LT can deliver
- Constraint chain: max(qty, MOQ) → ceiling(qty/MPQ) × MPQ → check MOV

## Patterns demonstrated

| Module | VBA pattern |
|---|---|
| M1 | UDFs with optional parameters, `Application.WorksheetFunction.NormSInv` |
| M2 | `Application.Ceiling` for MPQ rounding |
| M3 | Multi-sheet aggregation, Dictionary lookups, 2D arrays via ByRef, conditional row coloring |
| M4 | Multi-sheet sample data generation with seeded RNG |
| M5 | Action router |
