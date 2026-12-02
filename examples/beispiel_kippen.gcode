; D5X-TC digital twin - example: square on the flat bed, then the same square with the bed tilted.
; A / B = bed angles in deg (PROVISIONAL dialect until I3 is fixed), coordinates in bed frame.
G90
G0 X-60 Y-60 Z5
G1 Z0.3 F1200
G1 X60 Y-60 F3000
G1 X60 Y60
G1 X-60 Y60
G1 X-60 Y-60
G0 Z20
; tilt the bed 20 deg about X (normal leans to -y / door) and print the square again on a 40 mm high part
G1 A20 B0 F600
G1 X-60 Y-60 Z40 F3000
G1 X60 Y-60
G1 X60 Y60
G1 X-60 Y60
G1 X-60 Y-60
; tilt about both axes, edge of the bed, high - INTENTIONALLY partly unreachable (BETT_30GRAD: at 25 deg and
; 200 mm height only D 280 is usable): the twin must report arm angle / joint limits / collisions here
G1 A-15 B20 Z200
G1 X150 Y0 Z200
G1 X0 Y150 Z300
G0 A0 B0 Z350
