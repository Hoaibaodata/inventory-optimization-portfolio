Attribute VB_Name = "M5_Dashboard"
Option Explicit

Public Sub Action_RunFullMRP()
    Dim wsSKU As Worksheet
    On Error Resume Next
    Set wsSKU = ThisWorkbook.Sheets(SHEET_SKU_MASTER)
    On Error GoTo 0
    If wsSKU Is Nothing Or LastRow(wsSKU, 1) < 2 Then
        Dim ans As VbMsgBoxResult
        ans = MsgBox("Chua co data. Generate sample 20 SKU + vendors + demand?", vbYesNo + vbQuestion, "Setup")
        If ans = vbYes Then
            Call GenerateAllSampleData
        Else
            Exit Sub
        End If
    End If

    Application.ScreenUpdating = False
    Call RunMRPForAllSKUs
    Application.ScreenUpdating = True
End Sub

Public Sub Action_GenerateSample()
    Call GenerateAllSampleData
End Sub

Public Sub Action_RunMRP()
    Call RunMRPForAllSKUs
End Sub

Public Sub Action_ResetMRPGrid()
    Dim ans As VbMsgBoxResult
    ans = MsgBox("Xoa MRP_Grid output?", vbYesNo + vbQuestion, "Reset")
    If ans <> vbYes Then Exit Sub
    On Error Resume Next
    Application.DisplayAlerts = False
    ThisWorkbook.Sheets(SHEET_MRP_GRID).Cells.Clear
    Application.DisplayAlerts = True
    On Error GoTo 0
    MsgBox "Reset xong.", vbInformation
End Sub
