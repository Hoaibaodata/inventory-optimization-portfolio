# MRP Insights from Industry — Field Notes

> **Source:** Bạn của user làm Material Control tại 1 nhà máy sản xuất ở Milwaukee (US).
> **Mục đích:** Distill kiến thức MRP thực tế từ industry, KHÔNG phải textbook.
> **Date:** 2026-05-28
> **Status:** Tham khảo cho design decisions của Phase 5 MRP engine.

---

## Bối cảnh công ty

### Cấu trúc team (3 lớp)

```
Team Demand    →   forecast finished goods (sản phẩm hoàn thiện)
      ↓
Team MPS       →   Master Production Schedule — lịch sản xuất chi tiết
      ↓
Team MC ⭐     →   Material Control — đặt nguyên vật liệu cho production
                  (đây là vai trò của bạn ở Milwaukee)
```

**Insight quan trọng:** Team MC nhận **demand cho nguyên vật liệu** từ Team MPS (đã exploded từ finished goods → materials), KHÔNG nhận trực tiếp từ Team Demand. Đây là chuẩn MRP/MRP-II.

### Workflow MC team

1. Nhận file demand từ MPS (per material × per week)
2. Đối chiếu với on-hand inventory + pending IQC
3. Tính gap weekly → identify thiếu hàng tuần nào
4. Đặt supply reply (PO) trước tuần thiếu, đủ để cover N tuần
5. Track shipment + receive + QC → vào stock
6. Cycle lại tuần sau

→ Đây là **rolling lot-for-lot replenishment**, không phải EOQ/Classical SS.

---

## Data model — MRP record format

### Multi-row per SKU (rất quan trọng, dễ nhầm)

Mỗi SKU có **N row** trong sheet planning, mỗi row 1 "line type":

| Line type | Ý nghĩa |
|---|---|
| `Forecast` | Demand dự báo từ MPS |
| `Firm` | Demand đã confirm bởi customer/MPS lock |
| `Plan Order` | PO ta dự định đặt nhưng chưa send |
| `Supply Reply` | PO đã send + vendor đã confirm |
| `Supply Need` | Lượng thiếu so với target (= -gap khi gap < 0) |
| `WOS` | Week Of Stock — tồn kho tính bằng tuần |
| `Gap` | Running balance, hiển thị nếu < 0 thì highlight đỏ |

### Cột = tuần

Trong header có **multiple date dimensions**:
- `Booking date` — ngày book vận chuyển
- `ex-factory CRD` — ngày rời nhà máy vendor (Customer Required Date)
- `ETD vessel/forward` — Estimated Time of Departure
- `ETA TT (factory)` — Estimated Time of Arrival tại nhà máy ta

→ 1 PO có **4 milestone date** track riêng. Insight: monitor cả 4 để dự báo slip sớm.

### Cell value coding

- Numeric → quantity tại tuần đó cho line type đó
- Empty → 0
- Color coding theo line type (Forecast cam, Firm xanh lá, Supply Reply xanh dương, Gap đỏ nếu âm...)

---

## Gap formula — CORE của MRP engine

### Running balance

```
gap[t] = gap[t-1] 
       + pending_arrival[t]   ← IQC inventory có ETA = tuần t
       + supply_reply[t]      ← PO đã confirm đến tuần t
       - firm[t]              ← demand đã chốt
       - forecast[t]          ← demand dự báo
```

**Initial condition:**
```
gap[0] = on_hand_stock + sum(pending_arrival[t] for t when ETA <= today)
```

### Time-phased availability (CRITICAL — phản biện chính bạn user nêu)

❌ **Sai cách:** `available_total = on_hand + total_pending_iqc` (gộp luôn)
- Vấn đề: pending có ETA 3 tuần nữa nhưng stockout tuần 1 → vẫn stockout!

✅ **Đúng cách:** `available[t] = on_hand + sum(pending where ETA <= t)`
- Pending arrive WEEK NÀO mới count cho week đó

→ Tool **PHẢI** track `pending.ETA` per shipment, không gộp.

---

## Coverage Policy — KHÔNG phải Classical Safety Stock

### Cách bạn ở Milwaukee dùng (Lot-for-lot with coverage)

Mỗi SKU có **target WOS** (Week Of Stock):
- Import từ TQ: target = **2 WOS** (transit 14 ngày + buffer 1 tuần)
- Domestic (Mỹ nội địa): target = **1 WOS** (transit 3-5 ngày + buffer)
- Low-value parts với MOV cao: target có thể lên **12 WOS** (forced by MOV constraint)

### Logic đặt hàng (rolling)

```
Tuần này (t=0): tồn kho hiện tại đủ cover N tuần?
  - Nếu < target_WOS → đặt supply reply (deliver vào tuần (t + LT))
  - Quantity = enough to bring back to target_WOS coverage forward
  - Round UP to MPQ, respect MOQ, check MOV
```

### Tại sao KHÔNG dùng Classical SS = Z × σ × √LT?

1. **Planner non-tech hiểu được "target 2 tuần"** dễ hơn "Z=1.65"
2. Demand không stationary → assumption Classical SS sai
3. Khi supplier slip → tăng target 2→3 → ai cũng hiểu. Tăng Z thì ai hiểu?
4. Industry tool (SAP, Oracle) **default output là coverage-based**, classical SS chỉ là optional advanced

### Multi-WOS overlap (insight tinh tế)

Friend nói:
> "Tuần này kéo cho 2 tuần tiếp, tuần sau kéo cho 2 tuần tiếp → có 1 tuần trùng → effectively SS = 1 week"

Diễn giải: rolling order với coverage N → effective safety stock = `(N-1) × avg_weekly_demand`, không phải `N × avg_weekly_demand`. Reason: overlap.

---

## Vendor Master — Multi-dimensional sourcing

### Vendor có thể có nhiều factory

```
Vendor A
├── Factory A1 (Shanghai)    → transit 14 days, buffer 3 days
├── Factory A2 (Vietnam)     → transit 5 days, buffer 1 day
└── Factory A3 (Mexico)      → transit 3 days, buffer 1 day
```

→ Khi đặt cần specify cả vendor + factory. Transit time, buffer, MOQ có thể khác nhau theo factory.

### Constraint hierarchy (apply theo thứ tự)

1. **MOQ** (Minimum Order Quantity) — số lượng min vendor accept
2. **MPQ** (Minimum Packing Quantity) — phải order theo bội số (vd 5000/bag)
3. **MOV** (Minimum Order Value) — order value tổng phải đạt min

**Thứ tự apply:**
```python
need = max(deficit, MOQ)
order_qty = ceil(need / MPQ) × MPQ
order_value = order_qty × unit_price
if order_value < MOV:
    # Options: bundle với SKU khác cùng vendor, hoặc tăng order_qty
    raise MOV_VIOLATION_WARNING
```

### MOV trap — "đặt 12 WOS"

Friend nói:
> "Có 1 lô hàng phải đặt 12 WOS, đi giải trình thôi"

Diễn giải: SKU low-value → demand × LT × price < MOV → bắt buộc over-order để meet MOV → carrying cost tăng nhưng không tránh được.

**Tool implication:** Khi MOV bị violate, gợi ý **bundling** với SKU khác cùng vendor (same shipment, same MOV pool).

---

## Inventory Categories

### Active inventory states

| State | Ý nghĩa | Tính vào "available"? |
|---|---|---|
| `On-hand stock` | Đã pass QC, sẵn sàng dùng cho production | Yes, immediate |
| `IQC pending` | Đang QC (vừa nhận từ vendor) | Yes, BUT only when ETA reached |
| `Reserved` | Đã commit cho production order specific | No, subtract |
| `In-transit` | Vendor đã ship, chưa đến nhà máy | Yes, when ETA reached |
| `Plan order` | Ta dự định đặt nhưng chưa send PO | No |
| `Supply Reply` | PO đã send + vendor confirm | Yes, when ETA reached |

→ **Time-phased availability** phải tính tất cả status có ETA, không chỉ on-hand.

### Aging classification

| Bucket | Định nghĩa |
|---|---|
| `In-line` | Có active demand, consumption rate normal |
| `Slow-moving` | Có demand nhưng rất chậm — phải >1 năm mới consume hết |
| `Excess` | Lượng dư so với forward demand 6 tháng |
| `Obsolete` | KHÔNG có demand (zero forecast forward) |

**KPI ageing:** % SKU each bucket. Healthy = >80% in-line, <5% obsolete.

### Excess/Obsolete handling strategy

1. **Substitute** trong model khác (cross-BOM fit)
2. **Destroy** (giảm phí lưu kho — đôi khi rẻ hơn giữ)
3. **Transfer** sang nhà máy khác (nếu group có multi-plant)

---

## Stop-Line Incident — Behavioral driver

### Incident thực tế

Friend từng stop line **3.5 giờ** vì thiếu 1 raw material → quy trình:
1. Giải trình up to manager + production team
2. Call vendor lên meeting
3. Cost: 3.5h × hourly_labor × workers_idle + lost throughput + customer slip

### Hệ quả: Risk aversion → Over-ordering

> Friend luôn đặt **5-6 WOS** thay vì target 2 WOS.

**Đây là behavioral, KHÔNG phải formula issue.**

Tool implication:
- Tool có thể **hiển thị data** chứng minh 3 WOS là đủ
- Nhưng quyết định cuối là planner — họ trust số liệu hay trust gut?
- → Cần track "actual_orders vs recommended_orders" để show pattern over time
- Process fix: cost of stockout vs cost of carrying calculation → tìm điểm cân bằng

---

## Building Stock Program (VMI/Consignment)

### Cơ chế

```
Top-demand SKU
    ↓
Buyer pre-pays vendor for production
    ↓
Vendor sản xuất nhưng GIỮ STOCK (không ship ngay)
    ↓
Khi buyer demand → vendor ship trong 7 ngày
```

### Trade-off

| | Pro | Con |
|---|---|---|
| Buyer | LT giảm từ 30d → 7d, supply reliability cao | Phải pay holding cost (carry) |
| Vendor | Production smooth, không phải predict demand | Tied capital nhưng giảm risk overproduction |

### Tool implication

Build sau (separate repo `vmi-roi-calculator`). Logic:
- Tính ROI của Building Stock vs Standard PO
- Input: holding_cost_rate, stockout_cost, current_LT, target_LT
- Output: top-N SKU candidates cho Building Stock

---

## Demand Source — Firm vs Forecast

### 2 nguồn demand

1. **Firm demand** — customer đã commit, không thể change
2. **Forecast demand** — dự báo từ Demand team, có thể adjust

→ MPS team có thể adjust forecast theo capacity, firm thì không.

### Tool implication

Gap calc phải subtract CẢ HAI:
```
gap[t] = ... - firm[t] - forecast[t]
```

Nhưng có thể có **toggle** trong UI: "what if we treat forecast as 70% confidence?" → multiply forecast by factor để stress test.

### Customer cancellation impact

Nếu customer cancel firm order → lượng đã đặt bị **excess**. Phải:
1. Notify MC team (track cancellation event)
2. Re-categorize stock as excess
3. Trigger ageing watch — nếu sau X tháng vẫn không consume → đề xuất action

---

## MRP Run Frequency

### Bạn của user nói: "MRP đặt cho cả năm"

Diễn giải:
- Forecast horizon: **52 tuần (1 năm)**
- PO đặt định kỳ (weekly cycle thường nhất)
- Khi excess từ đợt trước → đợt sau đặt ít lại (implicit feedback loop)

### Tool implication

- Default horizon: 26 tuần (6 tháng) — đủ cho M5 dataset
- Configurable
- Show 4 zones: Past Due / Firm Zone (4-8 tuần) / Forecast Zone (8-52 tuần) / Strategic Zone (>52 tuần)

---

## Reference: Friend's Excel screenshots

Tabs trong Excel của friend (visible từ screenshot):
- `Table of Contents` — index
- `Raws system` — raw material info
- `ISP_System` — In-System (Production Plan?) 
- `Material master` ⭐ — SKU master + MOQ/MPQ
- `supply` — Supply plan output
- `AutoEmail` ⭐ — Auto email vendor (giống Vendor Mail Tool ta đang build!)
- `Parameter` — Configuration
- `Supplier inventory` — Building Stock Program?

→ Đây là cấu trúc tool MRP production-grade. Có thể tham khảo organizational structure cho repo này.

---

## Design Decisions cho Phase 5 (impact của insights trên)

1. ✅ Default model = `lot_for_lot_coverage` (WOS-based), Classical SS là option
2. ✅ Multi-row time-phased grid (không phải 1 row = 1 SKU)
3. ✅ Time-phased availability với pending ETA
4. ✅ Vendor master với multi-factory support
5. ✅ MOQ/MPQ/MOV constraint chain
6. ✅ Bundle suggestion khi MOV violate
7. ⏳ Aging classification (defer to separate "phase 6" hoặc separate repo)
8. ⏳ Building Stock Program (separate repo `vmi-roi-calculator`)
9. ⏳ Stop-line tracking (separate repo `supplier-reliability-scoring`)
10. ⏳ Substitution engine (separate repo `excess-inventory-management`)

→ Core (1-6) trong repo này. Phần ⏳ split sang repo khác để tránh scope creep.

---

## Source acknowledgment

Insights này từ conversation 2026-05-28 giữa user (Bảo) và Claude, dựa trên thông tin từ bạn của Bảo làm Material Control tại 1 manufacturing plant ở Milwaukee, US. Tên công ty + chi tiết identifiable đã anonymize.

Đây là **field knowledge**, không phải textbook — quý hơn vì capture được behavioral aspects (stop-line PTSD, MOV trap, multi-factory complexity) mà sách MRP không có.
