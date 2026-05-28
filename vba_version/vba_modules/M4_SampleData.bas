Attribute VB_Name = "M4_SampleData"
Option Explicit

Public Sub GenerateAllSampleData()
    Call GenSKUMaster
    Call GenVendors
    Call GenDemand
    Call GenOnHand
    Call GenPending
    Call GenPolicy
    MsgBox "Generated 20 SKUs + 3 vendors + 13 weeks demand + pending + policy. Bay gio bam 'Run MRP'.", vbInformation
End Sub

Private Sub GenSKUMaster()
    Dim ws As Worksheet: Set ws = GetOrCreateSheet(SHEET_SKU_MASTER)
    ws.Cells.Clear
    WriteHeader ws, Array( _
        "sku_id", "sku_name", "avg_weekly_demand", "sigma_weekly_demand", _
        "unit_price", "moq", "mpq", "mov", "vendor_id", "planning_model" _
    )
    Randomize 42
    Dim vendors As Variant: vendors = Array("V001", "V002", "V003")
    Dim models As Variant: models = Array("lot_for_lot", "lot_for_lot", "lot_for_lot", _
        "classical_z_fixed_lt", "classical_z_full_var")
    Dim i As Long
    For i = 1 To 20
        Dim demand As Double: demand = 100 + Int(Rnd() * 400)
        Dim sigma As Double: sigma = demand * (0.1 + Rnd() * 0.3)
        Dim price As Double: price = 5 + Rnd() * 45
        Dim moq As Double: moq = Application.Choose(Int(Rnd() * 5) + 1, 500, 1000, 2000, 5000, 10000)
        Dim mpq As Double: mpq = moq * Application.Choose(Int(Rnd() * 3) + 1, 0.25, 0.5, 1)
        Dim mov As Double: mov = Application.Choose(Int(Rnd() * 4) + 1, 0, 500, 1000, 2000)
        ws.Cells(i + 1, 1).Value = "SKU" & Format(i, "0000")
        ws.Cells(i + 1, 2).Value = "Component " & i
        ws.Cells(i + 1, 3).Value = Round(demand, 1)
        ws.Cells(i + 1, 4).Value = Round(sigma, 1)
        ws.Cells(i + 1, 5).Value = Round(price, 2)
        ws.Cells(i + 1, 6).Value = moq
        ws.Cells(i + 1, 7).Value = mpq
        ws.Cells(i + 1, 8).Value = mov
        ws.Cells(i + 1, 9).Value = vendors(Int(Rnd() * 3))
        ws.Cells(i + 1, 10).Value = models(Int(Rnd() * 5))
    Next i
    AutoFitAllColumns ws
End Sub

Private Sub GenVendors()
    Dim ws As Worksheet: Set ws = GetOrCreateSheet(SHEET_VENDORS)
    ws.Cells.Clear
    WriteHeader ws, Array("vendor_id", "transit_days", "sigma_transit_days", "factory_location")
    Dim data As Variant
    data = Array( _
        Array("V001", 14, 2, "China_Shanghai"), _
        Array("V002", 7, 1, "USA_Texas"), _
        Array("V003", 18, 3, "Vietnam_Hanoi") _
    )
    Dim i As Long
    For i = 0 To 2
        ws.Cells(i + 2, 1).Value = data(i)(0)
        ws.Cells(i + 2, 2).Value = data(i)(1)
        ws.Cells(i + 2, 3).Value = data(i)(2)
        ws.Cells(i + 2, 4).Value = data(i)(3)
    Next i
    AutoFitAllColumns ws
End Sub

Private Sub GenDemand()
    Dim wsSKU As Worksheet: Set wsSKU = ThisWorkbook.Sheets(SHEET_SKU_MASTER)
    Dim ws As Worksheet: Set ws = GetOrCreateSheet(SHEET_DEMAND)
    ws.Cells.Clear
    Dim headers() As String
    ReDim headers(0 To HORIZON_WEEKS)
    headers(0) = "sku_id"
    Dim w As Long
    For w = 1 To HORIZON_WEEKS
        headers(w) = "W" & Format(w, "00")
    Next w
    WriteHeader ws, headers
    Randomize 43
    Dim lastR As Long: lastR = LastRow(wsSKU, 1)
    Dim r As Long
    For r = 2 To lastR
        ws.Cells(r, 1).Value = wsSKU.Cells(r, 1).Value
        Dim avg As Double: avg = CDbl(wsSKU.Cells(r, 3).Value)
        For w = 1 To HORIZON_WEEKS
            Dim noise As Double: noise = 1 + (Rnd() - 0.5) * 0.4
            ws.Cells(r, w + 1).Value = Round(avg * noise, 1)
        Next w
    Next r
    AutoFitAllColumns ws
End Sub

Private Sub GenOnHand()
    Dim wsSKU As Worksheet: Set wsSKU = ThisWorkbook.Sheets(SHEET_SKU_MASTER)
    Dim ws As Worksheet: Set ws = GetOrCreateSheet(SHEET_INVENTORY)
    ws.Cells.Clear
    WriteHeader ws, Array("sku_id", "on_hand_qty")
    Randomize 44
    Dim lastR As Long: lastR = LastRow(wsSKU, 1)
    Dim r As Long
    For r = 2 To lastR
        ws.Cells(r, 1).Value = wsSKU.Cells(r, 1).Value
        Dim avg As Double: avg = CDbl(wsSKU.Cells(r, 3).Value)
        ' Start with 1-4 weeks of stock (mix of healthy + sparse)
        Dim weeksCover As Double: weeksCover = 0.5 + Rnd() * 3.5
        ws.Cells(r, 2).Value = Round(avg * weeksCover, 0)
    Next r
    AutoFitAllColumns ws
End Sub

Private Sub GenPending()
    Dim wsSKU As Worksheet: Set wsSKU = ThisWorkbook.Sheets(SHEET_SKU_MASTER)
    Dim ws As Worksheet: Set ws = GetOrCreateSheet(SHEET_PENDING)
    ws.Cells.Clear
    WriteHeader ws, Array("sku_id", "qty", "eta_week_index")
    Randomize 45
    Dim lastR As Long: lastR = LastRow(wsSKU, 1)
    Dim r As Long, outRow As Long: outRow = 2
    For r = 2 To lastR
        ' 30% chance of pending PO
        If Rnd() < 0.3 Then
            Dim avg As Double: avg = CDbl(wsSKU.Cells(r, 3).Value)
            ws.Cells(outRow, 1).Value = wsSKU.Cells(r, 1).Value
            ws.Cells(outRow, 2).Value = Round(avg * (1 + Rnd() * 3), 0)
            ws.Cells(outRow, 3).Value = 1 + Int(Rnd() * 4)  ' arrives W1-W4
            outRow = outRow + 1
        End If
    Next r
    AutoFitAllColumns ws
End Sub

Private Sub GenPolicy()
    Dim wsSKU As Worksheet: Set wsSKU = ThisWorkbook.Sheets(SHEET_SKU_MASTER)
    Dim ws As Worksheet: Set ws = GetOrCreateSheet(SHEET_POLICY)
    ws.Cells.Clear
    WriteHeader ws, Array("sku_id", "planning_model", "target_wos", "service_level")
    Randomize 46
    Dim lastR As Long: lastR = LastRow(wsSKU, 1)
    Dim r As Long
    For r = 2 To lastR
        ws.Cells(r, 1).Value = wsSKU.Cells(r, 1).Value
        Dim model As String: model = CStr(wsSKU.Cells(r, 10).Value)
        ws.Cells(r, 2).Value = model
        If model = "lot_for_lot" Then
            ws.Cells(r, 3).Value = 2  ' WOS target
            ws.Cells(r, 4).Value = ""
        Else
            ws.Cells(r, 3).Value = ""
            ws.Cells(r, 4).Value = 0.95  ' service level
        End If
    Next r
    AutoFitAllColumns ws
End Sub
