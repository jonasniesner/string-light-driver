#!/usr/bin/env python3
"""Build viewer.html: a self-contained page with the 3D board (renders/board.glb), the renders and the sim plots.

    python3 hardware/tools/viewer/gen_viewer.py [-o OUT.html]

Everything is inlined as base64 (no fetch); three.js r128 comes from cdn.jsdelivr.net. Also the shared helpers
(GLB compaction, CSS tokens, image encoding) for gen_explorer.py.
"""
import argparse
import base64
import io
import json
import os
import re
import struct
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
HW = os.path.normpath(os.path.join(HERE, '..', '..'))
RENDERS = os.path.join(HW, 'renders')
# The TPS61089 boost plot that SPEC.md section 7 describes is sim/plots/boost89.png (export.sh also copies it to
# renders/sim-boost.png); read it from the source so the page is right even before export.sh has run.
SIM_SOURCES = {'sim-boost': os.path.join(HW, 'sim', 'plots', 'boost89.png')}
DEFAULT_OUT = os.path.join(HW, 'review', 'board-3d-viewer.html')

THREE = ('<script src="https://cdn.jsdelivr.net/npm/three@0.128.0/build/three.min.js"></script>\n'
         '<script src="https://cdn.jsdelivr.net/npm/three@0.128.0/examples/js/loaders/GLTFLoader.js"></script>\n'
         '<script src="https://cdn.jsdelivr.net/npm/three@0.128.0/examples/js/controls/OrbitControls.js"></script>')

# Colour tokens: light on :root, dark via the OS setting unless forced light, or forced dark.
LIGHT = {'bg': '#f6f6f3', 'panel': '#ffffff', 'ink': '#1d1f21', 'muted': '#5f6368', 'line': '#dcdcd6',
         'accent': '#1a73e8', 'accent-ink': '#ffffff', 'canvas': '#e9ebee', 'hl': '#e8710a', 'hl2': '#1a73e8',
         'board': '#20262b', 'edge': '#9aa0a6', 'f-cu': '#c8443a', 'b-cu': '#3d7bd9', 'in1-cu': '#c2a23a',
         'in2-cu': '#3aa676', 'pad': '#d4a017', 'crtyd': '#c9ced3', 'reftext': '#eef1f4', 'tint': '#eef3fd'}
DARK = {'bg': '#121416', 'panel': '#1b1e21', 'ink': '#e8eaed', 'muted': '#9aa0a6', 'line': '#2e3236',
        'accent': '#8ab4f8', 'accent-ink': '#0b1a33', 'canvas': '#0c0e10', 'hl': '#ffa04d', 'hl2': '#8ab4f8',
        'board': '#161b1f', 'edge': '#7c848c', 'f-cu': '#d2584e', 'b-cu': '#5a93ea', 'in1-cu': '#c7a845',
        'in2-cu': '#4cb886', 'pad': '#dcae2c', 'crtyd': '#8d959c', 'reftext': '#eef1f4', 'tint': '#1c2738'}


def css_tokens():
    def block(d):
        return ''.join('--%s:%s;' % kv for kv in d.items())
    return (':root{%s color-scheme:light}\n'
            '@media (prefers-color-scheme: dark){:root:not([data-theme="light"]){%s color-scheme:dark}}\n'
            ':root[data-theme="dark"]{%s color-scheme:dark}\n') % (block(LIGHT), block(DARK), block(DARK))


BASE_CSS = """
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.45 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;overflow-x:hidden}
.wrap{max-width:1200px;margin:0 auto;padding:16px max(16px, env(safe-area-inset-right)) 32px max(16px, env(safe-area-inset-left))}
header h1{margin:0;font-size:1.45rem;letter-spacing:-.01em}
header .meta{color:var(--muted);margin:.15rem 0 .35rem;font-size:.92rem}
header p{margin:.2rem 0 0;max-width:70ch}
h2{font-size:1.05rem;margin:1.6rem 0 .6rem}
.tbtn{font:inherit;font-size:.85rem;background:var(--panel);color:var(--ink);border:1px solid var(--line);border-radius:8px;padding:.3rem .65rem;cursor:pointer}
.tbtn:hover{border-color:var(--accent)}
.tbtn[aria-pressed="true"]{background:var(--accent);color:var(--accent-ink);border-color:var(--accent)}
.top{display:flex;gap:12px;align-items:flex-start;justify-content:space-between}
img{max-width:100%;display:block}
"""

THEME_JS = """
(function(){var b=document.getElementById('theme');if(!b)return;
b.addEventListener('click',function(){var r=document.documentElement;
var dark=r.dataset.theme?r.dataset.theme==='dark':matchMedia('(prefers-color-scheme: dark)').matches;
r.dataset.theme=dark?'light':'dark';window.dispatchEvent(new Event('themechange'));});})();
"""


def b64(data):
    return base64.b64encode(data).decode('ascii')


def jpeg_uri(path, width=1400, quality=82):
    im = Image.open(path).convert('RGB')
    if im.width > width:
        im = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, 'JPEG', quality=quality, optimize=True, progressive=True)
    return 'data:image/jpeg;base64,' + b64(buf.getvalue()), im.size


def png_uri(path):
    im = Image.open(path)
    with open(path, 'rb') as f:
        return 'data:image/png;base64,' + b64(f.read()), im.size


def compact_glb(path):
    """KiCad's GLB has ~10 000 tiny primitives and a 4.5 MB JSON chunk. Merge every mesh's primitives per material
    (uint32 indices), drop unused accessors, and give materials an explicit metallicFactor 0 (glTF defaults to 1,
    which renders black without an environment map). Node names (= references) are kept."""
    raw = open(path, 'rb').read()
    jlen = struct.unpack('<I', raw[12:16])[0]
    j = json.loads(raw[20:20 + jlen])
    bin_off = 20 + jlen + 8
    binary = raw[bin_off:]
    dt = {5126: np.float32, 5125: np.uint32, 5123: np.uint16, 5121: np.uint8}
    ncomp = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}

    def acc(i):
        a = j['accessors'][i]
        bv = j['bufferViews'][a['bufferView']]
        off = bv.get('byteOffset', 0) + a.get('byteOffset', 0)
        n = ncomp[a['type']]
        arr = np.frombuffer(binary, dtype=dt[a['componentType']], count=a['count'] * n, offset=off)
        stride = bv.get('byteStride')
        if stride and stride != n * np.dtype(dt[a['componentType']]).itemsize:
            raise ValueError('interleaved buffers not supported')
        return arr.reshape(-1, n) if n > 1 else arr

    out_bin = bytearray()
    views, accs = [], []

    def add(arr, target, typ, ctype, minmax=False):
        while len(out_bin) % 4:
            out_bin.append(0)
        data = np.ascontiguousarray(arr).tobytes()
        views.append({'buffer': 0, 'byteOffset': len(out_bin), 'byteLength': len(data), 'target': target})
        out_bin.extend(data)
        a = {'bufferView': len(views) - 1, 'componentType': ctype, 'count': int(arr.shape[0]), 'type': typ}
        if minmax:
            a['min'] = [float(v) for v in arr.min(0)]
            a['max'] = [float(v) for v in arr.max(0)]
        accs.append(a)
        return len(accs) - 1

    meshes = []
    for m in j['meshes']:
        groups = {}
        for p in m['primitives']:
            if p.get('mode', 4) != 4:
                raise ValueError('non-triangle primitive')
            groups.setdefault(p.get('material'), []).append(p)
        prims = []
        for mat, ps in groups.items():
            pos, nor, idx, base = [], [], [], 0
            for p in ps:
                P = acc(p['attributes']['POSITION'])
                N = acc(p['attributes']['NORMAL']) if 'NORMAL' in p['attributes'] else np.zeros_like(P)
                I = acc(p['indices']).astype(np.uint32) if 'indices' in p else np.arange(len(P), dtype=np.uint32)
                pos.append(P); nor.append(N); idx.append(I + base); base += len(P)
            P = np.concatenate(pos).astype(np.float32)
            N = np.concatenate(nor).astype(np.float32)
            I = np.concatenate(idx)
            if base < 65536:
                ia = add(I.astype(np.uint16), 34963, 'SCALAR', 5123)
            else:
                ia = add(I, 34963, 'SCALAR', 5125)
            pa = add(P, 34962, 'VEC3', 5126, minmax=True)
            na = add(N, 34962, 'VEC3', 5126)
            prim = {'attributes': {'POSITION': pa, 'NORMAL': na}, 'indices': ia, 'mode': 4}
            if mat is not None:
                prim['material'] = mat
            prims.append(prim)
        meshes.append({'primitives': prims, **({'name': m['name']} if 'name' in m else {})})
    for mat in j.get('materials', []):
        pbr = mat.setdefault('pbrMetallicRoughness', {})
        pbr.setdefault('metallicFactor', 0.0)
        pbr.setdefault('roughnessFactor', 0.6)
    while len(out_bin) % 4:
        out_bin.append(0)
    nj = {'asset': {'version': '2.0', 'generator': 'string-light-driver gen_viewer.py (from KiCad GLB)'},
          'scene': j.get('scene', 0), 'scenes': j['scenes'], 'nodes': j['nodes'], 'meshes': meshes,
          'materials': j.get('materials', []), 'accessors': accs, 'bufferViews': views,
          'buffers': [{'byteLength': len(out_bin)}]}
    js = json.dumps(nj, separators=(',', ':')).encode()
    js += b' ' * (-len(js) % 4)
    total = 12 + 8 + len(js) + 8 + len(out_bin)
    glb = struct.pack('<4sII', b'glTF', 2, total) + struct.pack('<I4s', len(js), b'JSON') + js + \
        struct.pack('<I4s', len(out_bin), b'BIN\x00') + bytes(out_bin)
    return glb


def spec_caption_lines():
    """One-line captions for the sim plots, pulled from SPEC.md section 7 where possible."""
    spec = open(os.path.join(HW, 'SPEC.md'), encoding='utf-8').read()
    m = re.search(r'\*\*Boost \(TPS61089[^*]*\*\*: (SW3 OFF [^,]+, SW3 ON [^ ]+ [^ ]+)', spec)
    boost = m.group(1) if m else 'SW3 OFF ≈ 4.7 V, SW3 ON ≈ 6.3 V'
    m = re.search(r'typical 3xAA string \(([^)]*)\) draws (\d+ mA) at VM ([\d.]+ V) \(stock box:\s*([^)]*)\)', spec)
    stock = ('A typical 3xAA string (%s) draws %s at VM %s; the stock 3xAA box gives %s.' % m.groups()) if m else \
        'A typical 3xAA string on the board vs the stock 3xAA box.'
    m = re.search(r'A resistor-less string is chopped to (\d+ mA) average \((\d+ mA) without', spec)
    ilim = ('A resistor-less string is chopped to %s average by the shared 588 mA current limit (%s without it).'
            % m.groups()) if m else 'Current limit on a resistor-less string.'
    return {
        'sim-ovp': 'Battery hot-plug: every 1S cell passes, 2S packs (6.0-8.4 V) stay at 0.000 V on BAT_P, and '
                   'reversed cells are blocked, also with USB present.',
        'sim-hbridge-ilimit': ilim,
        'sim-boost': 'Boost output over 3.0-4.2 V in and 50-600 mA out: %s (Light voltage switch OFF / ON).'
                     % boost.replace('SW3 OFF ', 'OFF ').replace('SW3 ON ', 'ON '),
        'sim-stock-vs-board': stock,
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('-o', '--out', default=DEFAULT_OUT)
    a = ap.parse_args()

    glb = compact_glb(os.path.join(RENDERS, 'board.glb'))
    renders = [('board-top', 'Top side, with the XIAO module fitted'),
               ('board-top-noxiao', 'Top side without the XIAO: the pads it is soldered to'),
               ('board-bottom', 'Bottom side: wiring guide, settings, test pads and QR code')]
    caps = spec_caption_lines()
    sims = [('sim-ovp', 'Battery protection'), ('sim-boost', 'Boost output voltage'),
            ('sim-hbridge-ilimit', 'String current limit'), ('sim-stock-vs-board', 'Stock box vs this board')]

    figs = []
    for name, cap in renders:
        uri, (w, h) = jpeg_uri(os.path.join(RENDERS, name + '.png'))
        figs.append('<figure><img src="%s" width="%d" height="%d" alt="%s" loading="lazy"><figcaption>%s</figcaption>'
                    '</figure>' % (uri, w, h, cap, cap))
    sfigs = []
    for name, title in sims:
        uri, (w, h) = png_uri(SIM_SOURCES.get(name, os.path.join(RENDERS, name + '.png')))
        sfigs.append('<figure><img src="%s" width="%d" height="%d" alt="%s" loading="lazy"><figcaption><b>%s.</b> %s'
                     '</figcaption></figure>' % (uri, w, h, title, title, caps[name]))

    html = PAGE.replace('/*TOKENS*/', css_tokens()).replace('/*BASE*/', BASE_CSS) \
        .replace('<!--THREE-->', THREE).replace('<!--RENDERS-->', '\n'.join(figs)) \
        .replace('<!--SIMS-->', '\n'.join(sfigs)).replace('__GLB__', b64(glb)).replace('/*THEME*/', THEME_JS)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, 'w', encoding='utf-8') as f:
        f.write(html)
    size = len(html.encode())
    print('%s: %.2f MB (GLB %.2f MB compacted)' % (a.out, size / 1e6, len(glb) / 1e6))
    if size > 15e6:
        sys.exit('ERROR: over 15 MB')


PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<title>String Light Driver PCB</title>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<style>
/*TOKENS*/
/*BASE*/
#stage{position:relative;height:min(62vh,560px);min-height:300px;border-radius:12px;overflow:hidden;background:var(--canvas);border:1px solid var(--line);touch-action:none}
#stage canvas{display:block;width:100%;height:100%}
#stage .hint{position:absolute;left:10px;bottom:8px;font-size:.78rem;color:var(--muted);pointer-events:none}
#stage .tools{position:absolute;right:8px;top:8px;display:flex;gap:6px}
#stage .msg{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;color:var(--muted)}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,340px),1fr));gap:14px}
figure{margin:0;background:var(--panel);border:1px solid var(--line);border-radius:12px;overflow:hidden}
figure img{width:100%;height:auto;background:#fff}
figcaption{padding:.55rem .75rem .7rem;font-size:.88rem;color:var(--ink)}
footer{margin-top:1.6rem;color:var(--muted);font-size:.82rem}
footer a{color:var(--accent)}
</style>
</head>
<body>
<div class="wrap">
<header class="top">
 <div>
  <h1>String Light Driver PCB</h1>
  <div class="meta">v0.4 · 60 x 24 mm · 4 layers · not built</div>
  <p>Battery driver for LED fairy lights: one 3.7 V LiPo, a XIAO nRF54LM20A (Zigbee), a 4.7 / 6.3 V boost and two
  current-limited outputs.</p>
 </div>
 <button class="tbtn" id="theme" type="button" title="Switch light / dark">Theme</button>
</header>

<h2>3D model</h2>
<div id="stage"><div class="msg" id="msg">Loading 3D model…</div>
 <div class="tools"><button class="tbtn" id="fit" type="button">Reset view</button></div>
 <div class="hint">Drag to rotate · right-drag or two fingers to pan · scroll or pinch to zoom</div>
</div>

<h2>Renders</h2>
<div class="grid">
<!--RENDERS-->
</div>

<h2>Simulations</h2>
<div class="grid">
<!--SIMS-->
</div>
<footer>Generated from the KiCad board of record by <code>hardware/tools/viewer/gen_viewer.py</code>.
Simulations are ngspice runs with fitted behavioural models (hardware/sim/SIM.md).</footer>
</div>
<!--THREE-->
<script>
/*THEME*/
(function(){
var stage=document.getElementById('stage'),msg=document.getElementById('msg');
if(!window.THREE||!THREE.GLTFLoader||!THREE.OrbitControls){msg.textContent='3D needs cdn.jsdelivr.net (offline?)';return;}
function bytes(s){var b=atob(s),u=new Uint8Array(b.length);for(var i=0;i<b.length;i++)u[i]=b.charCodeAt(i);return u.buffer;}
var renderer=new THREE.WebGLRenderer({antialias:true,alpha:true});
renderer.setPixelRatio(Math.min(window.devicePixelRatio||1,2));
renderer.outputEncoding=THREE.sRGBEncoding;
stage.insertBefore(renderer.domElement,stage.firstChild);
var scene=new THREE.Scene();
var camera=new THREE.PerspectiveCamera(35,1,0.0005,10);
camera.up.set(0,1,0);                      // set before OrbitControls is created
var controls=new THREE.OrbitControls(camera,renderer.domElement);
controls.enableDamping=true;controls.dampingFactor=0.12;controls.screenSpacePanning=true;
scene.add(new THREE.HemisphereLight(0xffffff,0x445566,0.9));
var d1=new THREE.DirectionalLight(0xffffff,0.85);d1.position.set(0.3,1,0.5);scene.add(d1);
var d2=new THREE.DirectionalLight(0xffffff,0.35);d2.position.set(-0.4,-0.6,-0.3);scene.add(d2);
var box=null;
function fit(){
  if(!box)return;var c=box.getCenter(new THREE.Vector3()),s=box.getSize(new THREE.Vector3());
  var fov=camera.fov*Math.PI/180,asp=camera.aspect;
  var half=Math.max(s.x/2/asp,s.z/2+s.y),d=half/Math.tan(fov/2)*1.18+s.y;
  camera.position.set(c.x,c.y+d*0.82,c.z+d*0.57);camera.near=d/100;camera.far=d*10;camera.updateProjectionMatrix();
  controls.target.copy(c);controls.update();
}
function size(){var w=stage.clientWidth,h=stage.clientHeight;renderer.setSize(w,h,false);camera.aspect=w/h;camera.updateProjectionMatrix();}
new THREE.GLTFLoader().parse(bytes('__GLB__'),'',function(g){
  scene.add(g.scene);box=new THREE.Box3().setFromObject(g.scene);msg.remove();size();fit();
},function(e){msg.textContent='Could not load the model: '+e;});
document.getElementById('fit').addEventListener('click',fit);
new ResizeObserver(function(){size();}).observe(stage);
size();
(function loop(){requestAnimationFrame(loop);controls.update();renderer.render(scene,camera);})();
})();
</script>
</body>
</html>
"""

if __name__ == '__main__':
    main()
