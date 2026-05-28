Attribute VB_Name = "M3_MRPEngine"
Option Explicit

' ============================================================
' M3_MRPEngine - Time-phased MRP per SKU
' ============================================================
' Mirrors Python src/mrp_engine.py logic.
' Single-SKU at a time (loop in Dashboard for batch).
' Layout mimics Milwaukee Excel: rows = line types, columns = weeks.
' ============================================================

Public Sub RunMRPForAllSKUs()
    Dim wsSKU As Worksheet, wsDem As Worksheet, wsInv As Worksheet
    Dim wsVend As Worksheet, wsPol As Worksheet, wsPend As Worksheet, wsOut As Worksheet

    On Error Resume Next
    Set wsSKU = ThisWorkbook.Sheets(SHEET_SKU_MASTER)
    Set wsDem = ThisWorkbook.Sheets(SHEET_DEMAND)
    Set wsInv = ThisWorkbook.Sheets(SHEET_INVENTORY)
    Set wsVend = ThisWorkbook.Sheets(SHEET_VENDORS)
    Set wsPol = ThisWorkbook.Sheets(SHEET_POLICY)
    Set wsPend = ThisWorkbook.Sheets(SHEET_PENDING)
    On Error GoTo 0

    If wsSKU Is Nothing Or wsDem Is Nothing Or wsInv Is Nothing Then
        MsgBox "Thieu data sheet. Generate sample truoc.", vbExclamation
        Exit Sub
    End If

    ' Build lookup dictionaries
    Dim invMap As Object: Set invMap = BuildLookup(wsInv, 1, 2)
    Dim vendorLT As Object: Set vendorLT = BuildLookup(wsVend, 1, 2)
    Dim vendorSigmaLT As Object: Set vendorSigmaLT = BuildLookup(wsVend, 1, 3)
    Dim policyModel As Object: Set policyModel = BuildLookupStr(wsPol, 1, 2)
    Dim policyWOS As Object: Set policyWOS = BuildLookup(wsPol, 1, 3)
    Dim policyService As Object: Set policyService = BuildLookup(wsPol, 1, 4)

    Set wsOut = GetOrCreateSheet(SHEET_MRP_GRID)
    wsOut.Cells.Clear

    ' Header: sku_id, line_type, week 1..13
    Dim headers() As String
    ReDim headers(0 To HORIZON_WEEKS + 1)
    headers(0) = "sku_id"
    headers(1) = "line_type"
    Dim w As Long
    For w = 1 To HORIZON_WEEKS
        headers(w + 1) = "W" & Format(w, "00")
    Next w
    Dim headersV As Variant: headersV = headers
    WriteHeader wsOut, headersV

    ' Iterate SKUs
    Dim lastSkuR As Long: lastSkuR = LastRow(wsSKU, 1)
    Dim outRow As Long: outRow = 2

    Dim r As Long
    For r = 2 To lastSkuR
        Dim sku As String: sku = CStr(wsSKU.Cells(r, 1).Value)
        Dim avgDemand As Double: avgDemand = CDbl(wsSKU.Cells(r, 3).Value)
        Dim sigmaDemand As Double: sigmaDemand = CDbl(wsSKU.Cells(r, 4).Value)
        Dim unitPrice As Double: unitPrice = CDbl(wsSKU.Cells(r, 5).Value)
        Dim moq As Double: moq = CDbl(wsSKU.Cells(r, 6).Value)
        Dim mpq As Double: mpq = CDbl(wsSKU.Cells(r, 7).Value)
        Dim mov As Double: mov = CDbl(wsSKU.Cells(r, 8).Value)
        Dim vendorId As String: vendorId = CStr(wsSKU.Cells(r, 9).Value)

        ' Look up vendor LT
        Dim ltDays As Double: ltDays = 14
        Dim sigmaLTDays As Double: sigmaLTDays = 2
        If vendorLT.Exists(vendorId) Then ltDays = vendorLT(vendorId)
        If vendorSigmaLT.Exists(vendorId) Then sigmaLTDays = vendorSigmaLT(vendorId)
        Dim ltWeeks As Double: ltWeeks = ltDays / 7
        Dim sigmaLTWeeks As Double: sigmaLTWeeks = sigmaLTDays / 7
        Dim ltWeeksInt As Long: ltWeeksInt = Application.Max(1, Int(ltWeeks + 0.5))

        ' Policy
        Dim pmodel As String: pmodel = "lot_for_lot"
        If policyModel.Exists(sku) Then pmodel = policyModel(sku)
        Dim ptargetWOS As Double: ptargetWOS = 2
        If policyWOS.Exists(sku) Then ptargetWOS = policyWOS(sku)
        Dim pservice As Double: pservice = 0.95
        If policyService.Exists(sku) Then pservice = policyService(sku)

        ' Compute SS target
        Dim ss As Double
        ss = ComputeSafetyStock(pmodel, avgDemand, sigmaDemand, ltWeeks, sigmaLTWeeks, ptargetWOS, pservice)

        ' On hand
        Dim onHand As Double: onHand = 0
        If invMap.Exists(sku) Then onHand = invMap(sku)

        ' Demand vectors (forecast 60%, firm 40%)
        Dim demand(1 To HORIZON_WEEKS) As Double
        Dim firm(1 To HORIZON_WEEKS) As Double
        Dim forecast(1 To HORIZON_WEEKS) As Double
        Call ReadDemandForSKU(wsDem, sku, demand)
        For w = 1 To HORIZON_WEEKS
            firm(w) = demand(w) * 0.4
            forecast(w) = demand(w) * 0.6
        Next w

        ' Pending arrivals per week
        Dim pending(1 To HORIZON_WEEKS) As Double
        Call ReadPendingForSKU(wsPend, sku, pending)

        ' --- 2-pass MRP algorithm ---
        Dim supplyReply(1 To HORIZON_WEEKS) As Double
        Dim running As Double: running = onHand

        For w = 1 To HORIZON_WEEKS
            running = running + pending(w) - firm(w) - forecast(w) + supplyReply(w)
            If running < ss Then
                Dim deficit As Double: deficit = ss - running
                Dim qtyOrder As Double: qtyOrder = ApplyOrderConstraints(deficit, moq, mpq, mov, unitPrice)
                Dim arrivalIdx As Long: arrivalIdx = w
                Dim orderIdx As Long: orderIdx = arrivalIdx - ltWeeksInt
                If orderIdx < 1 Then
                    ' Expedite — earliest arrival is week ltWeeksInt
                    Dim expedite As Long: expedite = ltWeeksInt
                    If expedite > HORIZON_WEEKS Then expedite = HORIZON_WEEKS
                    supplyReply(expedite) = supplyReply(expedite) + qtyOrder
                    If expedite = w Then running = running + qtyOrder
                Else
                    supplyReply(arrivalIdx) = supplyReply(arrivalIdx) + qtyOrder
                    running = running + qtyOrder
                End If
            End If
        Next w

        ' --- Write 6 rows for this SKU ---
        Call WriteLineRow(wsOut, outRow, sku, "Forecast", forecast, "F")
        outRow = outRow + 1
        Call WriteLineRow(wsOut, outRow, sku, "Firm", firm, "F")
        outRow = outRow + 1
        Call WriteLineRow(wsOut, outRow, sku, "Pending", pending, "P")
        outRow = outRow + 1
        Call WriteLineRow(wsOut, outRow, sku, "Supply Reply", supplyReply, "S")
        outRow = outRow + 1

        ' Compute gap row from forecast + firm + pending + supply
        Dim gap(1 To HORIZON_WEEKS) As Double
        Dim wos(1 To HORIZON_WEEKS) As Double
        Dim running2 As Double: running2 = onHand
        For w = 1 To HORIZON_WEEKS
            running2 = running2 + pending(w) - firm(w) - forecast(w) + supplyReply(w)
            gap(w) = running2
            If avgDemand > 0 Then wos(w) = running2 / avgDemand Else wos(w) = 0
        Next w
        Call WriteLineRow(wsOut, outRow, sku, "Gap", gap, "G")
        outRow = outRow + 1
        Call WriteLineRow(wsOut, outRow, sku, "WOS", wos, "W")
        outRow = outRow + 1
    Next r

    AutoFitAllColumns wsOut
    LogInfo "INFO", "M3.RunMRPForAllSKUs", "MRP run complete"
    MsgBox "MRP grid built. Xem sheet '" & SHEET_MRP_GRID & "'.", vbInformation
End Sub

Private Function BuildLookup(ByVal ws As Worksheet, ByVal keyCol As Long, ByVal valCol As Long) As Object
    Dim d As Object: Set d = CreateObject("Scripting.Dictionary")
    If ws Is Nothing Then
        Set BuildLookup = d
        Exit Function
    End If
    Dim lastR As Long: lastR = LastRow(ws, 1)
    Dim r As Long
    For r = 2 To lastR
        Dim k As String: k = CStr(ws.Cells(r, keyCol).Value)
        If k <> "" And Not d.Exists(k) Then
            d.Add k, CDbl(ws.Cells(r, valCol).Value)
        End If
    Next r
    Set BuildLookup = d
End Function

Private Function BuildLookupStr(ByVal ws As Worksheet, ByVal keyCol As Long, ByVal valCol As Long) As Object
    Dim d As Object: Set d = CreateObject("Scripting.Dictionary")
    If ws Is Nothing Then
        Set BuildLookupStr = d
        Exit Function
    End If
    Dim lastR As Long: lastR = LastRow(ws, 1)
    Dim r As Long
    For r = 2 To lastR
        Dim k As String: k = CStr(ws.Cells(r, keyCol).Value)
        If k <> "" And Not d.Exists(k) Then
            d.Add k, CStr(ws.Cells(r, valCol).Value)
        End If
    Next r
    Set BuildLookupStr = d
End Function

Private Sub ReadDemandForSKU(ByVal ws As Worksheet, ByVal sku As String, ByRef arr() As Double)
    ' Demand sheet: row per SKU, columns 2..14 = W01..W13
    Dim lastR As Long: lastR = LastRow(ws, 1)
    Dim r As Long
    For r = 2 To lastR
        If CStr(ws.Cells(r, 1).Value) = sku Then
            Dim w As Long
            For w = 1 To HORIZON_WEEKS
                arr(w) = CDbl(ws.Cells(r, w + 1).Value)
            Next w
            Exit Sub
        End If
    Next r
End Sub

Private Sub ReadPendingForSKU(ByVal ws As Worksheet, ByVal sku As String, ByRef arr() As Double)
    If ws Is Nothing Then Exit Sub
    Dim lastR As Long: lastR = LastRow(ws, 1)
    Dim r As Long
    For r = 2 To lastR
        If CStr(ws.Cells(r, 1).Value) = sku Then
            Dim qty As Double: qty = CDbl(ws.Cells(r, 2).Value)
            Dim eta As Variant: eta = ws.Cells(r, 3).Value
            If IsNumeric(eta) And eta >= 1 And eta <= HORIZON_WEEKS Then
                arr(CLng(eta)) = arr(CLng(eta)) + qty
            Else
                ' No ETA -> fallback to week 1
                arr(1) = arr(1) + qty
            End If
        End If
    Next r
End Sub

Private Sub WriteLineRow(ByVal ws As Worksheet, ByVal row As Long, _
    ByVal sku As String, ByVal lineType As String, _
    ByRef arr() As Double, ByVal colorCode As String)
    ws.Cells(row, 1).Value = sku
    ws.Cells(row, 2).Value = lineType
    Dim w As Long
    For w = 1 To HORIZON_WEEKS
        ws.Cells(row, w + 2).Value = Round(arr(w), 1)
    Next w
    ' Color line type label
    Select Case colorCode
        Case "F"  ' Forecast - light blue
            ws.Cells(row, 2).Interior.Color = RGB(187, 222, 251)
        Case "P"  ' Pending - yellow
            ws.Cells(row, 2).Interior.Color = RGB(255, 245, 157)
        Case "S"  ' Supply Reply - green
            ws.Cells(row, 2).Interior.Color = RGB(165, 214, 167)
        Case "G"  ' Gap - red if negative, green if positive
            ws.Cells(row, 2).Interior.Color = RGB(255, 224, 178)
            Dim col As Long
            For col = 3 To HORIZON_WEEKS + 2
                If CDbl(ws.Cells(row, col).Value) < 0 Then
                    ws.Cells(row, col).Interior.Color = RGB(255, 205, 210)
                    ws.Cells(row, col).Font.Color = RGB(211, 47, 47)
                    ws.Cells(row, col).Font.Bold = True
                End If
            Next col
        Case "W"  ' WOS
            ws.Cells(row, 2).Interior.Color = RGB(225, 190, 231)
    End Select
End Sub
