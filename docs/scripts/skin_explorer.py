#!/usr/bin/env python3
"""Re-skins docs/public/pcb-explorer/index.html to match the site (board-black, Geist, one amber accent, the site's
light/dark setting) and drops its Google Fonts links. Idempotent: run it after regenerating the explorer."""
import os, re
P = os.path.join(os.path.dirname(__file__), '..', 'public', 'pcb-explorer', 'index.html')
s = open(P).read()
s = re.sub(r'<link rel="preconnect" href="https://fonts\.googleapis\.com"[^>]*>\s*', '', s)
s = re.sub(r'<link rel="stylesheet" href="https://fonts\.googleapis\.com/[^>]*>\s*', '', s)
s = re.sub(r'<style id="site-theme">.*?</style>\s*<script id="site-theme-js">.*?</script>\s*', '', s, flags=re.S)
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
h1{font-weight:600;letter-spacing:-.02em}
</style>
<script id="site-theme-js">try{document.documentElement.dataset.theme=localStorage.getItem("fld-theme")||"dark"}catch(e){document.documentElement.dataset.theme="dark"}</script>
'''
i = s.index('</style>') + len('</style>')
s = s[:i] + '\n' + SKIN + s[i:]
open(P, 'w').write(s)
print('skinned', P)
