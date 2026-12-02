; D5X-TC I3 v0.1 test: valid start, then poses the firmware must reject (no partial motion)
G28
G90
D5X_TILT ON
G1 X0.0000 Y0.0000 Z50.0000 A0.0000 B0.0000 P0.0000 Q0.0000 F6000 ; valid
G1 X20.0000 Y-14.2063 Z49.2404 A10.0000 B0.0000 P10.0000 Q270.0000 F3000 ; valid
M400
GET_POSITION
G1 X20 Y0 Z50 A35 B0 F3000 ; bed tilt 35 deg > 30: bed_tilt
G1 X20 Y0 Z50 A0 B0 P50 Q0 ; head tilt 50 deg: joint cones
G1 X300 Y0 Z50 A0 B0 P0 Q0 ; outside the arm reach
G1 X0 Y0 Z-5 A0 B0 P0 Q0 E1 ; nozzle below the bed surface
G1 X0 Y0 Z0.3 A0 B0 P25 Q0 ; INDX body hits the plate (hull)
D5X_POSE_CHECK X20 Y0 Z50 A35 B0 P0 Q0
M400
GET_POSITION
