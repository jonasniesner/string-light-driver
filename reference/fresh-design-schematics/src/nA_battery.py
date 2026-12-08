import sys
import schemdraw.elements as elm
from lib import Sheet, box
s = Sheet('A · Battery input: reverse polarity (low-side N-FET), 2S / overvoltage cut-off, PTC')
s.title_at = (-3, 2.6)
QS = 8.0  # Q3 source x
s.add(elm.Battery().at((0, -4)).to((0, -1)).reverse()
      .label('J3 JST-PH\n1S LiPo\npin 2 = +\npin 1 = −', loc='bottom', ofst=0.3))
s.wire((0, -1), (0, 0), (QS, 0)); s.net((1.2, 0), 'BAT_RAW')
s.dot((5.0, 0))
# Q1 low side: DRAIN on the cell's minus, SOURCE on board GND, gate from the cell's plus (body diode conducts only for a correct cell)
q1 = elm.NFet(bulk=True).theta(90).at((4.5, -5.5)).label('Q1 AO3400A\n(SOT-23: 1 G, 2 S, 3 D)', loc='bottom', ofst=0.3)
s.add(q1)
s.text((q1.drain[0] - 0.1, -6.1), 'D', size=9); s.text((q1.source[0] + 0.1, -6.1), 'S', size=9)
s.wire((0, -4), (0, -5.5), q1.drain); s.net((1.6, -5.5), 'CELL−', loc='bottom')
g = (q1.gate[0], -2.6)
s.wire((5.0, 0), (5.0, -1.0)); s.R((5.0, -1.0), (5.0, -2.6), '', loc='bottom'); s.text((4.1, -1.7), 'R1\n100k', size=10)
s.wire((5.0, -2.6), g, q1.gate) if g[0] != 5.0 else s.wire(g, q1.gate)
s.net((5.2, -3.6), 'Q1_G', loc='right', ofst=0.1)
s.wire(q1.source, (9.0, -5.5)); s.gnd((9.0, -5.5)); s.text((10.3, -6.1), 'board GND', size=10)
# 2S / overvoltage cut-off: Q3 high-side P-FET (source on the cell side), U4 4.5 V CMOS detector
q3 = elm.PFet(bulk=True).theta(90).at((QS, 0)).reverse()
s.add(q3)
s.text((q3.source[0] + 1.6, 1.3), 'Q3 AO3401A\n(SOT-23: 1 G, 2 S, 3 D)', size=10)
s.text((q3.source[0] - 0.1, 0.45), 'S', size=9); s.text((q3.drain[0] + 0.1, 0.45), 'D', size=9)
GY = -2.4; gx = q3.gate[0]
s.wire(q3.gate, (gx, GY))
s.dot((7.0, 0)); s.C((7.0, 0), (7.0, GY), '', loc='bottom'); s.text((7.9, -1.3), 'C20\n100n', size=10)
s.wire((7.0, GY), (gx, GY)); s.dot((gx, GY)); s.net((7.2, GY), 'Q3_G', loc='bottom', ofst=0.1)
U = box(s, gx + 3.6, -1.6, 5.0, 3.0, 'U4\nXC61CC4502MR-G\n4.5 V detector', {
    'VOUT': ('left', 0.8, 1), 'VIN': ('left', 2.0, 3), 'VSS': ('bottom', 2.5, 2)})
s.R((gx, GY), U['VOUT'], 'R23 1M', loc='top')
s.dot((6.2, 0))
s.wire((6.2, 0), (6.2, U['VIN'][1]), U['VIN']); s.net((8.6, U['VIN'][1]), 'BAT_RAW', loc='top', ofst=0.1)
s.gnd(U['VSS'])
FX = q3.drain[0] + 9.0
s.wire(q3.drain, (FX, 0))
# fuse + bulk cap
s.F((FX, 0), (FX + 2.5, 0), 'F1 PTC 2 A hold, 1812')
s.wire((FX + 2.5, 0), (FX + 7, 0)); s.dot((FX + 4, 0)); s.net((FX + 4, 0), 'BAT_P')
s.C((FX + 4, 0), (FX + 4, -2.2), 'C2\n10µ', loc='bottom'); s.gnd((FX + 4, -2.2))
s.port((FX + 7, 0), 'to XIAO BAT+ (pad 40)\nto U3 VIN2 (sheet B1)')
s.note((-3, -8.0),
       'How it works:\n'
       '• Q1 drain on CELL−, source on board GND. Correct cell: body diode conducts at once, Vgs = Vcell via R1 → fully on (both directions).\n'
       '• Reversed cell: body diode reverse-biased, gate at the cell\'s minus → off. No current, no USB needed.\n'
       '• Edge case: reversed cell AND USB plugged in: the charger lifts BAT_RAW through the Q3 body diode, partly turns Q1 on, which pulls it down again → Q1 settles\n'
       '   in its linear region at the charger\'s trickle current (≈15 mA, ≈70 mW in Q1). Survivable, but verify on the bench.\n'
       '• 2S / overvoltage: U4 XC61CC4502 (CMOS out, VIN 3, VSS 2, VOUT 1; abs max 12 V, operating ≤ 10 V) watches the cell. Below 4.41–4.59 V VOUT = 0 V → Q3 on;\n'
       '   above release (VDF × 1.02–1.08 = 4.50–4.96 V) VOUT = cell voltage → Q3 Vgs = 0 → off. Every 1S cell incl. 4.35 V HV passes; every 2S pack (≥ 6 V) is blocked.\n'
       '   Q3 source on the cell side: its body diode conducts only board → cell, so charging works and a 2S pack cannot reach BAT_P. 3S (12.6 V) is out of scope.\n'
       '• C20 (gate–source) holds Q3 off for the U4 ≤ 0.2 ms response on a 2S hot plug (gate moves ≈ 17 mV); R23 · C20 = 100 ms soft start for a 1S cell.\n'
       '• Standby: U4 ≈ 1 µA typ (3.2 µA max at 4 V); FETs 0 µA. Q3 adds ≈ 0.08 Ω (≈ 0.12 V at 1.5 A from a 3.0 V cell).\n'
       '• F1 holds ≈1.4–1.6 A when warm (50–60 °C): firmware caps the estimated cell current (IMON × VM / η) at 1.5 A.\n'
       '• Test pads: TP10 on BAT_P (bench / jig supply without a cell), TP11 on BAT_RAW (cell side of the 2S cut-off).\n'
       'Layout rule: J3 pin 1 may reach GND ONLY through Q1 (no pour, no via, XIAO BAT− pad stays on board GND).')
s.save(sys.argv[1])
