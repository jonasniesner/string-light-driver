import sys
import schemdraw.elements as elm
from lib import Sheet, box
s = Sheet('B1 · Input selection: TPS2116 power mux, XIAO 3V3_OUT or cell → VIN_BB')
s.title_at = (-4, 2.8)
P = box(s, 6, 0, 6, 5, 'U3\nTPS2116\n(power mux)', {
    'VIN1': ('left', 1, 3), 'VIN2': ('left', 2.6, 6),
    'MODE': ('bottom', 1.2, 5), 'PR1': ('bottom', 3.4, 4), 'GND': ('bottom', 5.0, 1),
    'VOUT': ('right', 1, '2, 7'), 'ST': ('right', 3, 8)})
# inputs
y1 = P['VIN1'][1]; y2 = P['VIN2'][1]
s.port((-3, y1), '3V3_OUT\nXIAO pin 12', side='left'); s.wire((-3, y1), P['VIN1'])
s.dot((-1.0, y1)); s.C((-1.0, y1), (-1.0, y1 - 2.0), '', loc='bottom'); s.gnd((-1.0, y1 - 2.0)); s.text((-1.9, y1 - 1.0), 'C3\n1µ', size=9.5)
s.port((-3, y2 - 3.4), 'BAT_P\n(sheet A)', side='left')
s.wire((-3, y2 - 3.4), (1.6, y2 - 3.4), (1.6, y2), P['VIN2']); s.dot((1.6, y2 - 3.4))
# PR1: pulled up from BAT_P OR 3V3_OUT (DN1 BAV70), pulled low only when D8 AND PWR_EN are high (Q2A/Q2B in series)
K = (1.6, -8.6); YP = -11.0
s.D((1.6, y2 - 3.4), K, 'DN1a', loc='bottom'); s.dot(K)
s.port((-2.4, K[1]), '3V3_OUT', side='left'); s.D((-2.4, K[1]), K, 'DN1b', loc='bottom')
s.text((-0.4, K[1] - 1.1), 'DN1 = BAV70 (SOT-23:\n1, 2 = A; 3 = K)', size=9)
s.R(K, (1.6, YP), 'R14\n1M', loc='bottom'); s.wire((1.6, YP), (pr0 := P['PR1'][0], YP))
s.wire(P['PR1'], (pr0, YP)); s.dot((pr0, YP))
s.wire((pr0, YP), (pr0 + 5.4, YP)); s.C((pr0 + 5.4, YP), (pr0 + 5.4, YP - 2.0), 'C12\n1n', loc='bottom'); s.gnd((pr0 + 5.4, YP - 2.0))
qa = elm.NFet(bulk=True).theta(0).at((pr0, YP)).reverse(); s.add(qa)
qb = elm.NFet(bulk=True).theta(0).at(qa.source).reverse(); s.add(qb); s.gnd(qb.source)
s.text((pr0 + 1.0, qa.gate[1] - 0.2), 'Q2B (4 S, 5 G, 3 D)', halign='left', size=9.5)
s.text((pr0 + 1.0, qb.gate[1] - 0.2), 'Q2A (1 S, 2 G, 6 D)', halign='left', size=9.5)
s.text((pr0 + 1.0, qb.gate[1] - 1.4), 'Q2 = 2N7002DW (dual)', halign='left', size=9)
s.wire(qa.gate, (pr0 - 4.6, qa.gate[1])); s.port((pr0 - 4.6, qa.gate[1]), 'PWR_EN (D2)', side='left')
s.wire(qb.gate, (pr0 - 4.6, qb.gate[1]))
s.port((pr0 - 4.6, qb.gate[1]), 'SRC_BAT ← D8', side='left')
xr = pr0 - 3.2; s.dot((xr, qb.gate[1])); s.R((xr, qb.gate[1]), (xr, qb.gate[1] - 2.2), 'R24\n100k', loc='bottom'); s.gnd((xr, qb.gate[1] - 2.2))
# MODE
md = P['MODE']; s.wire(md, (md[0], -6.0)); s.dot((md[0], -6.0))
s.R((md[0], -6.0), (md[0] - 2.4, -6.0), '', loc='top'); s.text((md[0] - 1.2, -5.4), 'R3 100k', size=9)
s.gnd((md[0] - 2.4, -6.0))
s.wire((md[0], -6.0), (md[0], -6.8)); s.port((md[0], -6.8), 'PWR_EN ← D2\n(+ U2 nSLEEP)', side='bottom')
s.gnd(P['GND'])
s.text((P['ST'][0] + 0.9, P['ST'][1] + 0.3), 'nc', size=9)
# output
s.wire(P['VOUT'], (20, P['VOUT'][1])); s.net((16, P['VOUT'][1]), 'VIN_BB')
s.port((20, P['VOUT'][1]), 'VIN_BB → sheet B2')
yv = P['VOUT'][1]; s.dot((18, yv)); s.wire((18, yv), (18, yv - 1.6)); s.port((18, yv - 1.6), 'TP8', side='bottom')
s.note((-4, -19.0),
       'Intent: one 2-input mux (VIN1 = XIAO 3.3 V, VIN2 = cell). Only one input is ever connected; both channels block reverse current by voltage (42 mV).\n'
       '• Off: PWR_EN (D2) low → Q2B off → PR1 high → VIN_BB off, whatever D8 does. Reset, sleep, ship mode: R3 / R24 hold PWR_EN / SRC_BAT low, R14 holds PR1 high.\n'
       '• Low power: D2 high, D8 low → VIN1 (3.3 V rail; the gauge sees the lights).   High power: D8 high, then D2 high → Q2A+Q2B on, PR1 low → VIN2 (cell).\n'
       '• AUTO (PWR_EN low + PR1 low) only for ≈0.3 ms after D2 drops while D8 is high (C12 1n × R14 1M); lights are already off then (nSLEEP = PWR_EN).\n'
       '• No R4: the D8 FET (Q2A) only matters while Q2B is on, i.e. while firmware drives D2 high; configure D8 as an output before D2.\n'
       '• PR1 pull-up from BAT_P OR 3V3_OUT (BAV70, nA leakage): stays high with no cell / a tripped protected cell on USB, and with the nRF unpowered.\n'
       '• C3 1 µF only: the XIAO TPS628438 allows ≤ 25 µF effective on 3V3_OUT incl. its own 3×4.7 µF and C4 behind the mux.\n'
       '• Firmware: lights off (D3-D6 low) before any mux change. Never switch to the cell while running: off (D2 low, D8 low), wait ≥ 8 s for VIN_BB < 1 V\n'
       '   (TPS2116 soft start only from VOUT < 1 V), then D8, then D2. Cell → 3V3_OUT while running is fine (the mux waits until VIN_BB falls). USB present → VIN1 only.\n'
       '• TPS2116 (SLVSFG1A): 2.5 A continuous, 4 A pulsed (1 ms), 40 mΩ, OFF 0.05 µA typ / 1.3 µA max; break-before-make 6.2 µs; no current limit. Seeed OPL 310000008.')
s.save(sys.argv[1])
