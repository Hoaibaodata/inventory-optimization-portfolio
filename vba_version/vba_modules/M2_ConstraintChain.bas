Attribute VB_Name = "M2_ConstraintChain"
Option Explicit

' ============================================================
' M2_ConstraintChain - MOQ -> MPQ -> MOV check
' ============================================================

' Apply MOQ + MPQ rounding + MOV check. Returns final quantity.
Public Function ApplyOrderConstraints( _
    ByVal qtyNeeded As Double, _
    ByVal moq As Double, _
    ByVal mpq As Double, _
    Optional ByVal mov As Double = 0, _
    Optional ByVal unitPrice As Double = 0) As Double
    If qtyNeeded <= 0 Then
        ApplyOrderConstraints = 0
        Exit Function
    End If
    Dim qty As Double: qty = qtyNeeded
    If moq > 0 And qty < moq Then qty = moq
    If mpq > 0 Then
        qty = Application.Ceiling(qty, mpq)
    End If
    ApplyOrderConstraints = qty
End Function

' Check if MOV violated
Public Function CheckMOVViolation( _
    ByVal qty As Double, _
    ByVal unitPrice As Double, _
    ByVal mov As Double) As Boolean
    If mov <= 0 Then
        CheckMOVViolation = False
        Exit Function
    End If
    Dim orderValue As Double: orderValue = qty * unitPrice
    CheckMOVViolation = (orderValue < mov)
End Function
