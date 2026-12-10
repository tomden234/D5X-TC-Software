; DTC (5X) Beispiel fuer d5x_tool_events (von Hand, Aufgabe 4 JETZT2): 2 Farben, Support + Interface, Pause, M600, T8/T9
; estimated printing time (normal mode) = 1h 0m 0s
T1 ; Orca waehlt den ersten Kopf vor dem Start-G-Code
PRINT_START TOOL=1 TOOLS=1,2,8 BED=60 CHAMBER=0
G90
M73 P0 R60
;LAYER_CHANGE
;Z:0.2
G1 Z0.2 F600
G1 X10 Y10 E1 F3000
;TYPE:Support
G1 X20 Y10 E1
T2
;TYPE:Prime tower
D5X_PRIME_STATION TOOL=2
;TYPE:Support interface
G1 X20 Y20 E1
M73 P10 R54
;LAYER_CHANGE
;Z:0.4
G1 Z0.4
;TYPE:Prime tower
G1 X30 Y30 E1
T1
;TYPE:Prime tower
D5X_PRIME_STATION TOOL=1
G1 X40 Y40 E1
M73 P25 R45
;LAYER_CHANGE
;Z:0.6
G1 Z0.6
M600 ; Farbwechsel von Hand
G91
G1 Z1
G90
;LAYER_CHANGE
;Z:0.8
G1 Z0.8
T8
NOZZLE_XY_CHECK
M73 P50 R30
PAUSE
T9 ; Reserve
D5X_TOOL HEAT=1 T=3
M73 P90 R6
;LAYER_CHANGE
;Z:1.0
G1 Z1.0
T3
PRINT_END
M73 P100 R0
