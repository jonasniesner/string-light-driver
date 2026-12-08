import re, sys, os
D = sys.argv[1]
def load(f):
    t = open(os.path.join(D, f)).read()
    m = re.search(r'<svg[^>]*>', t)
    vb = re.search(r'viewBox="([^"]*)"', m.group(0)).group(1)
    w, h = [float(v) for v in vb.split()[2:]]
    return vb, w, h, t[m.end():t.rfind('</svg>')]
G, HD, M = 30, 0, 30   # gap, sheet header, margin
rows = [['nA_battery.svg', 'nB1_switches.svg', 'nD_mcu.svg'], ['nB2_boost.svg', 'nC_driver.svg']]
names = {'nA_battery.svg': 'A · Battery input', 'nB1_switches.svg': 'B1 · Input switch', 'nD_mcu.svg': 'D · XIAO module',
         'nB2_boost.svg': 'B2 · Buck-boost → VM', 'nC_driver.svg': 'C · String driver'}
out, y, W = [], M + 50, 0
for r in rows:
    x, rh = M, 0
    for f in r:
        vb, w, h, body = load(f)
        out.append(f'<rect x="{x-8}" y="{y-8}" width="{w+16}" height="{h+HD+16}" fill="none" stroke="#bbb" stroke-width="1.5" rx="6"/>')
        out.append(f'<svg x="{x}" y="{y+HD}" width="{w}" height="{h}" viewBox="{vb}">{body}</svg>')
        x += w + G; rh = max(rh, h + HD)
    W = max(W, x - G + M); y += rh + G
H = y - G + M
title = ('<text x="30" y="50" font-size="30" font-weight="700" fill="#111">String Light Driver, fresh design: all component-level sheets (2026-12-07)</text>'
         '<text x="30" y="%d" font-size="16" fill="#555">Signal flow: A (cell) → B1 (input switch) → B2 (buck-boost, VM) → C (driver, J4); D = XIAO pin map. Port labels name the sheet each net goes to.</text>' % (H - 8))
svg = (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{W:.0f}" height="{H+20:.0f}" viewBox="0 0 {W:.0f} {H+20:.0f}" font-family="system-ui, sans-serif">'
       f'<rect width="100%" height="100%" fill="#fff"/>' + title + ''.join(out) + '</svg>')
open(sys.argv[2], 'w').write(svg)
print(W, H)
