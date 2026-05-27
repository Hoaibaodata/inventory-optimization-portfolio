# Power BI Walkthrough — Inventory Optimization Dashboard

> Hướng dẫn từng bước cho người mới bắt đầu Power BI.
> Mục tiêu: dashboard 5 trang, đủ đẹp + đủ chuyên nghiệp để đưa lên portfolio/CV.

## Phần A — Chuẩn bị (1 lần)

### A1. Cài Power BI Desktop (miễn phí)

Tải tại: https://powerbi.microsoft.com/desktop/ → cài đặt → mở.

> Yêu cầu: Windows 10/11. KHÔNG có bản Mac native — Mac dùng web app hoặc VM.

### A2. Verify exports đã có

Chạy lại pipeline nếu folder rỗng:
```powershell
cd "D:\PATI GROUP\DATA FOR ANTIGRAVITY\TrackingApp\PROJECT\INVENTORY OPTIMIZATION"
.venv\Scripts\Activate.ps1
python run_pipeline.py
```

Verify có các file:
- `exports/stock_risk_dashboard_feed.csv` ← **feed chính**
- `exports/planner_action_list.csv`
- `data/processed/dim_item.csv`
- `data/processed/weekly_demand.csv`
- `data/processed/inventory_snapshot.csv`

---

## Phần B — Tạo file Power BI (`.pbix`)

### B1. Mở Power BI Desktop → tạo file mới

1. File → New (Ctrl+N) — bắt đầu blank
2. File → Save As → đặt tên: `InventoryOptimization.pbix`
3. Lưu trong: `INVENTORY OPTIMIZATION/exports/InventoryOptimization.pbix`

### B2. Import data từ folder Python exports

1. Home tab → **Get Data** → **Text/CSV**
2. Lần lượt import 5 file:

| Lần import | File | Table name (đặt) |
|---|---|---|
| 1 | `data/processed/dim_item.csv` | `dim_item` |
| 2 | `data/processed/weekly_demand.csv` | `weekly_demand` |
| 3 | `data/processed/inventory_snapshot.csv` | `inventory_snapshot` |
| 4 | `exports/stock_risk_dashboard_feed.csv` | `stock_risk` ⭐ |
| 5 | `exports/planner_action_list.csv` | `planner_actions` |

> **Quan trọng:** sau mỗi lần Get Data, bấm **Transform Data** (không phải Load) → kiểm tra data types đúng → bấm Close & Apply. Đặc biệt cột `week_start_date`, `estimated_stockout_date` phải là **Date** type, không phải Text.

### B3. Thiết lập Relationships (Model View)

Bấm icon **Model** ở thanh trái → kéo line nối:

```
dim_item[sku_store_id]  →  weekly_demand[sku_store_id]      (1:*)
dim_item[sku_store_id]  →  inventory_snapshot[sku_store_id] (1:1)
dim_item[sku_store_id]  →  stock_risk[sku_store_id]         (1:1)
dim_item[sku_store_id]  →  planner_actions[sku_store_id]    (1:1)
```

Cross-filter direction: **Single** (mặc định) — không cần đổi.

---

## Phần C — DAX Measures (12 measures cốt lõi)

Bấm right-click trên table `stock_risk` → **New Measure** → paste từng đoạn dưới đây:

### C1. Đếm SKU theo risk band

```dax
Total SKUs = COUNTROWS(stock_risk)

Critical Count = 
    CALCULATE(COUNTROWS(stock_risk), stock_risk[risk_band] = "Critical")

Warning Count = 
    CALCULATE(COUNTROWS(stock_risk), stock_risk[risk_band] = "Warning")

Healthy Count = 
    CALCULATE(COUNTROWS(stock_risk), stock_risk[risk_band] = "Healthy")

Excess Count = 
    CALCULATE(COUNTROWS(stock_risk), stock_risk[risk_band] = "Excess")
```

### C2. Tỷ lệ % theo risk band

```dax
Critical % = 
    DIVIDE([Critical Count], [Total SKUs], 0)

Excess % = 
    DIVIDE([Excess Count], [Total SKUs], 0)
```

> Định dạng: chọn measure → Format → Percentage → 1 decimal.

### C3. Inventory value metrics

```dax
Total Inventory Value = 
    SUM(stock_risk[inventory_value_estimate])

Value At Risk = 
    CALCULATE(
        SUM(stock_risk[inventory_value_estimate]),
        stock_risk[risk_band] IN {"Critical", "Warning"}
    )

Excess Inventory Value = 
    CALCULATE(
        SUM(stock_risk[inventory_value_estimate]),
        stock_risk[risk_band] = "Excess"
    )
```

### C4. Coverage metrics

```dax
Avg Weeks Of Cover = 
    AVERAGE(stock_risk[weeks_of_cover])

Median Weeks Of Cover = 
    MEDIAN(stock_risk[weeks_of_cover])
```

> Median chính xác hơn average khi data có outlier (vài SKU dư rất nhiều → kéo trung bình lên).

### C5. Demand metrics

```dax
Total Weekly Demand = 
    SUM(weekly_demand[weekly_units_sold])

Last 13W Demand = 
    SUM(stock_risk[rolling_13w_demand])
```

---

## Phần D — 5 Dashboard Pages

### Page 1: 📊 Inventory Health Overview (trang đầu)

**Layout:** 4 KPI cards trên cùng + 2 chart bên dưới.

| Visual | Loại | Config |
|---|---|---|
| Card | KPI | Field: `Total SKUs` |
| Card | KPI | Field: `Critical Count`, format: nền đỏ, chữ trắng |
| Card | KPI | Field: `Value At Risk`, format: currency $ |
| Card | KPI | Field: `Avg Weeks Of Cover`, 1 decimal |
| Donut chart | Visual | Legend: `risk_band`, Values: `Total SKUs` |
| Stacked bar | Visual | Y-axis: `cat_id`, Legend: `risk_band`, Values: count |

**Color palette** (View tab → Themes → custom):
- Critical: `#D32F2F` (đỏ)
- Warning: `#F57C00` (cam)
- Healthy: `#388E3C` (xanh lá)
- Excess: `#1976D2` (xanh dương)

### Page 2: 🚨 Stockout Risk Ranking

**Layout:** Table to phía dưới + slicers bên phải.

**Table columns** (kéo từ `stock_risk` + `dim_item`):
- `sku_store_id`
- `cat_id`
- `state_id`
- `risk_band` (conditional formatting bằng màu)
- `available_units`
- `avg_weekly_demand`
- `weeks_of_cover` (conditional formatting: <2 đỏ, 2-4 cam, >4 xanh)
- `estimated_stockout_date`
- `planner_signal`

**Slicers** (panel bên phải):
- `risk_band`
- `cat_id`
- `state_id`
- `store_id`

**Sort:** `risk_band` ASC, `weeks_of_cover` ASC.

### Page 3: 📈 Demand vs Cover Trend (drill-through)

**Setup:** Trang này dành cho 1 SKU cụ thể (drill từ Page 2).

1. Tạo page mới
2. Drag `sku_store_id` từ `dim_item` vào **Drill through filter** (panel Filters)
3. Tick "Allow drill-through to here"

**Visuals:**
- Line chart: X=`week_start_date` từ `weekly_demand`, Y=`weekly_units_sold`
- KPI cards: avg, max, min weekly demand
- Card: `estimated_stockout_date`
- Combo chart: bar (demand) + line (rolling 4W average)

**Cách dùng:** click SKU ở Page 2 → right-click → Drill through → "Demand vs Cover Trend".

### Page 4: 📋 Planner Action List

**Layout:** 1 bảng to chiếm 80% trang.

**Table columns** (từ `planner_actions`):
- `sku_store_id`
- `item_id`
- `risk_band`
- `available_units`
- `weeks_of_cover`
- `planner_signal` ← cột quan trọng nhất, set width to lớn
- `inventory_value_estimate`
- `estimated_stockout_date`

**Filter built-in** (page-level): `risk_band` IN ("Critical", "Warning") only.

**Sort:** đã sort sẵn từ Python (theo risk priority).

### Page 5: 🗺️ Geographic Distribution

**Visuals:**
- Map of US (Filled map): location = `state_id`, color saturation = `Critical Count`
- Stacked bar: Y=`store_id`, Legend=`risk_band`, Values=count
- Matrix: Rows=`cat_id`, Columns=`risk_band`, Values=`Critical %`

---

## Phần E — Polish cuối cùng

### E1. Theme & branding

1. View tab → Themes → **Browse for themes** → pick "Executive" hoặc custom JSON
2. Page background: light grey `#F5F5F5`
3. Logo (optional): Insert → Image → upload logo công ty hoặc avatar bạn

### E2. Page navigation

1. Insert → Buttons → Navigator → **Page navigator**
2. Đặt ở header mỗi trang → tự động list 5 page tabs

### E3. Bookmarks (Story-telling)

Tạo 3 bookmark:
- "Critical only" — filter risk_band = Critical, slicer state = ALL
- "California focus" — filter state_id = CA
- "Reset" — clear all filters

### E4. Tooltips chuyên nghiệp

- Insert → New page → đặt tên "Tooltip — SKU"
- Page Information → Allow use as tooltip → ON
- Page Size → Type = Tooltip
- Drag visuals (mini-chart demand 13W, card avg weekly demand)
- Trên Page 2, ở Table visual → Tooltip → Page → chọn "Tooltip — SKU"

→ Khi hover row → preview chart hiện ra. **Đẹp cực cho portfolio.**

---

## Phần F — Publish cho Portfolio

### F1. Save as `.pbix`

Save thường (Ctrl+S) → file lưu local trong `exports/InventoryOptimization.pbix`.

### F2. Export PDF cho CV

File → Export → Export to PDF → mỗi page thành 1 trang PDF.

Đặt tên: `InventoryOptimization_Demo.pdf` → upload lên CV/GitHub.

### F3. Publish lên Power BI Service (optional)

Cần Microsoft account.

1. Home → **Publish** → chọn workspace "My workspace"
2. Sau khi publish: dashboard có link share → đưa link vào CV
3. Set link **Public** (Anyone with the link) để recruiter click không cần login

### F4. Screenshots cho GitHub README

Mỗi page → Snipping Tool (Win+Shift+S) → screenshot → save vào `exports/screenshots/`.

Add vào `README.md`:
```markdown
## Dashboard Preview

![Overview](exports/screenshots/page1_overview.png)
![Stockout Ranking](exports/screenshots/page2_ranking.png)
```

---

## Tham khảo nhanh

| Lỗi thường gặp | Cách fix |
|---|---|
| Relationship cardinality "ambiguous" | Check `sku_store_id` có duplicate không bằng table view — không được trùng trong `dim_item` |
| `weeks_of_cover` hiện sai number format | Power BI auto-detect Integer; chuyển sang Decimal Number trong Power Query |
| Map of US không show data | `state_id` phải là 2-letter code (CA, TX, WI). Power BI auto map. |
| Date type bị nhận là Text | Transform Data → click cột date → Data Type → Date |
| File CSV quá lớn → load chậm | Dùng Parquet thay vì CSV (`weekly_demand.parquet` đã có sẵn) |

## Story-telling cho interview

Khi recruiter hỏi "tell me about this project":

1. **Problem:** "Trong supply chain, planner phải theo dõi 30K+ SKU. Manual = sai sót, miss critical items."
2. **Approach:** "Tôi build pipeline Python tính DIO, weeks of cover, risk bands → output cho Power BI."
3. **Result (concrete numbers):** "5K SKU sample, identified 87 Critical (1.7%), $X inventory at risk."
4. **Technical depth:** "Used pandas vectorization for 9.7M rows on 8GB machine via stratified sampling. Validation passes daily-to-weekly reconciliation."
5. **Trade-off awareness:** "Inventory snapshot is simulated for portfolio purpose — real deployment would pull from ERP."

Câu cuối quan trọng: chứng tỏ bạn **hiểu trade-off**, không phải vô tư build mà không nghĩ.
