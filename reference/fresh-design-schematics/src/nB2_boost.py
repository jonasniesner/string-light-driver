import sys
import schemdraw.elements as elm
from lib import Sheet, box
s = Sheet('B2 · Buck-boost TPS63070 → VM 2.8–3.53 V (VSEL low) / 2.8–6.94 V (VSEL high), firmware trim, VM sense')
s.title_at = (-6, 5.2)
P = box(s, 6, 0, 7, 7, 'U1\nTPS63070RNMR\n(adjustable)', {
    'VIN': ('left', 1, '12, 13'), 'EN': ('left', 2.6, 14), 'VSEL': ('left', 4.6, 15),
    'L1': ('top', 1.5, 11), 'L2': ('top', 5.5, 9),
    'VOUT': ('right', 1, '7, 8'), 'FB': ('right', 3, 5), 'FB2': ('right', 4.2, 6), 'PG': ('right', 5.2, 2), 'PS/SYNC': ('right', 6.2, 1),
    'VAUX': ('bottom', 1.5, 3), 'GND': ('bottom', 4.0, 4), 'PGND': ('bottom', 5.5, 10)})
T = 3.2
# inductor
s.wire(P['L1'], (P['L1'][0], T)); s.wire(P['L2'], (P['L2'][0], T))
s.L((P['L1'][0], T), (P['L2'][0], T), 'L1 1.5 µH Coilcraft XFL4020-152MEB', loc='top')
# input + EN
y = P['VIN'][1]
s.port((-5.6, y), 'VIN_BB\n(sheet B1)', side='left'); s.wire((-5.6, y), P['VIN'])
s.dot((-3.8, y)); s.C((-3.8, y), (-3.8, y - 2.2), 'C4b\n10µ', loc='bottom'); s.gnd((-3.8, y - 2.2))
s.dot((-1.4, y)); s.C((-1.4, y), (-1.4, y - 2.2), 'C4a\n10µ', loc='bottom'); s.gnd((-1.4, y - 2.2))
s.dot((1.0, y)); ye = P['EN'][1]
s.R((1.0, y), (1.0, ye), '', loc='bottom'); s.text((1.9, (y + ye) / 2 - 0.2), 'R5\n110k', size=9.5)
s.wire((1.0, ye), P['EN']); s.dot((2.6, ye))
s.R((2.6, ye), (2.6, ye - 2.4), 'R6\n39k', loc='bottom'); s.gnd((2.6, ye - 2.4))
yp = P['PS/SYNC'][1]; s.R(P['PS/SYNC'], (16.4, yp), 'R15 10k', loc='top'); s.port((16.4, yp), 'VIN_BB (power save)')
yv = P['VSEL'][1]; s.wire(P['VSEL'], (4.4, yv), (4.4, yv - 4.0)); s.dot((4.4, yv - 2.6))
s.R((4.4, yv - 2.6), (1.8, yv - 2.6), 'R18 100k', loc='bottom'); s.gnd((1.8, yv - 2.6))
s.port((4.4, yv - 4.0), 'VSEL ← D1\n(low = 3.5 V range)', side='bottom')
s.C(P['VAUX'], (P['VAUX'][0], P['VAUX'][1] - 2.2), 'C5\n100n', loc='bottom'); s.gnd((P['VAUX'][0], P['VAUX'][1] - 2.2))
gy = P['GND'][1] - 1.2
s.wire(P['GND'], (P['GND'][0], gy), (P['PGND'][0], gy)); s.wire(P['PGND'], (P['PGND'][0], gy)); s.dot((P['PGND'][0], gy))
s.gnd((P['PGND'][0], gy)); s.text((P['GND'][0] + 0.8, gy - 0.9), 'GND + PGND joined at the IC', size=8.5)
s.text((P['PG'][0] + 1.2, P['PG'][1] + 0.3), 'nc', size=9)
# VOUT / VM rail
s.wire(P['VOUT'], (15, P['VOUT'][1]), (15, T), (41, T)); s.net((15.4, T + 0.1), 'VM')
for x, lab in [(16.0, 'C18 10µ\nat pins\n7/8'), (18.0, 'C6\n47µ'), (19.6, 'C7\n47µ'), (21.2, 'C8\n47µ')]:
    s.dot((x, T)); s.C((x, T), (x, T - 2.4), lab, loc='bottom'); s.gnd((x, T - 2.4))
s.dot((23.0, T)); s.Z((23.0, T - 2.4), (23.0, T), 'TVS1\nSMF7.5A', loc='bottom'); s.gnd((23.0, T - 2.4))
s.port((41, T), 'VM → DRV8833 (sheet C)\n+ TP7')
# FB divider + trim
s.dot((25.5, T)); s.R((25.5, T), (25.5, -3), 'R7\n470k', loc='bottom')
s.wire(P['FB'], (27.6, -3)); s.dot((25.5, -3)); s.net((19.5, -3), 'FB')
yf = P['FB2'][1]; s.R(P['FB2'], (16.4, yf), 'R11 110k', loc='top'); s.wire((16.4, yf), (16.4, -3)); s.dot((16.4, -3))
s.R((25.5, -3), (25.5, -5.6), 'R8\n220k', loc='bottom'); s.gnd((25.5, -5.6))
s.R((27.6, -3), (30.4, -3), 'R9 270k', loc='top'); s.dot((30.4, -3))
s.C((30.4, -3), (30.4, -5.4), 'C10\n100n', loc='bottom'); s.gnd((30.4, -5.4))
s.R((30.4, -3), (33.0, -3), 'R10 100k', loc='top'); s.wire((33.0, -3), (33.0, -6.6))
s.port((33.0, -6.6), 'TRIM ← D7\n(PWM ≥ 16 kHz)', side='bottom')
# VM sense (also the VM bleed)
s.dot((36.5, T)); s.R((36.5, T), (36.5, -1.4), 'R12\n22k', loc='bottom')
s.dot((36.5, -1.4)); s.R((36.5, -1.4), (36.5, -4.2), 'R13\n5.6k', loc='bottom'); s.gnd((36.5, -4.2))
s.wire((36.5, -1.4), (41, -1.4)); s.dot((38.4, -1.4))
s.C((38.4, -1.4), (38.4, -3.6), '', loc='bottom'); s.gnd((38.4, -3.6)); s.text((39.3, -3.0), 'C11\n100n', size=9.5)
s.port((41, -1.4), 'VM_SENSE → D0 / A0\n(VM × 0.203)')
s.note((-6, -12.0),
       'Intent:\n'
       '• TPS63070RNMR (Seeed ShenZhen OPL; fallback TPS552882, needs VIN ≥ 3.0 V to start). VM regulated above AND below VIN_BB; unpowered while the mux is off.\n'
       '• PS/SYNC high via R15 10k (datasheet: series R when tied to VIN) = power save: no reverse inductor current, so lowering VM never pumps energy into VIN_BB.\n'
       '• EN = VIN_BB × 0.262 (R5 110k / R6 39k): on at 2.94–3.17 V (U1 needs VIN ≥ 3.0 V to start), off at 2.56–2.79 V; also stops U1 if 3V3_OUT collapses.\n'
       '• Range: VSEL low (R18 pull-down; reset, boot, D1 floating) → R8 220k only → D7 0 % = 3.53 V. VSEL high → U1 pulls FB2 low, R11 ∥ R8 = 73.3k → D7 0 % = 6.94 V,\n'
       '   floating 5.93 V. Trim: ΔVM = −ΔV_D7avg × 470k/370k (R9 + R10). Floor 2.8 V (DRV8833 UVLO 2.6 V max, restart > 2.7 V): low range D7 ≤ 17 %, high range ≤ 98 %.\n'
       '   Worst case (1 % parts, PFM VFB +3 %): 3.7 V / 7.3 V, under TVS1 standoff 7.5 V. R10 100k / C10 100n: τ ≈ 7 ms, ≈ 9 mV VM ripple at 16 kHz.\n'
       '   Order: lights off, settle the trim, then raise VSEL; VSEL low before sleep. A stuck-low D7 / shorted C10 then gives only 3.5 V.\n'
       '• VM_SENSE R12 22k / R13 5.6k (× 0.203, 1.5 V at 7.3 V, SAADC gain 2/8) is also the VM bleed: τ ≈ 2 s, 1.8 mW at 7 V, lights on only. Mux on only while VM_SENSE ≤ set point.\n'
       '• Current: board input rating ≈ 1.5 A from the cell (F1 warm, TPS2116 2.5 A), i.e. ≈ 0.6 A at 7 V from 3.3 V; firmware enforces it from IMON × VM.\n'
       '   From 3V3_OUT cap the load at ≈ 1.3 W; start at the 2.8 V floor (soft start draws up to ≈ 1 A).\n'
       '• Layout: C4a and C18 (10 µF 0603) directly at VIN/PGND and VOUT/PGND; C6–C8 3×47 µF 1206 behind C18; 4-layer, solid GND under U1, EVM layout;\n'
       '   FB network (R7–R11) tight at FB, away from L1/L2. Total on VIN_BB ≈ 13 µF effective (counts against the 25 µF limit of the XIAO 3V3_OUT buck).')
s.save(sys.argv[1])
