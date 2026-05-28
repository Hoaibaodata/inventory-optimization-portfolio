"""Generate MRP_Engine.xlsx starter — VBA edition of inventory-optimization-portfolio MRP."""
from __future__ import annotations
from pathlib import Path
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

HEADER_FONT = Font(name="Segoe UI", size=11, bold=True, color="FFFFFF")
HEADER_FILL = PatternFill(start_color="1F4E79", end_color="1F4E79", fill_type="solid")
TITLE_FONT = Font(name="Segoe UI", size=18, bold=True, color="1F4E79")


def write_headers(ws, headers):
    for col, header in enumerate(headers, start=1):
        cell = ws.cell(row=1, column=col, value=header)
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.alignment = Alignment(horizontal="left", vertical="center")
    ws.row_dimensions[1].height = 22


def main():
    wb = Workbook()
    wb.remove(wb.active)

    ws_d = wb.create_sheet("Dashboard")
    ws_d["A1"] = "MRP Engine — VBA Edition (mirrors Python src/mrp_engine.py)"
    ws_d["A1"].font = TITLE_FONT
    ws_d.merge_cells("A1:H1")
    workflow = [
        "",
        "20 SKU × 13 weeks scoped for VBA performance (Python version: 5000 SKU × 26w).",
        "",
        "Workflow:",
        "  BƯỚC 1: Generate Sample (20 SKU + 3 vendors + 13w demand + pending + policy)",
        "  BƯỚC 2: Run MRP (time-phased grid with 6 line types: Forecast/Firm/Pending/Supply Reply/Gap/WOS)",
        "",
        "Hoặc bấm 'Run Full MRP' để chạy hết.",
        "",
        "Output layout mimics Milwaukee plant Excel: rows = line types per SKU, columns = weeks W01-W13.",
        "Negative Gap cells highlighted RED (deficit). Color-coded by line type.",
    ]
    for i, line in enumerate(workflow, start=3):
        ws_d.cell(row=i, column=1, value=line).font = Font(name="Segoe UI", size=11, bold=(i in (5, 9, 12)))
        ws_d.merge_cells(start_row=i, start_column=1, end_row=i, end_column=8)
    ws_d.column_dimensions["A"].width = 90

    ws_s = wb.create_sheet("SKU_Master")
    write_headers(ws_s, ["sku_id", "sku_name", "avg_weekly_demand", "sigma_weekly_demand",
                          "unit_price", "moq", "mpq", "mov", "vendor_id", "planning_model"])

    ws_v = wb.create_sheet("Vendors")
    write_headers(ws_v, ["vendor_id", "transit_days", "sigma_transit_days", "factory_location"])

    ws_dm = wb.create_sheet("Demand_Forecast")
    headers = ["sku_id"] + [f"W{w:02d}" for w in range(1, 14)]
    write_headers(ws_dm, headers)

    ws_oh = wb.create_sheet("On_Hand")
    write_headers(ws_oh, ["sku_id", "on_hand_qty"])

    ws_pend = wb.create_sheet("Pending_PO")
    write_headers(ws_pend, ["sku_id", "qty", "eta_week_index"])

    ws_pol = wb.create_sheet("Policy")
    write_headers(ws_pol, ["sku_id", "planning_model", "target_wos", "service_level"])

    ws_p = wb.create_sheet("Parameters")
    write_headers(ws_p, ["parameter_name", "value", "description"])
    params = [
        ("default_target_wos", 2, "Default WOS target for lot-for-lot"),
        ("default_service_level", 0.95, "Default service level (Z = 1.65)"),
        ("horizon_weeks", 13, "Planning horizon"),
    ]
    for i, (n, v, d) in enumerate(params, start=2):
        ws_p.cell(row=i, column=1, value=n)
        ws_p.cell(row=i, column=2, value=v)
        ws_p.cell(row=i, column=3, value=d)
    ws_p.column_dimensions["A"].width = 24
    ws_p.column_dimensions["C"].width = 55

    ws_mrp = wb.create_sheet("MRP_Grid")
    write_headers(ws_mrp, headers)

    ws_log = wb.create_sheet("Log")
    write_headers(ws_log, ["Timestamp", "Level", "Source", "Message"])

    out = Path(__file__).resolve().parent / "MRP_Engine.xlsx"
    wb.save(out)
    print(f"[OK] Tao xong: {out}")
    print("Buoc tiep theo: Save As .xlsm > Import 5 .bas > add 4 buttons.")


if __name__ == "__main__":
    main()
