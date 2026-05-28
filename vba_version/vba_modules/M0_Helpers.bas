Attribute VB_Name = "M0_Helpers"
Option Explicit

Public Const SHEET_SKU_MASTER As String = "SKU_Master"
Public Const SHEET_VENDORS As String = "Vendors"
Public Const SHEET_DEMAND As String = "Demand_Forecast"
Public Const SHEET_INVENTORY As String = "On_Hand"
Public Const SHEET_PENDING As String = "Pending_PO"
Public Const SHEET_POLICY As String = "Policy"
Public Const SHEET_PARAMETERS As String = "Parameters"
Public Const SHEET_MRP_GRID As String = "MRP_Grid"
Public Const SHEET_DASHBOARD As String = "Dashboard"
Public Const SHEET_LOG As String = "Log"

Public Const HORIZON_WEEKS As Long = 13  ' Smaller than Python 26 for VBA performance

Public Function GetOrCreateSheet(ByVal sheetName As String) As Worksheet
    Dim ws As Worksheet
    On Error Resume Next
    Set ws = ThisWorkbook.Sheets(sheetName)
    On Error GoTo 0
    If ws Is Nothing Then
        Set ws = ThisWorkbook.Sheets.Add(After:=ThisWorkbook.Sheets(ThisWorkbook.Sheets.Count))
        ws.Name = sheetName
    End If
    Set GetOrCreateSheet = ws
End Function

Public Function LastRow(ByVal ws As Worksheet, Optional ByVal col As Long = 1) As Long
    LastRow = ws.Cells(ws.Rows.Count, col).End(xlUp).Row
End Function

Public Sub WriteHeader(ByVal ws As Worksheet, ByVal headers As Variant)
    Dim i As Long
    For i = LBound(headers) To UBound(headers)
        With ws.Cells(1, i + 1)
            .Value = headers(i)
            .Font.Bold = True
            .Font.Color = RGB(255, 255, 255)
            .Interior.Color = RGB(31, 78, 121)
        End With
    Next i
    ws.Rows(1).RowHeight = 22
End Sub

Public Sub LogInfo(ByVal level As String, ByVal source As String, ByVal msg As String)
    Dim ws As Worksheet
    Set ws = GetOrCreateSheet(SHEET_LOG)
    Dim nextRow As Long
    nextRow = LastRow(ws, 1) + 1
    If nextRow = 2 And ws.Cells(1, 1).Value = "" Then
        WriteHeader ws, Array("Timestamp", "Level", "Source", "Message")
        nextRow = 2
    End If
    ws.Cells(nextRow, 1).Value = Format(Now, "yyyy-mm-dd hh:nn:ss")
    ws.Cells(nextRow, 2).Value = level
    ws.Cells(nextRow, 3).Value = source
    ws.Cells(nextRow, 4).Value = msg
End Sub

Public Sub AutoFitAllColumns(ByVal ws As Worksheet)
    ws.Cells.EntireColumn.AutoFit
End Sub

Public Function GetParameter(ByVal key As String, ByVal defaultVal As Double) As Double
    Dim ws As Worksheet
    On Error Resume Next
    Set ws = ThisWorkbook.Sheets(SHEET_PARAMETERS)
    On Error GoTo 0
    If ws Is Nothing Then
        GetParameter = defaultVal
        Exit Function
    End If
    Dim lastR As Long: lastR = LastRow(ws, 1)
    Dim r As Long
    For r = 2 To lastR
        If CStr(ws.Cells(r, 1).Value) = key Then
            GetParameter = CDbl(ws.Cells(r, 2).Value)
            Exit Function
        End If
    Next r
    GetParameter = defaultVal
End Function
