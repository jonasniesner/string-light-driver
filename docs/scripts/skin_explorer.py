#!/usr/bin/env python3
"""Re-skins docs/public/pcb-explorer/index.html to match the site (board-black, Geist, one amber accent, the site's
light/dark setting) and drops its Google Fonts links. Idempotent: run it after regenerating the explorer."""
import os, re
P = os.path.join(os.path.dirname(__file__), '..', 'public', 'pcb-explorer', 'index.html')
s = open(P).read()
s = re.sub(r'<link rel="preconnect" href="https://fonts\.googleapis\.com"[^>]*>\s*', '', s)
s = re.sub(r'<link rel="stylesheet" href="https://fonts\.googleapis\.com/[^>]*>\s*', '', s)
s = re.sub(r'<style id="site-theme">.*?</style>\s*<script id="site-theme-js">.*?</script>\s*', '', s, flags=re.S)
s = re.sub(r'<nav id="site-bar"[^>]*>.*?</nav>\s*', '', s, flags=re.S)
SKIN = '''<style id="site-theme">
@font-face{font-family:"Geist";src:url("../fonts/geist.woff2") format("woff2");font-weight:100 900;font-display:swap}
@font-face{font-family:"Geist Mono";src:url("../fonts/geist-mono.woff2") format("woff2");font-weight:100 900;font-display:swap}
:root,:root[data-theme="light"]{
  --bg:#fafaf9; --panel:#ffffff; --ink:#111112; --muted:#69696d; --line:#e3e3e0; --accent:#c27a0e; --accent-ink:#fff;
  --chip:#f1f1ef; --warn:#c2412f; --warn-bg:#fbe6e1;
  --mask:#0e0e10; --mask-edge:#2c2c31; --silk:#f4f4f2; --sel:#f2a93b; --rats:#ff8a5c;
  --f-display:"Geist",system-ui,sans-serif; --f-body:"Geist",system-ui,sans-serif; --f-mono:"Geist Mono",ui-monospace,Menlo,monospace }
:root[data-theme="dark"]{
  --bg:#0b0b0c; --panel:#121213; --ink:#f2f1ee; --muted:#8b8a85; --line:#222225; --accent:#f2a93b; --accent-ink:#1a1205;
  --chip:#1a1a1c; --warn:#ef7b6b; --warn-bg:#3a1d18; color-scheme:dark }
@media (prefers-color-scheme: dark){:root:not([data-theme="light"]){
  --bg:#0b0b0c; --panel:#121213; --ink:#f2f1ee; --muted:#8b8a85; --line:#222225; --accent:#f2a93b; --accent-ink:#1a1205;
  --chip:#1a1a1c; --warn:#ef7b6b; --warn-bg:#3a1d18; color-scheme:dark }}
#site-bar{display:flex;align-items:center;justify-content:space-between;gap:16px;max-width:1280px;margin:0 auto 18px;padding:2px 0 14px;border-bottom:1px solid var(--line);font:400 14px/1.2 var(--f-body)}
#site-bar a{color:var(--muted);text-decoration:none} #site-bar a:hover{color:var(--ink)}
#site-bar .wm{font-family:"Greybeard",var(--f-mono);font-size:19px;color:var(--ink);-webkit-font-smoothing:none}
@font-face{font-family:"Greybeard";src:url("../fonts/Greybeard-11px.ttf") format("truetype");font-display:swap}
h1{font-weight:600;letter-spacing:-.02em}
</style>
<script id="site-theme-js">try{var t=localStorage.getItem("fld-theme");if(t==="light"||t==="dark")document.documentElement.dataset.theme=t}catch(e){}</script>
'''
s = re.sub(r'^<meta charset="utf-8">\n', '', s)
s = '<meta charset="utf-8">\n' + s
BAR = '<nav id="site-bar" aria-label="Site"><a class="wm" href="../">String Light Driver</a><span><a href="../hardware/">Hardware docs</a> &nbsp;·&nbsp; <a href="../hardware/schematic-pcb/">Schematic &amp; PCB</a></span></nav>\n'
j = s.index('<div class="wrap">')
s = s[:j] + BAR + s[j:]
i = s.index('</style>') + len('</style>')
s = s[:i] + '\n' + SKIN + s[i:]
open(P, 'w').write(s)
print('skinned', P)
