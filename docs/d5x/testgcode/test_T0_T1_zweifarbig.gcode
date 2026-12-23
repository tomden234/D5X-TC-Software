; DTC (5X) Test-G-Code "test_T0_T1_zweifarbig" (make_testgcode.py, Profil D5X, Messprotokoll 15.12.2026)
; Duesen: T0 0.25, T1 0.50, T2 0.50, T3 0.50, T6 0.50, T7 0.50, T8 0.50, T9 1.00
T0 ; Orca waehlt den ersten Kopf vor dem Start-G-Code
; DTC (5X) print start (profile AP1). Homing, heating, bed mesh, tool pick-up and priming are done by
; the Klipper macro PRINT_START (AP9/AP2). This profile commands no moves and never tilts the bed.
; Docks (Tom 2026-12-15, final): T0 0.25, T1-T3 0.5, T4 empty, T5 pen, T6-T8 0.5, T9 1.0. Slicer extruder 1..8 = dock T0-T3, T6-T9. PRINT_START takes BED/CHAMBER/EXTRUDER/TOOL/TOOLS
; (names of the Klipper macro, messprotokoll 2026-12-15); a failed tool pick-up aborts the start (no feed).
SET_PRINT_STATS_INFO TOTAL_LAYER=3
PRINT_START BED=60 CHAMBER=0 CHAMBER_WAIT=0 BED_SOAK=0 EXTRUDER=215 TOOL=0 TOOLS=0,1 PRINT_MIN=-10,-10 PRINT_MAX=10,10 DATE=20261223
G90
M83
;LAYER_CHANGE
;Z:0.2
G1 Z0.2 F600
G1 X-10 Y-10 F6000
G1 X10 Y-10 E0.4677 F3000
G1 X10 Y10 E0.4677
;LAYER_CHANGE
;Z:0.4
; DTC (5X) tool change extruder 0 -> 1 (dock T4 empty, T5 pen are skipped), layer 1, Z 0.4
; Docking, pick-up, heating, are done by the macro T<n> (AP9), priming and wiping by
; D5X_PRIME_STATION (AP13). No prime tower by default (R1).
T1
D5X_PRIME_STATION TOOL=1 TEMP=215 MM3=15 TYPE=PLA
G1 Z0.4 F600
G1 X-10 Y-10 F6000
G1 X10 Y-10 E0.9354 F3000
G1 X10 Y10 E0.9354
;LAYER_CHANGE
;Z:0.6
; DTC (5X) tool change extruder 1 -> 0 (dock T4 empty, T5 pen are skipped), layer 2, Z 0.6
; Docking, pick-up, heating, are done by the macro T<n> (AP9), priming and wiping by
; D5X_PRIME_STATION (AP13). No prime tower by default (R1).
T0
D5X_PRIME_STATION TOOL=0 TEMP=215 MM3=15 TYPE=PLA
G1 Z0.6 F600
G1 X-10 Y-10 F6000
G1 X10 Y-10 E0.4677 F3000
G1 X10 Y10 E0.4677
; DTC (5X) print end (profile AP1). Docking the tool, parking, heaters off and cool-down are done by
; the Klipper macro PRINT_END (AP9/AP2).
PRINT_END
