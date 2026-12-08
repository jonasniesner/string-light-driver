import sys
import schemdraw.elements as elm
from lib import Sheet, box
s = Sheet('D · XIAO nRF54LM20A V1.0: pin use, one button, test pads')
s.title_at = (-4, 6.0)
P = box(s, 6, 0, 8, 12, 'MOD1\nXIAO nRF54LM20A\nV1.0 (Seeed files\n2026-05-08)\nreflowed flat', {
    'D1': ('left', 1.5, 'P1.31'), 'SHPHLD': ('left', 4.5, 'pad 43'),
    'D0': ('right', 0.8, 'P1.00'), 'D2': ('right', 1.8, 'P1.30'), 'D7': ('right', 2.8, 'P1.09'),
    'D8': ('right', 3.8, 'P1.04'), 'D10/A4': ('right', 5.0, 'P1.06'), 'D9/A5': ('right', 6.0, 'P1.05'),
    'D3': ('right', 7.2, 'P1.29'), 'D4': ('right', 8.0, 'P1.03'), 'D6': ('right', 8.8, 'P1.08'),
    'D5': ('right', 9.6, 'P1.07'), 'D21 pad 25': ('right', 10.6, 'P0.02'), 'D20 pad 24': ('right', 11.4, 'P0.01'),
    'VBUS': ('top', 1, 'pin 14'), '3V3': ('top', 2.6, 'pin 12'), 'SWDIO': ('top', 4.2, 32),
    'SWCLK': ('top', 5.6, 33), 'nRST': ('top', 7.0, 34),
    'BAT+': ('bottom', 2, 'pad 40'), 'GND': ('bottom', 5, '13,35,41,42,46')})
# right side ports
for k, t in [('D0', 'VM_SENSE, A0 (B2)'), ('D2', 'PWR_EN → U3 MODE (B1)\n+ U2 nSLEEP (C)'), ('D7', 'TRIM, PWM (B2)'),
             ('D8', 'SRC_BAT → Q2 / U3 PR1 (B1)'), ('D10/A4', 'IMON_B (C)'), ('D9/A5', 'IMON_A (C)'),
             ('D3', 'AIN1 (C)'), ('D4', 'AIN2 (C)'), ('D6', 'BIN1 (C)'), ('D5', 'BIN2 (C)'),
             ('D21 pad 25', 'not used (pad only)'), ('D20 pad 24', 'nFAULT (C)')]:
    p = P[k]; s.wire(p, (p[0] + 1.2, p[1])); s.port((p[0] + 1.2, p[1]), t)
# top: test pads
for k, t in [('VBUS', 'TP1\n5V'), ('SWDIO', 'TP3'), ('SWCLK', 'TP4'), ('nRST', 'TP5')]:  # bottom test pads
    s.port(P[k], t, side='top')
s.wire(P['3V3'], (P['3V3'][0], 3.4), (-3.0, 3.4)); s.port((-3.0, 3.4), '3V3_OUT → U3 VIN1 (B1)\n+ TP2', side='left')
s.text((12.5, 3.9), 'test pads on the bottom (pogo jig)', size=9)
# bottom
s.wire(P['BAT+'], (8, -14.4)); s.port((8, -14.4), 'BAT_P (sheet A)', side='bottom')
s.gnd(P['GND']); s.wire(P['GND'], (P['GND'][0] + 2.0, P['GND'][1])); s.port((P['GND'][0] + 2.0, P['GND'][1]), 'TP9 GND')
# D1 = VSEL (range select)
d1 = P['D1']; s.wire(d1, (1.0, d1[1])); s.port((1.0, d1[1]), 'VSEL → U1 range (B2)\nhigh = up to 6.9 V', side='left')
# the only button: on the nPM1300 SHPHLD pin
sh = P['SHPHLD']
s.wire(sh, (0.5, sh[1])); s.dot((2.6, sh[1])); s.net((3.2, sh[1]), 'SHPHLD', loc='top', ofst=0.05)
s.add(elm.Button().at((0.5, sh[1])).to((0.5, sh[1] - 2.2)).label('SW2\nbutton', loc='bottom')); s.gnd((0.5, sh[1] - 2.2))
s.wire((2.6, sh[1]), (2.6, sh[1] - 1.6)); s.port((2.6, sh[1] - 1.6), 'TP6', side='bottom')
s.note((-4.0, -7.6),
       'Inside the XIAO (not on this board):\n'
       'nPM1300 TWI → P1.17/P1.18\n'
       'nPM1300 GPIO0/1 → P1.25/P1.26\n'
       '(PMIC interrupt: button events)')
s.note((-4, -16.0),
       'Assembly: Seeed Fusion PCBA places and reflows everything incl. MOD1 (Seeed product, SKU 100023651 in the BOM MPN column; not in the OPL, Seeed sources it).\n'
       '   Ask fusion@seeed.cc: do they reflow its underside pads, and which revision (V1.0 / V2.0) do they fit? Paste on all MOD1 pads, unused ones on isolated copper.\n'
       'Footprint: pad numbers here (24, 25, 32-35, 40-46) are from hardware/lib/string-light-driver.pretty/XIAO_nRF54LM20A_SMD.kicad_mod (Darren, made by xiao_fp.py),\n'
       '   NOT Seeed\'s numbering (Seeed: D20 = U7.16, D21 = U7.17, BAT+ = TP9, SHPHLD = TP21). Check every used pad against Seeed\'s board file by position before layout.\n'
       'Underside / non-edge pads used: BAT+ (40), SHPHLD (43), GND, D20 nFAULT (24, half-pitch castellation per xiao_fp.py). D21 (25) kept, unconnected.\n'
       'Not connected, on isolated pads: 15-23 (D11-D19), 26-31 (D22-D27), 36-38 (SAMD11 SWD/RST), 39 (aux 3V3), 44-45 (NFC).\n'
       'SW2 on SHPHLD: wake from ship mode (16 ms-3 s, default 96 ms). Press/release events need host-int-gpios = gpio1 pin 25, pmic-int-pin = 0 in DT.\n'
       'Long-press reset: on by default, can be disabled; hold time not published -> measure. NTC removed: charge limits from die temperature.\n'
       'Sleep checklist (firmware): D7 TRIM driven LOW, D3-D6 low, PWR_EN (= nSLEEP)/SRC_BAT/VSEL low, nFAULT pull-up off, QSPI flash in deep power-down,\n'
       '   watchdog on. Keep D3-D6 low during boot (check the bootloader does not toggle them). Status LED: XIAO RGB LED (P1.22-24); D1 is VSEL.\n'
       'Power rules (firmware): lights off (D3-D6 low) before any mux or VSEL change; VSEL high only after the trim settles, low before sleep;\n'
       '   low power on = trim settled, D2; high power (cold start only) = trim settled, D8, then D2; off = D2, then D8. Change source only via off + 5 s wait. USB → VIN1 only.\n'
       '   Mux on only while VM_SENSE ≤ set point; LEDs on only once VM_SENSE reads it; ignore nFAULT until VM_SENSE > 2.8 V + 1 ms. VM floor 2.8 V. Low power: cap ≈1.3 W.\n'
       '   High power: cell current ≤ 1.5 A (IMON × VM estimate, F1 warm); cut off on the LOADED cell voltage; no high-power start below ≈ 3.2 V. nFAULT → D2 low at once.')
s.save(sys.argv[1])
