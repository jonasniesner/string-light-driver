#!/usr/bin/env python3
"""Refresh prices.json: JLC/LCSC unit prices for every LCSC part in gen_sch.PARTS, at the break that applies to
5 and 100 boards (qty per board x boards), plus the JLC library type (basic / preferred / extended).
Needs network (jlcpcb.com parts API). Usage: python3 prices.py && python3 gen_sch.py"""
import json, os, sys, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_sch

URL = 'https://jlcpcb.com/api/overseas-pcb-order/v1/shoppingCart/smtGood/selectSmtComponentList'


def lookup(code):
    req = urllib.request.Request(URL, data=json.dumps({'keyword': code, 'currentPage': 1, 'pageSize': 5}).encode(),
                                 headers={'content-type': 'application/json'})
    d = json.load(urllib.request.urlopen(req, timeout=30))
    for c in d['data']['componentPageInfo']['list'] or []:
        if c.get('componentCode') == code:
            return c


def at(c, q):
    best = None
    for x in sorted(c['componentPrices'], key=lambda x: x['startNumber']):
        if x['startNumber'] <= q:
            best = x['productPrice']
    return best if best is not None else c['componentPrices'][0]['productPrice']


qty = {}
for p in gen_sch.PARTS:
    if p[4]:
        qty[p[4]] = qty.get(p[4], 0) + 1
out = {}
for code, q in sorted(qty.items()):
    c = lookup(code)
    if not c:
        print('not found', code); continue
    t = 'preferred' if c.get('preferredComponentFlag') else c['componentLibraryType']
    out[code] = {'type': t, 'stock': c['stockCount'], 'p5': at(c, 5 * q), 'p100': at(c, 100 * q), 'mpn': c.get('componentModelEn')}
    print(code, out[code])
json.dump(out, open(os.path.join(HERE, 'prices.json'), 'w'), indent=1, sort_keys=True)
