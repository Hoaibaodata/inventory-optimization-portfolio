Attribute VB_Name = "M1_SafetyStockFormulas"
Option Explicit

' ============================================================
' M1_SafetyStockFormulas - 4 SS models as UDFs
' ============================================================

' Model 1: Lot-for-lot coverage (Milwaukee Excel default)
Public Function SS_LotForLot( _
    ByVal targetWOS As Double, _
    ByVal avgWeeklyDemand As Double) As Double
    SS_LotForLot = targetWOS * avgWeeklyDemand
End Function

' Model 2: Classical Z with fixed LT
Public Function SS_ClassicalZFixedLT( _
    ByVal serviceLevel As Double, _
    ByVal sigmaDemandWeekly As Double, _
    ByVal ltWeeks As Double) As Double
    Dim z As Double
    z = Application.WorksheetFunction.NormSInv(serviceLevel)
    SS_ClassicalZFixedLT = z * sigmaDemandWeekly * Sqr(Application.Max(ltWeeks, 0))
End Function

' Model 3: Classical Z with full variability (LT also fluctuates) — MNC tier-1 standard
Public Function SS_ClassicalZFullVar( _
    ByVal serviceLevel As Double, _
    ByVal sigmaDemandWeekly As Double, _
    ByVal ltWeeks As Double, _
    ByVal avgDemandWeekly As Double, _
    ByVal sigmaLTWeeks As Double) As Double
    Dim z As Double
    z = Application.WorksheetFunction.NormSInv(serviceLevel)
    Dim variance As Double
    variance = ltWeeks * (sigmaDemandWeekly ^ 2) + (avgDemandWeekly ^ 2) * (sigmaLTWeeks ^ 2)
    If variance < 0 Then variance = 0
    SS_ClassicalZFullVar = z * Sqr(variance)
End Function

' Dispatcher — chon model theo policy
Public Function ComputeSafetyStock( _
    ByVal planningModel As String, _
    ByVal avgWeeklyDemand As Double, _
    ByVal sigmaDemandWeekly As Double, _
    ByVal ltWeeks As Double, _
    ByVal sigmaLTWeeks As Double, _
    Optional ByVal targetWOS As Double = 2, _
    Optional ByVal serviceLevel As Double = 0.95) As Double
    Select Case planningModel
        Case "lot_for_lot"
            ComputeSafetyStock = SS_LotForLot(targetWOS, avgWeeklyDemand)
        Case "classical_z_fixed_lt"
            ComputeSafetyStock = SS_ClassicalZFixedLT(serviceLevel, sigmaDemandWeekly, ltWeeks)
        Case "classical_z_demand_var"
            ComputeSafetyStock = SS_ClassicalZFixedLT(serviceLevel, sigmaDemandWeekly, ltWeeks)
        Case "classical_z_full_var"
            ComputeSafetyStock = SS_ClassicalZFullVar(serviceLevel, sigmaDemandWeekly, ltWeeks, avgWeeklyDemand, sigmaLTWeeks)
        Case Else
            ComputeSafetyStock = SS_LotForLot(2, avgWeeklyDemand)
    End Select
End Function
