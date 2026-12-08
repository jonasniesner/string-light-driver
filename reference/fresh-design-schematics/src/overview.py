import sys
W, H = 1500, 780
o = []
def box(x, y, w, h, title, sub='', fill='#f7f9fc', stroke='#333'):
    o.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="{fill}" stroke="{stroke}" stroke-width="1.6"/>')
    o.append(f'<text x="{x+w/2}" y="{y+22}" text-anchor="middle" font-size="15" font-weight="600">{title}</text>')
    for i, line in enumerate(sub.split('\n') if sub else []):
        o.append(f'<text x="{x+w/2}" y="{y+42+i*16}" text-anchor="middle" font-size="12" fill="#444">{line}</text>')
def line(pts, color='#222', w=3, dash=None, arrow=False):
    d = ' '.join(f'{x},{y}' for x, y in pts)
    da = f' stroke-dasharray="{dash}"' if dash else ''
    ma = ' marker-end="url(#a)"' if arrow else ''
    o.append(f'<polyline points="{d}" fill="none" stroke="{color}" stroke-width="{w}"{da}{ma}/>')
def label(x, y, t, color='#1a5fb4', size=12, anchor='middle', weight='normal'):
    o.append(f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-size="{size}" fill="{color}" font-weight="{weight}">{t}</text>')
def dot(x, y):
    o.append(f'<circle cx="{x}" cy="{y}" r="4" fill="#222"/>')

PY = 430  # main power row
C = '#1a5fb4'  # control colour
# power row blocks
box(20, PY-45, 120, 90, 'J3 1S LiPo', 'JST-PH\n3.0–4.2 V')
box(175, PY-55, 130, 110, 'Q1, Q3+U4, F1', 'reverse-polarity FET\n2S cut-off (4.5 V)\n2 A PTC')
box(470, PY-60, 170, 120, 'U3 TPS2116', 'input switch\nVIN1: 3V3_OUT (low power)\nVIN2: cell (high power)\noff: 0.05 µA', fill='#eef6ee')
box(690, PY-60, 220, 120, 'U1 TPS63070', 'buck-boost\nVM 2.8–3.53 V (VSEL low)\nVM 2.8–6.94 V (VSEL high)\nfirmware trim, power save', fill='#eef6ee')
box(985, PY-60, 170, 120, 'U2 DRV8833', '2 × H-bridge\n0.33 Ω sense per output\ntrip 485–727 mA\nSchottky clamps', fill='#eef6ee')
box(1220, PY-45, 130, 90, 'J4', '2 string outputs\n(A1/A2, B1/B2)')
# XIAO
box(330, 70, 560, 160, 'MOD1 XIAO nRF54LM20A', 'nRF54LM20A (BLE) + nPM1300 PMIC: charger, fuel gauge, ship mode, 3V3_OUT buck (0.6 A)\nreflowed by Seeed, edge pins + underside pads', fill='#fdf6e9')
# power lines
line([(140, PY), (175, PY)])
line([(305, PY), (400, PY), (400, PY+30), (470, PY+30)])
dot(400, PY); label(352, PY-10, 'BAT_P', '#222')
line([(400, PY), (400, 230)]); label(408, 260, 'BAT+', '#222', anchor='start')
line([(560, 230), (560, 300), (440, 300), (440, PY-30), (470, PY-30)]); label(568, 262, '3V3_OUT', '#222', anchor='start')
line([(640, PY), (690, PY)]); label(665, PY-10, 'VIN_BB', '#222')
line([(910, PY), (985, PY)]); label(960, PY-10, 'VM', '#222'); dot(930, PY)
line([(1155, PY), (1220, PY)])
# control lines (dashed blue)
def ctl(pts, text, tx, ty, anchor='middle'):
    line(pts, C, 1.6, '6,4', True); label(tx, ty, text, C, 12, anchor)
ctl([(500, 230), (500, PY-60)], 'D2 PWR_EN', 506, 345, 'start')
label(506, 360, '(+ DRV8833 nSLEEP)', C, 11, 'start')
ctl([(620, 230), (620, PY-60)], 'D8 SRC_BAT', 626, 322, 'start')
ctl([(740, 230), (740, PY-60)], 'D7 TRIM (PWM)', 734, 280, 'end')
ctl([(780, 230), (780, PY-60)], 'D1 VSEL', 786, 300, 'start')
ctl([(930, PY), (930, 205), (892, 205)], 'D0 VM_SENSE', 936, 330, 'start')
ctl([(890, 150), (1070, 150), (1070, PY-60)], 'D3–D6 (2 × IN1/IN2, PWM)', 1076, 200, 'start')
ctl([(1030, PY-60), (1030, 180), (892, 180)], 'nFAULT → D20', 1036, 300, 'start')
ctl([(1130, PY+60), (1130, 560), (360, 560), (360, 232)], 'IMON_A / IMON_B (per-output current) → D9 / D10', 730, 578)
# button
box(70, 120, 150, 70, 'SW2 button', 'SHPHLD: wake / events')
line([(220, 155), (330, 155)], C, 1.6, '6,4', True)
# legend + notes
label(20, 30, 'String Light Driver, fresh design: one-page overview (2026-12-07)', '#111', 20, 'start', '600')
label(20, 640, 'Thick black = power path. Dashed blue = control / measurement to the XIAO.', '#444', 13, 'start')
label(20, 662, 'Off / ship mode: U3 off, so U1 and U2 have no supply; ≈2–3 µA from the cell. Low power runs the lights from the XIAO 3V3_OUT (gauge sees them, ≈1.3 W max);', '#444', 13, 'start')
label(20, 684, 'high power runs them from the cell (≤ 1.5 A in). Firmware sets VM with the trim; VSEL high is needed above 3.5 V, so a firmware fault defaults to a 3 V-safe ceiling.', '#444', 13, 'start')
label(20, 706, 'Constant current: firmware lowers VM until the measured current matches (one output / polarity at a time). Hardware backstops: DRV8833 trip and overcurrent shutdown, TVS1 7.5 V on VM.', '#444', 13, 'start')
svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="system-ui, sans-serif">'
       '<defs><marker id="a" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0,0 L8,4 L0,8 z" fill="#1a5fb4"/></marker></defs>'
       f'<rect width="{W}" height="{H}" fill="#fff"/>' + ''.join(o) + '</svg>')
open(sys.argv[1], 'w').write(svg)
