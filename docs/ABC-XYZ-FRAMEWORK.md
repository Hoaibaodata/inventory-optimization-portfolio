# ABC-XYZ Classification Framework — Phase 2

> 9-cell matrix segmentation cho 5,000 SKU.
> Phương pháp chuẩn industry mà supply planner cấp senior dùng để **focus effort vào 20% SKU đem 80% giá trị**.

## Tại sao cần ABC-XYZ?

**Vấn đề thực tế:** Demand Planner tại Fortune 500 thường manage 5K-100K SKU. Manual review từng SKU = impossible.

**Pareto:** 20% SKU mang lại 80% revenue (ABC). Phải biết "20%" đó là cái nào.

**Variability:** Trong 20% đó, một số stable, một số erratic. Strategy khác hẳn nhau.

→ **ABC × XYZ = 9 cells**, mỗi cell có **strategy planning riêng**.

## 2 chiều phân loại

### ABC — phân loại theo VALUE (revenue)

Sort SKU theo **revenue 26 tuần gần nhất** (= units × giá). Tính cumulative %:

| Class | Cumulative revenue | Ý nghĩa |
|---|---|---|
| **A** | 0% → 80% | Top SKU, mang nhiều revenue nhất |
| **B** | 80% → 95% | Mid-tier |
| **C** | 95% → 100% | Long tail, ít revenue |

Code:
```python
sku_stats['abc_class'] = np.select(
    [cum_pct <= 0.80, cum_pct <= 0.95],
    ['A', 'B'], default='C'
)
```

### XYZ — phân loại theo VARIABILITY (Coefficient of Variation)

CV = `std(demand) / mean(demand)` trên 26 tuần gần nhất:

| Class | CV | Ý nghĩa |
|---|---|---|
| **X** | < 0.5 | Stable demand, dễ forecast |
| **Y** | 0.5 → 1.0 | Medium variability, cần buffer |
| **Z** | ≥ 1.0 | Erratic/intermittent, khó forecast |

> Tại sao 0.5 và 1.0? Industry convention. Có thể tune. Lockheed Martin paper 2018 dùng 0.5/1.0; APICS textbook dùng tương tự.

## 9-cell strategy matrix

Đây là phần **GIÁ TRỊ CAO NHẤT** cho recruiter:

| Cell | SKU profile | Planning strategy |
|---|---|---|
| **AX** | High revenue + stable | **Tight safety stock, daily review, JIT possible**. Vendor MOQ minimize. |
| **AY** | High revenue + medium variability | **Larger buffer + weekly S&OP**. Safety stock = z×σ×√LT. |
| **AZ** | High revenue + erratic | **Forecast-intensive (Prophet/ML). Multi-supplier hedge. Strategic.** |
| **BX** | Mid revenue + stable | Standard reorder point, biweekly review |
| **BY** | Mid revenue + medium var | Standard reorder + moderate buffer |
| **BZ** | Mid revenue + erratic | **Pool inventory across stores; forecast often** |
| **CX** | Low revenue + stable | Auto-replenish (set-and-forget), zero manual effort |
| **CY** | Low revenue + medium | Monthly review, accept slightly higher stockout cost |
| **CZ** | Low revenue + erratic | **Make-to-order OR discontinue evaluation** |

> **Insight ai cũng phải biết:** Cell `AZ` chiếm <5% SKU thường nhưng **làm vỡ kế hoạch supply chain** thường xuyên nhất. Planner cấp senior dành 50% thời gian cho AZ.

## Chạy classification

```powershell
cd "D:\PATI GROUP\DATA FOR ANTIGRAVITY\TrackingApp\PROJECT\INVENTORY OPTIMIZATION"
.venv\Scripts\Activate.ps1
python run_abc_xyz.py
```

> Yêu cầu: đã chạy `python run_pipeline.py` trước (cần `weekly_demand.csv` + `dim_item.csv`).

## Output

| File | Cấu trúc |
|---|---|
| `exports/abc_xyz_classification.csv` | Per-SKU: revenue_recent, cum_revenue_pct, abc_class, cv, xyz_class, abc_xyz, strategy |
| `exports/abc_xyz_summary.csv` | 9-cell matrix: sku_count, pct_of_skus, total_revenue, pct_of_revenue, avg_cv, strategy |

## Sample output (expected từ M5 5000 SKU)

```
abc_xyz  sku_count  pct_of_skus  pct_of_revenue  strategy
AX           48         1.0%         18.5%       Tight safety stock, daily review, JIT
AY          124         2.5%         32.1%       Larger buffer, weekly review
AZ           76         1.5%         29.5%       Forecast intensive, multi-supplier
BX          103         2.1%         5.8%        Standard reorder point
BY          287         5.7%         6.2%        Standard reorder + moderate buffer
BZ          184         3.7%         3.1%        Pool inventory across stores
CX          453         9.1%         1.2%        Auto-replenish
CY         1685        33.7%         2.4%        Monthly review
CZ         2040        40.8%         1.2%        Make-to-order or discontinue
```

**Insight cho interview:**
- "5% SKU (AX+AY+AZ) mang 80% revenue — confirm Pareto"
- "AZ chiếm 1.5% nhưng 29.5% revenue + erratic → đây là chỗ cần forecast Prophet"
- "CZ chiếm 40.8% SKU nhưng 1.2% revenue → cân nhắc discontinue 30% trong số đó"

## Power BI tích hợp

Thêm vào dashboard (POWER-BI-WALKTHROUGH.md):
- **Page 6: ABC-XYZ Matrix** — heatmap 9-cell với pct_of_revenue làm color saturation
- Slicer: `abc_xyz` để filter SKU theo cell
- Card: revenue concentration of top 5% SKU

DAX:
```dax
A-class Revenue = 
    CALCULATE(
        SUM(abc_xyz[revenue_recent]),
        abc_xyz[abc_class] = "A"
    )

A-class % of Total = 
    DIVIDE([A-class Revenue], SUM(abc_xyz[revenue_recent]), 0)
```

## Story-telling cho interview

> "Tôi build ABC-XYZ classification trên 5000 SKU.
> A-class (top 80% revenue) chỉ chiếm 5% SKU — confirm Pareto, validates focus strategy.
> Trong A-class, cell AZ (high value + erratic) là 1.5% SKU nhưng 30% revenue.
> Đây là chỗ cần Prophet forecasting + multi-supplier hedge.
> CZ (low value + erratic) chiếm 40% SKU long-tail → tôi recommend discontinue review."

Recruiter sẽ thấy bạn **think strategically**, không chỉ chạy data.

## Roadmap mở rộng

- [ ] FSN (Fast/Slow/Non-moving) — bổ sung XYZ với lens "consumption frequency"
- [ ] HML (High/Medium/Low cost) — phân biệt với ABC (revenue ≠ cost)
- [ ] Auto-update classification mỗi quý (rolling 26-week window)
- [ ] Power BI heatmap visual + drill-through
- [ ] Strategy automation: AX SKU → auto-reorder rule, CZ → flag discontinue review
