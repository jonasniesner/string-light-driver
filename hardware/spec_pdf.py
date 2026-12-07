#!/usr/bin/env python3
"""SPEC.md -> SPEC.pdf (self-contained: images embedded). Needs python3-markdown and chromium.
    python3 spec_pdf.py"""
import base64, os, re, subprocess, tempfile
import markdown

HERE = os.path.dirname(os.path.abspath(__file__))
md = open(os.path.join(HERE, 'SPEC.md')).read()
md = re.sub(r'(?m)^  - ', '    - ', md)          # python-markdown wants 4-space nested lists
body = markdown.markdown(md, extensions=['tables', 'fenced_code'])


def embed(m):
    path = os.path.join(HERE, m.group(1))
    if not os.path.exists(path):
        return m.group(0)
    return 'src="data:image/png;base64,%s"' % base64.b64encode(open(path, 'rb').read()).decode()


body = re.sub(r'src="([^"]+\.png)"', embed, body)
REPO = 'https://github.com/mrdarrengriffin/string-light-driver/blob/main/hardware/'


def absolute(m):     # relative links -> the file on GitHub (a PDF has no repo next to it)
    href = m.group(1)
    if re.match(r'^(https?:|mailto:|#|data:)', href):
        return m.group(0)
    path, _, frag = href.partition('#')
    return 'href="%s%s"' % (REPO + os.path.normpath(path).replace(os.sep, '/'), '#' + frag if frag else '')


body = re.sub(r'href="([^"]+)"', absolute, body)
css = """
@page { size: A4; margin: 14mm 13mm; }
body { font-family: 'DejaVu Sans', Arial, sans-serif; font-size: 9.6pt; line-height: 1.38; color: #1d1d1f; }
h1 { font-size: 19pt; margin: 0 0 6pt; } h2 { font-size: 13pt; margin: 16pt 0 5pt; border-bottom: 1px solid #ccc; }
h3 { font-size: 11pt; margin: 11pt 0 4pt; }
table { border-collapse: collapse; width: 100%; margin: 6pt 0; font-size: 8.4pt; page-break-inside: auto; }
th, td { border: 1px solid #d0d0d0; padding: 2.5pt 4pt; vertical-align: top; } th { background: #f1f1f3; text-align: left; }
tr { page-break-inside: avoid; }
pre { background: #f6f6f8; padding: 5pt; font-size: 5.0pt; line-height: 1.25; overflow: hidden; border-radius: 4pt; }
pre code { font-size: inherit; }
code { font-family: 'DejaVu Sans Mono', monospace; font-size: 8.4pt; }
img { max-width: 100%; display: block; margin: 6pt auto; page-break-inside: avoid; }
td img { max-width: 100%; }
a { color: #1a5fb4; text-decoration: none; word-break: break-all; }
"""
html = '<!doctype html><html><head><meta charset="utf-8"><title>String Light Driver v0.4 review package</title>' \
       '<style>%s</style></head><body>%s</body></html>' % (css, body)
d = tempfile.mkdtemp()
src = os.path.join(d, 'spec.html')
open(src, 'w').write(html)
out = os.path.join(HERE, 'SPEC.pdf')
subprocess.run(['chromium', '--headless', '--no-sandbox', '--disable-gpu', '--no-pdf-header-footer',
                '--print-to-pdf=' + out, 'file://' + src], check=True, capture_output=True)
print('wrote', out, os.path.getsize(out) // 1024, 'KB')
