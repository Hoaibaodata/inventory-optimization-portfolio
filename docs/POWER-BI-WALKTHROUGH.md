# Power BI Walkthrough — Inventory Optimization Dashboard

> Hướng dẫn từng bước cho newbie + **giải thích TẠI SAO mỗi quyết định**.
> Mục tiêu: dashboard 5 trang, đủ đẹp + đủ chuyên nghiệp để đưa lên portfolio/CV.

---

## Phần 0 — Tư duy thiết kế dashboard (đọc TRƯỚC khi bắt đầu)

Đây là phần quan trọng nhất. **Không hiểu phần này = build dashboard rỗng, không thuyết phục được recruiter.**

### Why này quan trọng?

Dashboard không phải "vẽ chart đẹp". Dashboard là **kể câu chuyện** trong < 30 giây để người xem RA QUYẾT ĐỊNH. Demand Planner thật sự dùng dashboard để:
- Sáng 8h: mở dashboard → "có 87 SKU Critical, $X value at risk" → ưu tiên xử lý
- Họp S&OP thứ 6: bảo cáo với boss "tuần này 5% SKU vào vùng Warning"
- Quý cuối: review trend → đề xuất tăng safety stock cho category nào

→ Dashboard tốt = **giúp ra quyết định nhanh**, không phải đẹp.

### 3 nguyên tắc thiết kế dashboard supply chain

#### 1. Pyramid Principle (Quan trọng nhất trên cùng)

```
Top:    KPI cards (1 con số, 1 message)         ← Đọc 3 giây hiểu
Middle: Charts (xu hướng, phân bố)              ← Đọc 10 giây
Bottom: Table chi tiết (drill down nếu cần)    ← Đọc 30 giây+
```

**Tại sao:** Mắt người scan từ TRÊN xuống DƯỚI, TRÁI sang PHẢI. Boss xem nhiều dashboard 1 ngày — không có thời gian đọc bottom-up.

#### 2. Color Psychology (Màu mang nghĩa)

| Màu | Cảm xúc | Dùng cho |
|---|---|---|
| 🔴 Đỏ `#D32F2F` | Báo động, cần action ngay | Critical |
| 🟠 Cam `#F57C00` | Cảnh báo nhẹ, sắp critical | Warning |
| 🟢 Xanh lá `#388E3C` | Ổn, không cần lo | Healthy |
| 🔵 Xanh dương `#1976D2` | Thông tin, không nguy hiểm | Excess (dư) |

**Tại sao chọn 4 màu này:** Đây là **Material Design palette** của Google — đã test với hàng triệu user, color-blind friendly. Tránh dùng đỏ + xanh lá đậm cạnh nhau (8% nam giới color-blind không phân biệt được).

**Tại sao Excess là xanh dương (không phải vàng/cam):** Excess KHÔNG phải "lỗi" — chỉ là dư hàng. Cùng màu cam với Warning sẽ làm planner xử lý sai ưu tiên.

#### 3. Storytelling Flow (Thứ tự pages quan trọng)

```
Page 1: Inventory Health Overview         ← "Tình hình chung như nào?"
Page 2: Stockout Risk Ranking             ← "SKU nào đang nguy hiểm nhất?"
Page 3: Demand vs Cover Trend (drill-through) ← "Tại sao SKU X nguy hiểm?"
Page 4: Planner Action List               ← "Tôi cần làm gì cụ thể?"
Page 5: Geographic Distribution           ← "Vấn đề ở vùng/store nào?"
```

**Tại sao thứ tự này:**
- Page 1 = **diagnosis** (chẩn đoán) — như bác sĩ xem nhiệt độ, huyết áp
- Page 2 = **prioritization** — bệnh nhân nào cấp cứu trước
- Page 3 = **root cause** — tại sao bệnh nhân đó nặng
- Page 4 = **prescription** — đơn thuốc
- Page 5 = **epidemiology** — bệnh có lan rộng theo vùng không

Đây là tư duy của bác sĩ ER, áp dụng cho supply chain. Recruiter thấy thứ tự này = biết bạn có **mental model rõ ràng**.

#### 4. 3-Second Rule

Khi recruiter mở dashboard, họ có **3 giây để impressed hoặc bỏ qua**. Test: bạn nhắm mắt 3 giây, mở mắt, nhìn trang Overview → nắm được bao nhiêu insight?

Phải biết ngay:
- Tổng SKU bao nhiêu
- Có bao nhiêu Critical
- Value at risk là $X
- Avg weeks of cover là Y tuần

→ 4 con số này = 4 KPI cards trên cùng Page 1. **Đó là lý do chọn 4 KPI cards, không phải 2 hay 8.**

---

## Phần A — Chuẩn bị (1 lần)

### A1. Cài Power BI Desktop (miễn phí)

Tải tại: https://powerbi.microsoft.com/desktop/ → cài đặt → mở.

**Tại sao Power BI Desktop (không phải Service):** Desktop **miễn phí 100%**, không cần đăng ký, đủ để build full dashboard. Service yêu cầu work/school email — sẽ giải quyết ở Phần F.

> Yêu cầu: Windows 10/11. KHÔNG có bản Mac native — Mac dùng web app hoặc VM.

### A2. Verify exports đã có

Chạy lại pipeline nếu folder rỗng:
```powershell
cd "D:\HOC_TAP\inventory-optimization-portfolio"
.\.venv\Scripts\Activate.ps1
python run_pipeline.py
python run_abc_xyz.py
```

**Tại sao cần chạy lại:** File CSV exports không commit lên GitHub (gitignore — vì có thể >100MB). Mỗi lần clone repo về máy mới, phải chạy lại pipeline để regenerate.

Verify có các file:
- `exports/stock_risk_dashboard_feed.csv` ← **feed chính**
- `exports/planner_action_list.csv`
- `exports/abc_xyz_classification.csv`
- `data/processed/dim_item.csv`
- `data/processed/weekly_demand.csv`
- `data/processed/inventory_snapshot.csv`

---

## Phần B — Tạo file Power BI (`.pbix`)

### B1. Mở Power BI Desktop → tạo file mới

1. File → New (Ctrl+N) — bắt đầu blank
2. File → Save As → đặt tên: `InventoryOptimization.pbix`
3. Lưu trong: `exports/InventoryOptimization.pbix` cùng folder repo

**Tại sao lưu trong `exports/`:** File `.pbix` là **output cuối cùng** cho recruiter. Để cùng folder với screenshots + PDF để gộp 1 chỗ.

### B2. Import data từ folder exports

1. Home tab → **Get Data** → **Text/CSV**
2. Lần lượt import 6 file:

| # | File | Table name | Vai trò |
|---|---|---|---|
| 1 | `data/processed/dim_item.csv` | `dim_item` | Dimension table (master data SKU) |
| 2 | `data/processed/weekly_demand.csv` | `weekly_demand` | Fact table (lịch sử demand) |
| 3 | `data/processed/inventory_snapshot.csv` | `inventory_snapshot` | Fact table (tồn kho 1 snapshot) |
| 4 | `exports/stock_risk_dashboard_feed.csv` | `stock_risk` ⭐ | **Bảng chính cho dashboard** |
| 5 | `exports/planner_action_list.csv` | `planner_actions` | Top 50 action items |
| 6 | `exports/abc_xyz_classification.csv` | `abc_xyz` | ABC-XYZ classification |

**Tại sao chia thành 6 table thay vì 1 table to:**
- Đây là **star schema** chuẩn của data warehouse: 1 dimension table (dim_item) + nhiều fact table
- Dim_item chứa thông tin "không thay đổi theo thời gian" (item_id, category, store, state)
- Fact tables chứa số liệu "thay đổi theo thời gian" (demand, inventory level)
- Star schema **nhanh hơn 10× single big table** khi filter/group trong Power BI
- Đây là kiến thức Demand Planner cấp senior PHẢI biết

> **Quan trọng:** sau mỗi lần Get Data, bấm **Transform Data** (KHÔNG phải Load) → kiểm tra data types → bấm Close & Apply.

**Tại sao Transform Data thay vì Load thẳng:** Power BI auto-detect data type đôi khi sai. Cột `week_start_date` có thể bị nhận là Text → chart timeline không vẽ được. Phải vào Transform Data → set Date type rõ ràng. **Sai 1 lần ở đây = phải redo cả dashboard.**

### B3. Thiết lập Relationships (Model View)

Bấm icon **Model** ở thanh trái → kéo line nối:

```
dim_item[sku_store_id]  →  weekly_demand[sku_store_id]      (1:*)
dim_item[sku_store_id]  →  inventory_snapshot[sku_store_id] (1:1)
dim_item[sku_store_id]  →  stock_risk[sku_store_id]         (1:1)
dim_item[sku_store_id]  →  planner_actions[sku_store_id]    (1:1)
dim_item[sku_store_id]  →  abc_xyz[sku_store_id]            (1:1)
```

**Tại sao cần Relationships:**
- Khi slice theo `cat_id` trong dim_item → Power BI phải biết filter table khác như nào
- Không có relationship → slicer KHÔNG ảnh hưởng visual khác → dashboard bị "rời rạc"
- Relationship 1:* = "1 dim, nhiều fact" (1 SKU có nhiều weekly_demand records)
- Relationship 1:1 = "1 dim, 1 fact" (1 SKU có 1 risk snapshot)

Cross-filter direction: **Single** (mặc định).

**Tại sao Single, không phải Both:** Both filter direction là **anti-pattern** — gây slow query + circular dependency. Chỉ dùng Both khi bắt buộc (rất hiếm).

---

## Phần C — DAX Measures (12 measures cốt lõi)

Bấm right-click trên table `stock_risk` → **New Measure** → paste từng đoạn dưới đây.

**Tại sao dùng Measure thay vì Calculated Column:**
- Calculated Column: tính SẴN cho mỗi row → tốn RAM, không filter context
- Measure: tính ĐỘNG theo filter của visual hiện tại → flexible, ít RAM
- Rule of thumb Demand Planner: **mọi KPI đều phải là Measure**, không phải Column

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

**Tại sao 4 measure riêng thay vì 1 measure dùng SWITCH:**
- 4 measure riêng → mỗi cái 1 KPI card → recruiter thấy ngay
- 1 measure SWITCH → chỉ dùng được trong table/matrix, không làm KPI card được
- 4 measure giúp linh hoạt: 1 card cho Critical, 1 card cho Total, mix tự do

### C2. Tỷ lệ % theo risk band

```dax
Critical % = 
    DIVIDE([Critical Count], [Total SKUs], 0)

Excess % = 
    DIVIDE([Excess Count], [Total SKUs], 0)
```

> Format: chọn measure → Format → Percentage → 1 decimal.

**Tại sao dùng DIVIDE thay vì `/`:**
- `[A] / [B]` → nếu B = 0 → error `#DIV/0!` → visual break
- `DIVIDE([A], [B], 0)` → nếu B = 0 → return 0, không error
- Best practice DAX: **luôn dùng DIVIDE**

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

**Tại sao tính "Value At Risk" gộp Critical + Warning:**
- Đây là thuật ngữ tài chính chuẩn — "Value at Risk" (VaR)
- Critical = đã/sắp stockout → mất sale
- Warning = sắp critical → preventive concern
- Gộp lại = "tổng value cần chú ý". Boss thấy con số này → dễ ra quyết định "tăng PO budget cuối tháng"

### C4. Coverage metrics

```dax
Avg Weeks Of Cover = 
    AVERAGE(stock_risk[weeks_of_cover])

Median Weeks Of Cover = 
    MEDIAN(stock_risk[weeks_of_cover])
```

**Tại sao tính cả Average lẫn Median:**
- Demand data có **long-tail distribution** — vài SKU dư cực nhiều (excess) sẽ kéo Average lên
- Average = 6.5 tuần nhưng Median = 3.2 tuần → có nghĩa **một nửa SKU dưới 3.2 tuần**, không phải "trung bình 6.5 tuần"
- Trong interview, dùng cả 2 và nói "median chính xác hơn average cho data lệch" → ăn điểm thống kê

### C5. Demand metrics

```dax
Total Weekly Demand = 
    SUM(weekly_demand[weekly_units_sold])

Last 13W Demand = 
    SUM(stock_risk[rolling_13w_demand])
```

**Tại sao 13 weeks (không phải 12 hay 14):**
- 13 weeks = **1 quarter** (3 tháng × 4.33 tuần/tháng ≈ 13)
- Quarter là chu kỳ planning chuẩn industry (S&OP)
- M5 dataset có nhiều seasonal patterns lặp 13 tuần (Easter, Christmas...)

---

## Phần D — 5 Dashboard Pages

### Page 1: 📊 Inventory Health Overview (trang đầu)

**Layout:** 4 KPI cards trên cùng + 2 chart bên dưới.

**Tại sao trang này là trang đầu:** Recruiter mở dashboard → 3 giây đầu định nghĩa ấn tượng. KPI cards = **headline newspaper**, summary của toàn dashboard.

| Visual | Loại | Config | **Tại sao chọn** |
|---|---|---|---|
| Card | KPI | Field: `Total SKUs` | Context: bạn đang quản lý bao nhiêu SKU |
| Card | KPI | Field: `Critical Count`, nền đỏ | Urgency: bao nhiêu cần action ngay |
| Card | KPI | Field: `Value At Risk`, format $ | Financial impact: boss quan tâm tiền nhất |
| Card | KPI | Field: `Avg Weeks Of Cover`, 1 decimal | Operational: tổng quan health |
| Donut chart | Visual | Legend: `risk_band`, Values: `Total SKUs` | **Tỷ lệ** Critical/Warning/Healthy/Excess. Donut > pie vì middle space cho total |
| Stacked bar | Visual | Y-axis: `cat_id`, Legend: `risk_band` | Category nào có nhiều Critical nhất → focus area |

**Tại sao donut chart, không phải pie:**
- Donut có **lỗ ở giữa** → đặt `Total SKUs` ở giữa cho clean
- Pie chart bị design industry **deprecated** từ 2015+ — donut là chuẩn mới
- Recruiter Power BI senior nhìn pie → "old-school", nhìn donut → "modern"

**Tại sao stacked bar (không phải clustered bar):**
- Stacked: thấy **tổng count + thành phần risk band** cùng 1 lần
- Clustered: chỉ thấy thành phần, không thấy tổng
- Cho category insight: "FOODS category có 1500 SKU, trong đó 200 Critical" — stacked thấy ngay

**Color palette** (View tab → Themes → custom JSON):
```json
{
  "name": "Inventory Health",
  "dataColors": ["#D32F2F", "#F57C00", "#388E3C", "#1976D2"]
}
```

### Page 2: 🚨 Stockout Risk Ranking

**Layout:** Table to phía dưới + slicers bên phải.

**Tại sao trang này thứ 2:** Sau khi nhìn overview (Page 1) → "có 87 Critical" → planner sẽ hỏi "87 cái đó là cái nào?" → Page 2 trả lời ngay.

**Table columns:**
- `sku_store_id`, `cat_id`, `state_id`
- `risk_band` (conditional formatting — màu theo palette)
- `available_units`, `avg_weekly_demand`
- `weeks_of_cover` (conditional formatting: <2 đỏ, 2-4 cam, >4 xanh)
- `estimated_stockout_date`
- `planner_signal`

**Tại sao conditional formatting trên `weeks_of_cover`:**
- Mắt người scan 5000 row text rất chậm
- Visual encoding (màu) **nhanh hơn 10×** text reading
- Hard-coded threshold <2 / 2-4 / >4 = giống risk_band logic → đồng nhất

**Slicers** (panel bên phải): `risk_band`, `cat_id`, `state_id`, `store_id`.

**Tại sao 4 slicer này:**
- 4 dimension chính planner thường filter (risk, category, geography state, store)
- Đặt PHÍA PHẢI → table to bên trái → tỷ lệ visual 80/20
- KHÔNG nên có quá 5 slicer / page → cluttered

**Sort:** `risk_band` ASC, `weeks_of_cover` ASC.

**Tại sao sort thế:** Critical đầu tiên, trong Critical thì cái nào sắp hết hàng nhất lên top → planner đọc top-down, làm việc theo thứ tự ưu tiên.

### Page 3: 📈 Demand vs Cover Trend (drill-through)

**Setup:** Trang này dành cho 1 SKU cụ thể (drill từ Page 2).

**Tại sao drill-through (không phải filter cùng page):**
- Filter cùng page → muốn xem trend cho SKU khác phải un-filter + re-filter → 4-5 clicks
- Drill-through → right-click → 1 click sang page mới đã filter sẵn SKU đó
- **UX chuẩn enterprise BI** — Demand Planner senior recognize ngay

Setup:
1. Tạo page mới
2. Drag `sku_store_id` từ `dim_item` vào **Drill through filter** (panel Filters)
3. Tick "Allow drill-through to here"

**Visuals:**
- **Line chart:** X=`week_start_date` từ `weekly_demand`, Y=`weekly_units_sold` — **xu hướng theo thời gian**
- KPI cards: avg, max, min weekly demand
- Card: `estimated_stockout_date`
- **Combo chart:** bar (demand) + line (rolling 4W average)

**Tại sao combo chart bar + line:**
- Bar = data thật (weekly raw)
- Line = smoothed (4W moving average)
- Combo cho thấy **noise vs trend** rõ ràng — đây là cách Statistical Process Control hiển thị

**Tại sao 4W rolling:**
- 4 tuần ≈ 1 tháng → smooth weekly noise mà không miss seasonal shift
- < 4W = còn noise; > 8W = miss inflection point

### Page 4: 📋 Planner Action List

**Layout:** 1 bảng to chiếm 80% trang.

**Tại sao trang này tách riêng (không gộp Page 2):**
- Page 2 = **diagnosis** (chẩn đoán) — tất cả SKU rủi ro
- Page 4 = **prescription** (đơn thuốc) — top 50 actions cụ thể với recommendation
- Hai mục đích khác nhau → 2 trang khác nhau

Table columns: `sku_store_id`, `item_id`, `risk_band`, `available_units`, `weeks_of_cover`, `planner_signal` (cột quan trọng nhất), `inventory_value_estimate`, `estimated_stockout_date`.

**Tại sao `planner_signal` to nhất:**
- Đây là cột **action-oriented**: "Expedite replenishment or rebalance supply"
- Recruiter scroll qua → đọc planner_signal column = thấy ngay value của tool

**Filter built-in** (page-level): `risk_band` IN ("Critical", "Warning") only.

**Tại sao filter sẵn:** Planner mở Page 4 không phải để xem Healthy SKU → chỉ Critical/Warning có actionable. Filter sẵn save click.

### Page 5: 🗺️ Geographic Distribution

**Visuals:**
- Map of US (Filled map): location = `state_id`, color saturation = `Critical Count`
- Stacked bar: Y=`store_id`, Legend=`risk_band`, Values=count
- Matrix: Rows=`cat_id`, Columns=`risk_band`, Values=`Critical %`

**Tại sao có Page 5 geography:**
- M5 có 3 states (CA, TX, WI) × nhiều stores → geography là dimension quan trọng
- Map of US → recruiter Mỹ thấy "ah, planner hiểu retail US"
- Real supply chain pattern: **Critical SKU phân bố không đều** theo store/state — geography page show insight này

---

## Phần E — Polish cuối cùng

### E1. Theme & branding

1. View tab → Themes → **Browse for themes** → pick "Executive"
2. Page background: light grey `#F5F5F5`
3. Logo (optional): Insert → Image

**Tại sao light grey, không phải white:**
- White background gây mỏi mắt khi xem lâu
- `#F5F5F5` (off-white) = chuẩn enterprise (LinkedIn, Notion, GitHub đều dùng)
- Card/visual nền trắng nổi bật trên grey → contrast tốt hơn

### E2. Page navigation

Insert → Buttons → Navigator → **Page navigator** ở header mỗi trang.

**Tại sao cần page navigator:**
- Recruiter không quen Power BI có thể không biết bấm tab dưới
- Page navigator = visible button → UX self-explanatory

### E3. Bookmarks (Story-telling)

Tạo 3 bookmark: "Critical only", "California focus", "Reset".

**Tại sao có bookmark:**
- Trong interview demo, bạn click bookmark → instant switch perspective → recruiter wow
- Bookmark = **pre-built story** — chứng minh bạn biết user journey

### E4. Tooltips chuyên nghiệp

Insert → New page → "Tooltip — SKU" → Page Info → Tooltip → ON.

Trên Page 2 table → Tooltip → Page → "Tooltip — SKU".

**Tại sao custom tooltip:**
- Default tooltip = chỉ hiện cell value
- Custom tooltip = preview mini-chart khi hover row
- Đây là **signature feature** của Power BI senior — recruiter nhìn → "wow, biết advanced features"

---

## Phần F — Publish cho Portfolio (KHÔNG cần work account)

⚠️ **Power BI Service yêu cầu work/school email** — bạn dùng Gmail cá nhân không sign up được. Đây là 4 cách thay thế:

### F1. Screenshots PNG (đơn giản nhất, đề xuất nhất) ⭐

**Tại sao screenshots quan trọng:** Recruiter mở repo GitHub → thấy ảnh ngay trên trang chủ (README render PNG inline) → impressed trước khi click sâu.

Quy trình:
1. Trong Power BI Desktop, chuyển sang fullscreen (View → Full Screen Mode hoặc F11)
2. Mỗi page → bấm **Win+Shift+S** → snip → save vào `exports/screenshots/page1_overview.png`, `page2_ranking.png`, ...
3. Edit README.md ở root repo, thêm section:

```markdown
## 📸 Dashboard Preview

### Inventory Health Overview
![Overview](exports/screenshots/page1_overview.png)

### Stockout Risk Ranking
![Ranking](exports/screenshots/page2_ranking.png)

### Demand Trend (Drill-through)
![Trend](exports/screenshots/page3_trend.png)

### Planner Action List
![Actions](exports/screenshots/page4_actions.png)

### Geographic Distribution
![Geography](exports/screenshots/page5_geography.png)
```

Commit + push → ảnh tự render trên https://github.com/Hoaibaodata/inventory-optimization-portfolio

### F2. Export PDF (gửi attachment qua email)

File → Export → **Export to PDF** → save `exports/InventoryOptimization_Demo.pdf`.

**Tại sao có PDF:**
- Recruiter Mỹ/Âu thường print resume/portfolio review → PDF in được, PNG không hợp print
- Attach PDF vào email apply job → "see dashboard demo attached"

Commit lên GitHub: `git add exports/InventoryOptimization_Demo.pdf`. File ~2-5MB, OK.

### F3. Commit `.pbix` file lên repo

Save `exports/InventoryOptimization.pbix` → commit lên GitHub.

**Tại sao có `.pbix`:**
- Recruiter Power BI fluent → tải `.pbix` về Power BI Desktop của họ → interact với data thật
- Chứng minh **code reproducible** — không chỉ ảnh đẹp mà tool chạy được
- File size 1-5MB, OK cho git

⚠️ Đảm bảo `.pbix` KHÔNG chứa data confidential (M5 public OK).

### F4. Microsoft 365 Dev Program (link tương tác — advanced)

Nếu muốn share **link live dashboard** (như Tableau Public):

**Tại sao chọn cách này:** Recruiter click link → mở browser → thấy dashboard sống động, có thể click slicer/filter → impressed nhất.

Setup (30 phút):
1. Sign up free: https://developer.microsoft.com/en-us/microsoft-365/dev-program
2. Microsoft cấp tenant `yourname.onmicrosoft.com` + Power BI Pro license trial **90 ngày renewable**
3. Login Power BI Desktop bằng email tenant đó
4. Home → **Publish** → workspace "My workspace"
5. Sau khi publish: vào https://app.powerbi.com → workspace → dashboard → Share → "Anyone with the link" → copy link → put in CV

**Trade-off:**
- ✅ Pro: Link tương tác sống động — most impressive
- ❌ Con: 90 ngày phải sign in dev program để renew. Dễ quên → link die.

### Đề xuất combo cho CV: **F1 + F2 + F3**

20 phút tổng. Recruiter mở repo có:
- Screenshots inline trong README (đẹp instant)
- PDF download xem offline
- `.pbix` để pro recruiter tải về tương tác

F4 nếu có thời gian thêm 30 phút.

---

## Phần G — Story-telling cho Interview

Khi recruiter hỏi "tell me about this project":

### Template 4-part STAR

**S — Situation:**
> "Trong supply chain, planner phải manage 5000-30000 SKU. Manual review từng SKU = impossible. Tôi build pipeline tự động để identify critical SKU + recommend action."

**T — Task:**
> "Mục tiêu là build end-to-end: từ raw retail demand (Kaggle M5 dataset, 30K SKU x 5 năm) → pipeline ETL Python → Power BI dashboard cho planner action."

**A — Action:**
> "Phase 1: Python pipeline với pandas — tính DIO, weeks of cover, simulate inventory (M5 không có inventory data). Phase 2: ABC-XYZ classification → 9-cell strategy matrix. Phase 4: benchmarked 5 forecasting methods (Naive, Moving Average, Holt-Winters, Prophet, XGBoost) trên 30 SKU stratified sample. Power BI: 5-page dashboard với star schema + 12 DAX measures + drill-through tooltips."

**R — Result:**
> "Identified Pareto: 5% SKU mang 80% revenue, trong đó cell AZ (high value + erratic) là 1.5% SKU nhưng 30% revenue — đây là focus area cho safety stock investment. Holt-Winters benchmark thắng MAE với runtime 18ms/SKU vs Prophet 2.6s/SKU — confirm classical method chuẩn cho weekly retail data."

### Key talking points (chuẩn bị sẵn)

1. **"Tại sao chọn M5 dataset"** — Industry benchmark, đủ data cho all methods, public.
2. **"Tại sao sample 5000 SKU"** — Trade-off RAM 8GB vs reproducibility. Production scale-out via Spark/Dask.
3. **"Tại sao Holt-Winters thắng"** — M5 không có external features (promo, price). Có price/promo → XGBoost sẽ thắng.
4. **"Tại sao chia 5 page"** — Pyramid: diagnosis → priority → root cause → prescription → epidemiology.
5. **"Tại sao Median, không Average"** — Long-tail distribution. Average kéo lên bởi excess outliers.

### Câu hỏi recruiter hay hỏi (chuẩn bị sẵn answer)

**Q: "What if data is bigger? 1M SKU?"**
> A: "Hiện pipeline single-machine pandas. Scale-out: Spark/Dask. Hoặc partition by category + parallel. Architecture refactor 1-2 ngày."

**Q: "Why not deep learning?"**
> A: "Deep learning (LSTM, Transformer) overkill cho M5. Holt-Winters MAE chỉ kém 5% nhưng runtime 100× nhanh hơn. Trade-off interpretability quan trọng cho planner — boss hỏi 'tại sao forecast 1000 units?' phải giải thích được."

**Q: "What about supply-side disruption (COVID, war)?"**
> A: "Hiện model chỉ dùng historical demand. Cần thêm external signal: news sentiment, supplier health, geopolitical risk score. Roadmap Phase 6."

---

## Tham khảo nhanh — Lỗi thường gặp

| Lỗi | Cách fix | Tại sao xảy ra |
|---|---|---|
| Relationship "ambiguous" | Check `sku_store_id` duplicate trong dim_item | Star schema yêu cầu dim key unique |
| `weeks_of_cover` hiện sai format | Power Query → Decimal Number | Auto-detect nhận là Integer |
| Map không hiện data | `state_id` phải 2-letter code (CA, TX, WI) | Power BI geocode theo ISO code |
| Date bị Text | Transform Data → cột date → Data Type → Date | Default detect Text nếu có null |
| CSV quá lớn load chậm | Dùng Parquet (`weekly_demand.parquet`) | Parquet nén 10× + read 5× nhanh |
| DAX `#DIV/0!` | Thay `/` bằng `DIVIDE([A], [B], 0)` | Best practice DAX |

---

## Roadmap mở rộng

- [ ] Page 6: ABC-XYZ Matrix heatmap (9 cells)
- [ ] Real-time refresh (Power BI Gateway nếu có Service)
- [ ] Mobile layout (Power BI mobile app)
- [ ] Alerts: email khi Critical Count > X
- [ ] What-if parameter: simulate "if safety stock +10% thì sao"
- [ ] Anomaly detection visual (built-in AI feature)
