#!/usr/bin/env python3
"""Build explorer.html: an interactive 2D (SVG) + optional 3D explorer of the real v0.4 board.

    python3 hardware/tools/viewer/gen_explorer.py [-o OUT.html] [--no-3d]

Reads the board of record (string-light-driver.silk.kicad_pcb), pin names from the schematic, the part/net texts in
descriptions.py and renders/board.glb (3D tab; GLB node names = references). Warns about any part or net without a
description and exits 1 if there is one.
"""
import argparse
import json
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
HW = os.path.normpath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, HW)

import sexp  # noqa: E402  (hardware/sexp.py)
from descriptions import PARTS, NETS, GROUPS, DISPLAY_VALUE, PIN_NAMES, UNUSED_NET  # noqa: E402
from gen_viewer import css_tokens, BASE_CSS, THEME_JS, THREE, compact_glb, b64  # noqa: E402

PCB = os.path.join(HW, 'string-light-driver.silk.kicad_pcb')
SCH = os.path.join(HW, 'string-light-driver.kicad_sch')
GLB = os.path.join(HW, 'renders', 'board.glb')
DEFAULT_OUT = os.path.expanduser('~/claude-assistant/data/string-lights/explorer.html')
CU = ['F.Cu', 'In1.Cu', 'In2.Cu', 'B.Cu']


def kids(node, name):
    return [q for q in node if isinstance(q, list) and q and q[0] == name]


def kid(node, name):
    k = kids(node, name)
    return k[0] if k else None


def f(x):
    return float(x)


def r3(x):
    return ('%.3f' % x).rstrip('0').rstrip('.')


class XF:
    """KiCad footprint transform: local (x, y) -> board, rotation counter-clockwise on screen (y down)."""

    def __init__(self, x, y, rot):
        self.x, self.y, self.rot = x, y, rot
        a = math.radians(rot)
        self.c, self.s = math.cos(a), math.sin(a)

    def __call__(self, px, py):
        return self.x + px * self.c + py * self.s, self.y - px * self.s + py * self.c


def sch_pin_names():
    t = sexp.parse(open(SCH, encoding='utf-8').read())[0]
    libs = kid(t, 'lib_symbols')

    def pins(sym, acc):
        for q in sym:
            if isinstance(q, list) and q:
                if q[0] == 'pin':
                    acc[sexp.val(kid(q, 'number')[1])] = sexp.val(kid(q, 'name')[1])
                elif q[0] == 'symbol':
                    pins(q, acc)
        return acc
    lib = {sexp.val(s[1]): pins(s, {}) for s in libs[1:] if isinstance(s, list)}
    out = {}
    for x in kids(t, 'symbol'):
        lid = sexp.val(kid(x, 'lib_id')[1])
        ref = [sexp.val(q[2]) for q in kids(x, 'property') if sexp.val(q[1]) == 'Reference']
        if ref:
            out[ref[0]] = lib.get(lid, {})
    return out


def netname(n):
    return n[1:] if n.startswith('/') else n


def build():
    t = sexp.parse(open(PCB, encoding='utf-8').read())[0]
    nets = {}            # pcb net number -> display name
    for n in kids(t, 'net'):
        if sexp.val(n[2]):
            nets[n[1]] = netname(sexp.val(n[2]))
    net_ids = {}         # display name -> our index

    def nid(name):
        if name not in net_ids:
            net_ids[name] = len(net_ids)
        return net_ids[name]
    for k in sorted(nets.values(), key=lambda s: (s.startswith('unconnected'), s)):
        nid(k)
    by_layer = {l: [] for l in CU}
    zones = {l: [] for l in CU}
    vias = []
    trk_len = {}
    trk_layers = {}

    # outline
    edge = []
    for g in kids(t, 'gr_line') + kids(t, 'gr_arc'):
        if sexp.val(kid(g, 'layer')[1]) != 'Edge.Cuts':
            continue
        if g[0] == 'gr_line':
            s, e = kid(g, 'start'), kid(g, 'end')
            edge.append('M%s %sL%s %s' % (s[1], s[2], e[1], e[2]))
        else:
            s, m, e = [(f(kid(g, k)[1]), f(kid(g, k)[2])) for k in ('start', 'mid', 'end')]
            ax, ay = s; bx, by = m; cx, cy = e
            d = 2 * (ax * (by - cy) + bx * (cy - ay) + cx * (ay - by))
            ux = ((ax * ax + ay * ay) * (by - cy) + (bx * bx + by * by) * (cy - ay) + (cx * cx + cy * cy) * (ay - by)) / d
            uy = ((ax * ax + ay * ay) * (cx - bx) + (bx * bx + by * by) * (ax - cx) + (cx * cx + cy * cy) * (bx - ax)) / d
            rad = math.hypot(ax - ux, ay - uy)
            sweep = 1 if ((bx - ax) * (cy - ay) - (by - ay) * (cx - ax)) > 0 else 0
            edge.append('M%s %sA%s %s 0 0 %d %s %s' % (r3(ax), r3(ay), r3(rad), r3(rad), sweep, r3(cx), r3(cy)))
    xs, ys = [], []
    for p in edge:
        nums = [float(v) for v in re.findall(r'-?[\d.]+', p)]
        xs += nums[0::2][:1] + nums[-2:-1]; ys += nums[1::2][:1] + nums[-1:]
    bx0, by0, bx1, by1 = min(xs), min(ys), max(xs), max(ys)

    for s in kids(t, 'segment'):
        L = sexp.val(kid(s, 'layer')[1])
        if L not in by_layer:
            continue
        n = nets.get(kid(s, 'net')[1], '')
        a, b, w = kid(s, 'start'), kid(s, 'end'), kid(s, 'width')[1]
        by_layer[L].append('<line class="cu n%d" x1="%s" y1="%s" x2="%s" y2="%s" stroke-width="%s"/>'
                           % (nid(n), a[1], a[2], b[1], b[2], w))
        trk_len[n] = trk_len.get(n, 0) + math.hypot(f(a[1]) - f(b[1]), f(a[2]) - f(b[2]))
        trk_layers.setdefault(n, set()).add(L)
    for v in kids(t, 'via'):
        n = nets.get(kid(v, 'net')[1], '')
        at, size, drill = kid(v, 'at'), f(kid(v, 'size')[1]), f(kid(v, 'drill')[1])
        vias.append('<circle class="cu via n%d" cx="%s" cy="%s" r="%s"/><circle class="hole" cx="%s" cy="%s" r="%s"/>'
                    % (nid(n), at[1], at[2], r3(size / 2), at[1], at[2], r3(drill / 2)))
    for z in kids(t, 'zone'):
        n = netname(sexp.val(kid(z, 'net_name')[1]))
        if not n:
            continue
        for fp in kids(z, 'filled_polygon'):
            L = sexp.val(kid(fp, 'layer')[1])
            pts = kid(fp, 'pts')
            d = 'M' + 'L'.join('%s %s' % (p[1], p[2]) for p in pts[1:] if p[0] == 'xy') + 'Z'
            zones[L].append('<path class="cu zone n%d" d="%s"/>' % (nid(n), d))
            trk_layers.setdefault(n, set()).add(L)

    pin_names = sch_pin_names()
    parts = {}
    fp_svg = {'F': [], 'B': []}
    missing = []
    for fp in kids(t, 'footprint'):
        props = {sexp.val(p[1]): sexp.val(p[2]) for p in kids(fp, 'property')}
        ref = props.get('Reference', '?')
        side = 'B' if sexp.val(kid(fp, 'layer')[1]) == 'B.Cu' else 'F'
        at = kid(fp, 'at')
        xf = XF(f(at[1]), f(at[2]), f(at[3]) if len(at) > 3 else 0.0)
        pads, pins = [], {}
        for p in kids(fp, 'pad'):
            layers = [sexp.val(x) for x in kid(p, 'layers')[1:]]
            cu = [l for l in layers if l.endswith('.Cu')]
            if not cu:
                continue
            num = sexp.val(p[1])
            pa = kid(p, 'at')
            cx, cy = xf(f(pa[1]), f(pa[2]))
            ang = f(pa[3]) if len(pa) > 3 else 0.0
            w, h = f(kid(p, 'size')[1]), f(kid(p, 'size')[2])
            nn = kid(p, 'net')
            n = netname(sexp.val(nn[2])) if nn else ''
            cls = 'cu pad n%d' % nid(n) if n else 'cu pad nc'
            if any(l.startswith('*') for l in cu) or p[2] == 'thru_hole':
                cls += ' th'
            shape = p[3]
            if shape == 'circle':
                el = '<circle class="%s" cx="%s" cy="%s" r="%s"/>' % (cls, r3(cx), r3(cy), r3(w / 2))
            else:
                rx = 0
                if shape == 'roundrect':
                    rr = kid(p, 'roundrect_rratio')
                    rx = min(w, h) * (f(rr[1]) if rr else 0.25)
                elif shape == 'oval':
                    rx = min(w, h) / 2
                el = '<rect class="%s" x="%s" y="%s" width="%s" height="%s"%s%s/>' % (
                    cls, r3(cx - w / 2), r3(cy - h / 2), r3(w), r3(h), ' rx="%s"' % r3(rx) if rx else '',
                    ' transform="rotate(%s %s %s)"' % (r3(-ang), r3(cx), r3(cy)) if ang % 360 else '')
            if p[2] in ('thru_hole', 'np_thru_hole'):
                dr = kid(p, 'drill')
                if dr:
                    el += '<circle class="hole" cx="%s" cy="%s" r="%s"/>' % (r3(cx), r3(cy), r3(f(dr[1]) / 2))
            pads.append(el)
            if num and n:
                if num not in pins or pins[num].startswith('unconnected'):
                    pins[num] = n
        # courtyard
        crt, pts = [], []
        for g in fp:
            if not (isinstance(g, list) and g and g[0] in ('fp_line', 'fp_rect', 'fp_circle', 'fp_poly')):
                continue
            ly = kid(g, 'layer')
            if not ly or not sexp.val(ly[1]).endswith('CrtYd'):
                continue
            if g[0] == 'fp_line':
                a, b = xf(f(kid(g, 'start')[1]), f(kid(g, 'start')[2])), xf(f(kid(g, 'end')[1]), f(kid(g, 'end')[2]))
                crt.append('M%s %sL%s %s' % (r3(a[0]), r3(a[1]), r3(b[0]), r3(b[1]))); pts += [a, b]
            elif g[0] == 'fp_rect':
                sx, sy, ex, ey = f(kid(g, 'start')[1]), f(kid(g, 'start')[2]), f(kid(g, 'end')[1]), f(kid(g, 'end')[2])
                q = [xf(sx, sy), xf(ex, sy), xf(ex, ey), xf(sx, ey)]
                crt.append('M' + 'L'.join('%s %s' % (r3(a), r3(b)) for a, b in q) + 'Z'); pts += q
            elif g[0] == 'fp_circle':
                c = xf(f(kid(g, 'center')[1]), f(kid(g, 'center')[2]))
                e = xf(f(kid(g, 'end')[1]), f(kid(g, 'end')[2]))
                rad = math.hypot(c[0] - e[0], c[1] - e[1])
                crt.append('M%s %sa%s %s 0 1 0 %s 0a%s %s 0 1 0 %s 0' % (
                    r3(c[0] - rad), r3(c[1]), r3(rad), r3(rad), r3(2 * rad), r3(rad), r3(rad), r3(-2 * rad)))
                pts += [(c[0] - rad, c[1] - rad), (c[0] + rad, c[1] + rad)]
        if not pts:
            pts = [(xf.x - .5, xf.y - .5), (xf.x + .5, xf.y + .5)]
        x0, y0 = min(p[0] for p in pts), min(p[1] for p in pts)
        x1, y1 = max(p[0] for p in pts), max(p[1] for p in pts)
        cw, ch = x1 - x0, y1 - y0
        fs = max(0.32, min(1.6, min(max(cw, ch) / max(len(ref), 1) * 0.9, min(cw, ch) * 0.55)))
        vert = ch > cw * 1.5 and fs < 0.9 * min(1.6, ch / max(len(ref), 1))
        if vert:
            fs = max(0.32, min(1.6, ch / max(len(ref), 1) * 0.9, cw * 0.7))
        tx, ty = (x0 + x1) / 2, (y0 + y1) / 2
        txt = '<text class="ref" x="%s" y="%s" font-size="%s"%s>%s</text>' % (
            r3(tx), r3(ty), r3(fs), ' transform="rotate(-90 %s %s)"' % (r3(tx), r3(ty)) if vert else '', ref)
        hit = '<rect class="hit" x="%s" y="%s" width="%s" height="%s"/>' % (r3(x0), r3(y0), r3(cw), r3(ch))
        crt_el = '<path class="crt" d="%s"/>' % ''.join(crt) if crt else ''
        fp_svg[side].append('<g class="fp" data-ref="%s">%s%s%s%s</g>' % (ref, hit, ''.join(pads), crt_el, txt))
        info = PARTS.get(ref)
        if not info:
            missing.append('part %s' % ref)
            info = ('Other', ref, '(no description)', '(no description)')
        names = dict(pin_names.get(ref, {}))
        names.update(PIN_NAMES.get(ref, {}))
        pin_list = []
        for num in sorted(pins, key=lambda s: (len(s), s)):
            pn = names.get(num, '')
            pin_list.append([num, '' if pn in ('~', num) else pn, net_ids[pins[num]]])
        parts[ref] = {
            'ref': ref, 'side': side, 'group': info[0], 'name': info[1], 'what': info[2], 'why': info[3],
            'value': DISPLAY_VALUE.get(ref, props.get('Value', '')), 'lcsc': props.get('LCSC', ''),
            'pins': pin_list, 'box': [round(x0, 3), round(y0, 3), round(cw, 3), round(ch, 3)],
        }

    net_list = [None] * len(net_ids)
    for n, i in net_ids.items():
        desc = NETS.get(n)
        if desc is None:
            if n.startswith('unconnected'):
                desc = UNUSED_NET
            else:
                missing.append('net %s' % n)
                desc = '(no description)'
        on = sorted({(r, pin[0]) for r, pdat in parts.items() for pin in pdat['pins'] if pin[2] == i},
                    key=lambda x: (re.sub(r'\d', '', x[0]), int(re.sub(r'\D', '', x[0]) or 0), x[1]))
        net_list[i] = {'name': n, 'desc': desc, 'parts': [list(x) for x in on],
                       'len': round(trk_len.get(n, 0), 1),
                       'layers': [l for l in CU if l in trk_layers.get(n, set())]}
    stale = [r for r in PARTS if r not in parts] + [n for n in NETS if n not in net_ids]
    groups = [g for g in GROUPS if any(p['group'] == g for p in parts.values())]
    groups += sorted({p['group'] for p in parts.values()} - set(groups))

    svg = ['<svg id="map" xmlns="http://www.w3.org/2000/svg" viewBox="%s %s %s %s" class="v-top">' % (
        r3(bx0 - 1), r3(by0 - 1), r3(bx1 - bx0 + 2), r3(by1 - by0 + 2))]
    svg.append('<path class="board" d="%s"/>' % board_fill(bx0, by0, bx1, by1, edge))
    for L, cls in (('In1.Cu', 'l-in1 inner'), ('In2.Cu', 'l-in2 inner'), ('B.Cu', 'l-b'), ('F.Cu', 'l-f')):
        svg.append('<g class="%s"><g class="zones">%s</g>%s</g>' % (cls, ''.join(zones[L]), ''.join(by_layer[L])))
    svg.append('<g class="vias">%s</g>' % ''.join(vias))
    svg.append('<g class="parts-b">%s</g>' % ''.join(fp_svg['B']))
    svg.append('<g class="parts-f">%s</g>' % ''.join(fp_svg['F']))
    svg.append('<path class="edge" d="%s"/>' % ''.join(edge))
    svg.append('</svg>')
    data = {'parts': parts, 'nets': net_list, 'groups': groups,
            'board': [bx0, by0, bx1, by1]}
    return ''.join(svg), data, missing, stale


def board_fill(x0, y0, x1, y1, edge):
    """The outline as one closed path (a rounded rectangle here: radius from the corner arcs)."""
    radii = [float(m) for m in re.findall(r'A([\d.]+) ', ''.join(edge))]
    r = radii[0] if radii else 0
    return ('M%s %sH%sA%s %s 0 0 1 %s %sV%sA%s %s 0 0 1 %s %sH%sA%s %s 0 0 1 %s %sV%sA%s %s 0 0 1 %s %sZ' % tuple(
        r3(v) for v in (x0 + r, y0, x1 - r, r, r, x1, y0 + r, y1 - r, r, r, x1 - r, y1, x0 + r, r, r, x0, y1 - r,
                        y0 + r, r, r, x0 + r, y0)))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('-o', '--out', default=DEFAULT_OUT)
    ap.add_argument('--no-3d', action='store_true', help='leave out the 3D tab (smaller page)')
    a = ap.parse_args()
    svg, data, missing, stale = build()
    for m in missing:
        print('WARNING: no description for %s (add it to descriptions.py)' % m)
    for s in stale:
        print('note: descriptions.py has %s, which is not on the board' % s)
    glb = '' if a.no_3d else b64(compact_glb(GLB))
    page = PAGE.replace('/*TOKENS*/', css_tokens()).replace('/*BASE*/', BASE_CSS).replace('/*THEME*/', THEME_JS) \
        .replace('<!--SVG-->', svg).replace('<!--THREE-->', '' if a.no_3d else THREE) \
        .replace('__DATA__', json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')) \
        .replace('__GLB__', glb)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, 'w', encoding='utf-8') as fh:
        fh.write(page)
    size = len(page.encode())
    print('%s: %.2f MB, %d parts, %d nets' % (a.out, size / 1e6, len(data['parts']), len(data['nets'])))
    if size > 15e6:
        sys.exit('ERROR: over 15 MB')
    if missing:
        sys.exit(1)


PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<title>String Light Driver PCB Explorer</title>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<style>
/*TOKENS*/
/*BASE*/
.wrap{max-width:1400px}
.bar{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:12px 0 10px}
.seg{display:inline-flex;border:1px solid var(--line);border-radius:9px;overflow:hidden}
.seg .tbtn{border:0;border-radius:0}
.seg .tbtn+.tbtn{border-left:1px solid var(--line)}
.chk{display:inline-flex;gap:6px;align-items:center;font-size:.85rem;color:var(--ink)}
.spacer{flex:1}
.main{display:grid;grid-template-columns:minmax(0,1fr) 360px;gap:14px;align-items:start}
@media (max-width:900px){.main{grid-template-columns:minmax(0,1fr)}}
.view{position:relative;border:1px solid var(--line);border-radius:12px;overflow:hidden;background:var(--canvas)}
#map{display:block;width:100%;height:min(64vh,560px);min-height:260px;touch-action:none;cursor:grab;user-select:none;-webkit-user-select:none}
#map.drag{cursor:grabbing}
#three{display:none;width:100%;height:min(64vh,560px);min-height:260px;touch-action:none}
.view.t3 #map{display:none}.view.t3 #three{display:block}
.view .zoom{position:absolute;right:8px;top:8px;display:flex;flex-direction:column;gap:6px}
.view .zoom .tbtn{width:34px;padding:.25rem 0}
.view.t3 .zoom{display:none}
.view .chip{position:absolute;left:8px;top:8px;max-width:calc(100% - 60px);background:var(--panel);border:1px solid var(--line);border-radius:999px;padding:.2rem .7rem;font-size:.82rem;display:none;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.view .chip.on{display:block}
.view .hint{position:absolute;left:10px;bottom:6px;font-size:.74rem;color:var(--muted);pointer-events:none}
.legend{display:flex;flex-wrap:wrap;gap:10px;font-size:.78rem;color:var(--muted);margin-top:8px}
.legend i{display:inline-block;width:10px;height:10px;border-radius:3px;margin-right:4px;vertical-align:-1px}
/* svg */
#map .board{fill:var(--board)}
#map .edge{fill:none;stroke:var(--edge);stroke-width:.12}
#map line.cu{stroke-linecap:round}
#map .l-f line{stroke:var(--f-cu)} #map .l-f .zone{fill:var(--f-cu)}
#map .l-b line{stroke:var(--b-cu)} #map .l-b .zone{fill:var(--b-cu)}
#map .l-in1 line{stroke:var(--in1-cu)} #map .l-in1 .zone{fill:var(--in1-cu)}
#map .l-in2 line{stroke:var(--in2-cu)} #map .l-in2 .zone{fill:var(--in2-cu)}
#map .zone{opacity:.13;pointer-events:none}
#map .via{fill:#9aa3ab}
#map .hole{fill:#0c0f12;pointer-events:none}
#map .pad{fill:var(--pad)}
#map .parts-b .pad{fill:#7da0c9}
#map .crt{fill:none;stroke:var(--crtyd);stroke-width:.06;opacity:.7;pointer-events:none}
#map .hit{fill:transparent;cursor:pointer}
#map .ref{fill:var(--reftext);font-family:ui-monospace,Menlo,Consolas,monospace;font-weight:600;text-anchor:middle;dominant-baseline:central;pointer-events:none;paint-order:stroke;stroke:#000;stroke-opacity:.55;stroke-width:.08}
#map line.cu,#map .via{cursor:pointer}
/* views */
#map .inner{display:none}
#map.inner-on .inner{display:inline}
#map.v-top .l-b,#map.v-top .parts-b{display:none}
#map.v-bottom .l-f,#map.v-bottom .parts-f{display:none}
#map.v-all .l-b{opacity:.55}
#map.v-all .parts-b .ref{display:none}
#map.v-bottom .l-b,#map.v-bottom .parts-b{opacity:1}
/* highlight */
#map.hl .cu{opacity:.16}
#map.hl .zone{opacity:.05}
#map.hl .cu.on{opacity:1}
#map.hl line.cu.on{stroke:var(--hl)}
#map.hl .pad.on,#map.hl .via.on{fill:var(--hl)}
#map.hl .zone.on{fill:var(--hl);opacity:.45}
#map .fp.sel .crt{stroke:var(--hl2);stroke-width:.2;opacity:1}
#map .fp.sel .hit{fill:var(--hl2);fill-opacity:.18}
#map.hl .fp.sel .pad{opacity:1}
#map.hl .ref{opacity:.55}
#map.hl .fp.sel .ref,#map.hl .fp.lit .ref{opacity:1}
#map .fp.lit .crt{stroke:var(--hl);stroke-width:.12;opacity:.9}
/* panel */
.side{display:flex;flex-direction:column;gap:14px;min-width:0}
.card{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:12px 14px;min-width:0}
.card h3{margin:0 0 .15rem;font-size:1.05rem;overflow-wrap:anywhere}
.card .sub{color:var(--muted);font-size:.85rem;margin-bottom:.5rem;overflow-wrap:anywhere}
.card dl{margin:.4rem 0 0;display:grid;grid-template-columns:auto minmax(0,1fr);gap:.25rem .7rem;font-size:.88rem}
.card dt{color:var(--muted)} .card dd{margin:0;overflow-wrap:anywhere}
.card p{margin:.45rem 0;font-size:.9rem}
.card .lbl{font-size:.72rem;text-transform:uppercase;letter-spacing:.06em;color:var(--muted);margin-top:.7rem}
.card a{color:var(--accent)}
.note{background:var(--tint);border-radius:10px;padding:.45rem .65rem;font-size:.82rem;margin-top:.6rem;display:flex;gap:8px;align-items:baseline}
.note::before{content:"";flex:none;width:8px;height:8px;border-radius:50%;background:var(--accent);transform:translateY(-1px)}
table.pins{width:100%;border-collapse:collapse;font-size:.85rem;margin-top:.3rem}
table.pins td{padding:.22rem .3rem;border-top:1px solid var(--line);vertical-align:top;overflow-wrap:anywhere}
table.pins td:first-child{color:var(--muted);width:2.6em}
.lnk{font:inherit;background:none;border:0;padding:0;color:var(--accent);cursor:pointer;text-align:left;font-family:ui-monospace,Menlo,Consolas,monospace;font-size:.84rem}
.lnk:hover{text-decoration:underline}
.chips{display:flex;flex-wrap:wrap;gap:6px;margin-top:.35rem}
.chips .lnk{background:var(--tint);border-radius:999px;padding:.15rem .55rem}
.list input{width:100%;font:inherit;font-size:.9rem;padding:.42rem .6rem;border-radius:8px;border:1px solid var(--line);background:var(--bg);color:var(--ink)}
.list .grp{font-size:.72rem;text-transform:uppercase;letter-spacing:.06em;color:var(--muted);margin:.8rem 0 .2rem}
.list ul{list-style:none;margin:0;padding:0}
.list li button{display:flex;gap:.6rem;width:100%;text-align:left;font:inherit;font-size:.86rem;background:none;border:0;border-radius:7px;padding:.28rem .4rem;color:var(--ink);cursor:pointer}
.list li button:hover{background:var(--tint)}
.list li button.on{background:var(--accent);color:var(--accent-ink)}
.list li b{font-family:ui-monospace,Menlo,Consolas,monospace;min-width:3.1em;font-weight:600}
.list li span{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.list .scroll{max-height:440px;overflow:auto;margin-top:.4rem}
@media (max-width:900px){.list .scroll{max-height:none}}
</style>
</head>
<body>
<div class="wrap">
<header class="top">
 <div>
  <h1>String Light Driver PCB Explorer</h1>
  <div class="meta">v0.4 · 60 x 24 mm · 4 layers · not built</div>
  <p>Click a part to see what it is, why it's here and what it connects to; click a track or a net to follow it.</p>
 </div>
 <button class="tbtn" id="theme" type="button" title="Switch light / dark">Theme</button>
</header>
<div class="bar">
 <div class="seg" role="group" aria-label="Side"><button class="tbtn" data-v="top" aria-pressed="true">Top</button><button class="tbtn" data-v="bottom" aria-pressed="false">Bottom</button><button class="tbtn" data-v="all" aria-pressed="false">All</button></div>
 <label class="chk"><input type="checkbox" id="inner"> Inner layers</label>
 <span class="spacer"></span>
 <div class="seg" role="group" aria-label="View"><button class="tbtn" data-t="2d" aria-pressed="true">2D board</button><button class="tbtn" data-t="3d" aria-pressed="false" id="t3btn">3D</button></div>
</div>
<div class="main">
 <div>
  <div class="view" id="view">
<!--SVG-->
   <div id="three"></div>
   <div class="zoom"><button class="tbtn" id="zin" title="Zoom in">+</button><button class="tbtn" id="zout" title="Zoom out">−</button><button class="tbtn" id="zfit" title="Fit">⤢</button></div>
   <div class="chip" id="chip"></div>
   <div class="hint" id="hint">Drag to pan · scroll or pinch to zoom · bottom side shown as seen from the top</div>
  </div>
  <div class="legend"><span><i style="background:var(--f-cu)"></i>Top copper (L1)</span><span><i style="background:var(--in1-cu)"></i>L2 GND plane</span><span><i style="background:var(--in2-cu)"></i>L3 VM / boost islands + GPIO</span><span><i style="background:var(--b-cu)"></i>Bottom copper (L4)</span><span><i style="background:var(--pad)"></i>Pads</span><span><i style="background:var(--hl)"></i>Highlighted net</span></div>
 </div>
 <div class="side">
  <div class="card" id="info"><h3>Nothing selected</h3><p>Pick a part on the board or in the list below, or click a track to follow its net.</p></div>
  <div class="card list"><input id="q" type="search" placeholder="Search parts and nets (e.g. U2, boost, VM)" aria-label="Search"><div class="scroll" id="list"></div></div>
 </div>
</div>
<footer style="margin-top:1.4rem;color:var(--muted);font-size:.8rem">Drawn from the KiCad board of record (string-light-driver.silk.kicad_pcb) by <code>hardware/tools/viewer/gen_explorer.py</code>. Descriptions: DESIGN.md, SPEC.md, EE-REVIEW-v0.4.md.</footer>
</div>
<!--THREE-->
<script>
/*THEME*/
(function(){
var D=__DATA__;
var svg=document.getElementById('map'),view=document.getElementById('view'),info=document.getElementById('info'),
    chip=document.getElementById('chip'),listEl=document.getElementById('list'),q=document.getElementById('q');
function esc(s){return String(s).replace(/[&<>"]/g,function(c){return{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c];});}
var netIdx={};D.nets.forEach(function(n,i){netIdx[n.name]=i;});
var GND=netIdx['GND'];
/* ---------- pan / zoom ---------- */
var b=D.board,home={x:b[0]-1,y:b[1]-1,w:b[2]-b[0]+2,h:b[3]-b[1]+2},vb=Object.assign({},home);
function apply(){svg.setAttribute('viewBox',vb.x+' '+vb.y+' '+vb.w+' '+vb.h);}
function fitHome(){vb=Object.assign({},home);apply();}
function toSvg(cx,cy){var r=svg.getBoundingClientRect(),s=Math.max(vb.w/r.width,vb.h/r.height);
  var ox=(r.width*s-vb.w)/2,oy=(r.height*s-vb.h)/2;return{x:vb.x-ox+(cx-r.left)*s,y:vb.y-oy+(cy-r.top)*s,s:s};}
function zoomAt(f,cx,cy){var p=toSvg(cx,cy);var nw=Math.min(Math.max(vb.w*f,2),home.w*3),k=nw/vb.w;
  vb.x=p.x-(p.x-vb.x)*k;vb.y=p.y-(p.y-vb.y)*k;vb.w*=k;vb.h*=k;apply();}
svg.addEventListener('wheel',function(e){e.preventDefault();zoomAt(Math.pow(1.0015,e.deltaY),e.clientX,e.clientY);},{passive:false});
var ptrs={},down=null,moved=false,pinch=null;
svg.addEventListener('pointerdown',function(e){ptrs[e.pointerId]={x:e.clientX,y:e.clientY};
  if(Object.keys(ptrs).length===1){down={x:e.clientX,y:e.clientY,t:e.target,vx:vb.x,vy:vb.y};moved=false;}
  else{var a=Object.values(ptrs);pinch={d:Math.hypot(a[0].x-a[1].x,a[0].y-a[1].y)};moved=true;}
  svg.setPointerCapture(e.pointerId);});
svg.addEventListener('pointermove',function(e){if(!ptrs[e.pointerId])return;ptrs[e.pointerId]={x:e.clientX,y:e.clientY};
  var a=Object.values(ptrs);
  if(a.length>=2&&pinch){var d=Math.hypot(a[0].x-a[1].x,a[0].y-a[1].y);if(d>0){zoomAt(pinch.d/d,(a[0].x+a[1].x)/2,(a[0].y+a[1].y)/2);pinch.d=d;}return;}
  if(!down)return;var dx=e.clientX-down.x,dy=e.clientY-down.y;
  if(!moved&&Math.hypot(dx,dy)<5)return;moved=true;svg.classList.add('drag');
  var s=toSvg(0,0).s;vb.x=down.vx-dx*s;vb.y=down.vy-dy*s;apply();});
function up(e){var wasClick=down&&!moved&&Object.keys(ptrs).length===1;var tgt=down&&down.t;
  delete ptrs[e.pointerId];if(Object.keys(ptrs).length<2)pinch=null;
  if(!Object.keys(ptrs).length){down=null;svg.classList.remove('drag');}
  if(wasClick&&e.type==='pointerup')hit(tgt);}
svg.addEventListener('pointerup',up);svg.addEventListener('pointercancel',up);
document.getElementById('zin').onclick=function(){var r=svg.getBoundingClientRect();zoomAt(1/1.4,r.left+r.width/2,r.top+r.height/2);};
document.getElementById('zout').onclick=function(){var r=svg.getBoundingClientRect();zoomAt(1.4,r.left+r.width/2,r.top+r.height/2);};
document.getElementById('zfit').onclick=fitHome;
function hit(t){if(!t||!t.closest)return clear();
  var fp=t.closest('.fp');if(fp)return selectPart(fp.dataset.ref);
  var m=(t.getAttribute('class')||'').match(/\bn(\d+)\b/);if(m)return selectNet(+m[1]);clear();}
/* ---------- side / layer toggles ---------- */
var side='top';
document.querySelectorAll('[data-v]').forEach(function(btn){btn.onclick=function(){setSide(btn.dataset.v);};});
function setSide(v){side=v;svg.classList.remove('v-top','v-bottom','v-all');svg.classList.add('v-'+v);
  document.querySelectorAll('[data-v]').forEach(function(x){x.setAttribute('aria-pressed',x.dataset.v===v);});}
document.getElementById('inner').onchange=function(){svg.classList.toggle('inner-on',this.checked);};
/* ---------- selection ---------- */
var cur=null;
function lightNets(ids){svg.querySelectorAll('.cu.on').forEach(function(e){e.classList.remove('on');});
  svg.querySelectorAll('.fp.lit').forEach(function(e){e.classList.remove('lit');});
  ids.forEach(function(i){svg.querySelectorAll('.n'+i).forEach(function(e){e.classList.add('on');});});
  svg.classList.toggle('hl',ids.length>0||!!cur);}
function clearSel(){svg.querySelectorAll('.fp.sel').forEach(function(e){e.classList.remove('sel');});}
function clear(){cur=null;clearSel();lightNets([]);svg.classList.remove('hl');chip.classList.remove('on');
  info.innerHTML='<h3>Nothing selected</h3><p>Pick a part on the board or in the list, or click a track to follow its net.</p>';
  markList();setHash('');sel3d(null);}
function partSide(p){return p.side==='B'?'bottom':'top';}
function selectPart(ref){var p=D.parts[ref];if(!p)return;cur={part:ref};clearSel();
  var g=svg.querySelector('.fp[data-ref="'+ref+'"]');if(g)g.classList.add('sel');
  if(side!=='all'&&partSide(p)!==side)setSide(partSide(p));
  var ids=[];p.pins.forEach(function(x){if(x[2]!==GND&&ids.indexOf(x[2])<0)ids.push(x[2]);});lightNets(ids);
  chip.textContent=ref+' · '+p.name;chip.classList.add('on');
  var hasG=p.pins.some(function(x){return x[2]===GND;});
  var rows=p.pins.map(function(x){var n=D.nets[x[2]];return '<tr><td>'+esc(x[0])+'</td><td>'+(x[1]?esc(x[1]):'<span style="color:var(--muted)">pin '+esc(x[0])+'</span>')+'</td><td><button class="lnk" data-net="'+x[2]+'">'+esc(n.name.startsWith('unconnected')?'(unused)':n.name)+'</button></td></tr>';}).join('');
  info.innerHTML='<h3>'+esc(ref)+' · '+esc(p.name)+'</h3><div class="sub">'+esc(p.group)+' · '+(p.side==='B'?'bottom side':'top side')+'</div>'+
   '<dl><dt>Value</dt><dd>'+esc(p.value)+'</dd><dt>LCSC</dt><dd>'+(p.lcsc?'<a href="https://www.lcsc.com/product-detail/'+esc(p.lcsc)+'.html" target="_blank" rel="noopener">'+esc(p.lcsc)+'</a>':(ref==='MOD1'?'not at JLC (consigned / hand-soldered)':'none (not a placed part)'))+'</dd></dl>'+
   '<div class="lbl">What it is</div><p>'+esc(p.what)+'</p><div class="lbl">Why it\'s here</div><p>'+esc(p.why)+'</p>'+
   (p.pins.length?'<div class="lbl">Pins → nets</div><table class="pins">'+rows+'</table>':'')+
   (hasG?'<div class="note">GND is left out of the highlight (it is everywhere); click it to show it.</div>':'');
  markList();setHash('part='+ref);sel3d(ref);}
function selectNet(i){var n=D.nets[i];if(!n)return;cur={net:i};clearSel();lightNets([i]);
  n.parts.forEach(function(x){var g=svg.querySelector('.fp[data-ref="'+x[0]+'"]');if(g)g.classList.add('lit');});
  chip.textContent='Net '+n.name;chip.classList.add('on');
  var names={F:'top',B:'bottom'};
  var parts=n.parts.map(function(x){var p=D.parts[x[0]];var pin=p&&p.pins.filter(function(y){return y[0]===x[1];})[0];
    return '<button class="lnk" data-ref="'+esc(x[0])+'">'+esc(x[0])+(p&&p.pins.length>2?'.'+esc(pin&&pin[1]?pin[1]:x[1]):'')+'</button>';}).join('');
  info.innerHTML='<h3>Net '+esc(n.name)+'</h3><div class="sub">'+n.parts.length+' pads'+(n.len?' · '+n.len+' mm of track':'')+(n.layers.length?' · '+n.layers.join(', '):'')+'</div>'+
   '<p>'+esc(n.desc)+'</p><div class="lbl">Parts on this net</div><div class="chips">'+parts+'</div>';
  markList();setHash('net='+n.name);sel3d(null);}
info.addEventListener('click',function(e){var t=e.target.closest('.lnk');if(!t)return;
  if(t.dataset.net)selectNet(+t.dataset.net);else if(t.dataset.ref)selectPart(t.dataset.ref);});
/* ---------- list + search ---------- */
function buildList(){var s=q.value.trim().toLowerCase(),h='';
  D.groups.forEach(function(g){var items=Object.values(D.parts).filter(function(p){return p.group===g&&(!s||(p.ref+' '+p.name+' '+p.value+' '+p.what+' '+p.lcsc).toLowerCase().indexOf(s)>=0);})
    .sort(function(a,b){return a.ref.localeCompare(b.ref,undefined,{numeric:true});});
    if(!items.length)return;h+='<div class="grp">'+esc(g)+'</div><ul>'+items.map(function(p){return '<li><button data-ref="'+esc(p.ref)+'"><b>'+esc(p.ref)+'</b><span>'+esc(p.name)+'</span></button></li>';}).join('')+'</ul>';});
  var nets=D.nets.map(function(n,i){return [n,i];}).filter(function(x){return !x[0].name.startsWith('unconnected')&&(s?(x[0].name+' '+x[0].desc).toLowerCase().indexOf(s)>=0:false);});
  if(nets.length)h+='<div class="grp">Nets</div><ul>'+nets.map(function(x){return '<li><button data-net="'+x[1]+'"><b>'+esc(x[0].name)+'</b><span>'+esc(x[0].desc)+'</span></button></li>';}).join('')+'</ul>';
  listEl.innerHTML=h||'<p style="color:var(--muted);font-size:.88rem">Nothing matches.</p>';markList();}
function markList(){listEl.querySelectorAll('button').forEach(function(x){x.classList.toggle('on',!!cur&&((cur.part&&x.dataset.ref===cur.part)||(cur.net!==undefined&&x.dataset.net==String(cur.net))));});}
listEl.addEventListener('click',function(e){var t=e.target.closest('button');if(!t)return;if(t.dataset.ref)selectPart(t.dataset.ref);else selectNet(+t.dataset.net);});
q.addEventListener('input',buildList);buildList();
/* ---------- hash deep links (#part=U2, #net=VM) ---------- */
function setHash(h){try{history.replaceState(null,'',h?'#'+h:location.pathname+location.search);}catch(e){}}
function fromHash(){var m=location.hash.match(/^#(part|net)=(.+)$/);if(!m)return;var v=decodeURIComponent(m[2]);
  if(m[1]==='part')selectPart(v);else if(v in netIdx)selectNet(netIdx[v]);}
window.addEventListener('hashchange',fromHash);fromHash();
/* ---------- 3D tab ---------- */
var t3=null;
document.querySelectorAll('[data-t]').forEach(function(btn){btn.onclick=function(){var is3=btn.dataset.t==='3d';
  view.classList.toggle('t3',is3);document.querySelectorAll('[data-t]').forEach(function(x){x.setAttribute('aria-pressed',x===btn);});
  document.getElementById('hint').textContent=is3?'Drag to rotate · right-drag to pan · click a part to select it':'Drag to pan · scroll or pinch to zoom · bottom side shown as seen from the top';
  if(is3)init3d();};});
var GLB='__GLB__';
if(!GLB||!window.THREE){document.getElementById('t3btn').style.display='none';}
function init3d(){if(t3||!GLB||!window.THREE)return;var el=document.getElementById('three');
  var r=new THREE.WebGLRenderer({antialias:true,alpha:true});r.setPixelRatio(Math.min(devicePixelRatio||1,2));r.outputEncoding=THREE.sRGBEncoding;el.appendChild(r.domElement);
  var sc=new THREE.Scene(),cam=new THREE.PerspectiveCamera(35,1,0.0005,10);cam.up.set(0,1,0);
  var ctl=new THREE.OrbitControls(cam,r.domElement);ctl.enableDamping=true;ctl.screenSpacePanning=true;
  sc.add(new THREE.HemisphereLight(0xffffff,0x445566,0.9));var dl=new THREE.DirectionalLight(0xffffff,0.85);dl.position.set(.3,1,.5);sc.add(dl);
  var dl2=new THREE.DirectionalLight(0xffffff,0.35);dl2.position.set(-.4,-.6,-.3);sc.add(dl2);
  t3={r:r,sc:sc,cam:cam,ctl:ctl,el:el,byRef:{}};
  function size(){var w=el.clientWidth,h=el.clientHeight;if(!w||!h)return;r.setSize(w,h,false);cam.aspect=w/h;cam.updateProjectionMatrix();}
  var bin=atob(GLB),u=new Uint8Array(bin.length);for(var i=0;i<bin.length;i++)u[i]=bin.charCodeAt(i);
  new THREE.GLTFLoader().parse(u.buffer,'',function(g){sc.add(g.scene);
    g.scene.traverse(function(o){if(o.name&&D.parts[o.name])t3.byRef[o.name]=o;
      if(o.isMesh){o.material=o.material.clone();}});
    size();var bx=new THREE.Box3().setFromObject(g.scene),c=bx.getCenter(new THREE.Vector3()),s=bx.getSize(new THREE.Vector3());
    var fov=cam.fov*Math.PI/180,half=Math.max(s.x/2/cam.aspect,s.z/2+s.y),d=half/Math.tan(fov/2)*1.18+s.y;
    cam.position.set(c.x,c.y+d*.82,c.z+d*.57);cam.near=d/100;cam.far=d*10;cam.updateProjectionMatrix();ctl.target.copy(c);ctl.update();
    if(cur&&cur.part)sel3d(cur.part);
  },function(e){el.textContent='Could not load the 3D model: '+e;});
  new ResizeObserver(size).observe(el);
  var rc=new THREE.Raycaster(),dn=null;
  r.domElement.addEventListener('pointerdown',function(e){dn={x:e.clientX,y:e.clientY};});
  r.domElement.addEventListener('pointerup',function(e){if(!dn||Math.hypot(e.clientX-dn.x,e.clientY-dn.y)>5)return;dn=null;
    var b=r.domElement.getBoundingClientRect();rc.setFromCamera({x:(e.clientX-b.left)/b.width*2-1,y:-(e.clientY-b.top)/b.height*2+1},cam);
    var hits=rc.intersectObjects(sc.children,true);
    for(var k=0;k<hits.length;k++){var o=hits[k].object;while(o&&!(o.name&&D.parts[o.name]))o=o.parent;if(o){selectPart(o.name);return;}}
    clear();});
  (function loop(){requestAnimationFrame(loop);if(!view.classList.contains('t3'))return;ctl.update();r.render(sc,cam);})();}
var lit3=null;
function sel3d(ref){if(!t3)return;function paint(o,on){o.traverse(function(m){if(m.isMesh&&m.material.emissive)m.material.emissive.setHex(on?0x7a3500:0);});}
  if(lit3)paint(lit3,false);lit3=ref&&t3.byRef[ref]||null;if(lit3)paint(lit3,true);}
window.slv={selectPart:selectPart,selectNet:function(n){return selectNet(typeof n==='number'?n:netIdx[n]);},data:D};
})();
</script>
</body>
</html>
"""

if __name__ == '__main__':
    main()
