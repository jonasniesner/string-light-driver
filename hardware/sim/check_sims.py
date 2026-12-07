#!/usr/bin/env python3
"""CI regression checks on out/results.json (written by run_sims.py). Exits 1 on any failure."""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
r = json.load(open(os.path.join(HERE, 'out', 'results.json')))
fails = []


def check(ok, msg):
    print(('PASS ' if ok else 'FAIL ') + msg)
    if not ok:
        fails.append(msg)


o = r['ovp']
for lab, d in o.items():
    if 0 < d['vcell'] <= 4.4:      # every 1S cell (incl. 4.35 V HV) reaches the XIAO BAT pad
        check(abs(d['vend'] - d['vcell']) < 0.05, '1S passes: %s -> BAT_P %.3f V' % (lab, d['vend']))
        check(d['inrush_mA'] < 500, '1S soft start: %s inrush %.0f mA < 500 mA' % (lab, d['inrush_mA']))
    elif d['vcell'] > 4.4:         # 2S: blocked, never more than 0.5 V on BAT_P even during the hot plug
        check(d['vmax'] < 0.5, '2S blocked: %s -> BAT_P max %.3f V' % (lab, d['vmax']))
        check(d['ibat_uA'] < 3, '2S blocked: %s cell drain %.2f uA < 3 uA (U6 + Q1 gate driver bias)' % (lab, d['ibat_uA']))
    elif d.get('usb'):             # reversed cell while USB holds the board side up: no reverse charge
        check(abs(d['ibat_uA']) < 1, 'reverse + USB blocked: %s cell current %.2f uA' % (lab, d['ibat_uA']))
        continue
    else:                          # reversed cell
        check(abs(d['vmax']) < 0.1 and abs(d['vend']) < 0.1, 'reverse blocked: %s -> BAT_P %.3f V' % (lab, d['vend']))
        check(abs(d['ibat_uA']) < 1, 'reverse blocked: %s cell current %.2f uA' % (lab, d['ibat_uA']))
sb = r['stock_vs_board']
check(0.098 < sb['Board, VM 4.71 V (typ)'] < 0.115, '3xAA string at VM 4.71 V: %.1f mA (stock 99-116 mA)' % (sb['Board, VM 4.71 V (typ)'] * 1e3))
il = r['ilimit']
trip = 0.2 / 0.34 * 1e3        # shared ISEN node: R17 || R18 = 0.34 R
check(abs(trip - 588) < 1, 'ISEN trip = 200 mV / 0.34 R = %.0f mA (combined)' % trip)
nr = il['2xAA-type string, no resistor|0.34|0.2|1.0']['iavg_mA']
free = il['2xAA-type string, no resistor|1e-6|0.2|1.0']['iavg_mA']
check(nr < trip, 'resistorless string limited: %.0f mA avg < %.0f mA (unlimited: %.0f mA)' % (nr, trip, free))
st = il['3xAA string (12R built in)|0.34|0.2|1.0']['iavg_mA']
check(st > 100, '3xAA string untouched by the limit: %.0f mA' % st)
bv = r.get('boost89_vout', {})
for k, v in bv.items():
    lo, hi = (4.6, 4.8) if k.startswith('off') else (6.1, 6.5)
    check(lo <= v <= hi, 'TPS61089 VOUT %s: %.3f V in %.1f-%.1f V' % (k, v, lo, hi))
if not bv:
    check(False, 'boost VOUT results missing')
for k, e in r.get('boost89_eff', {}).items():
    if k.endswith(('_0.1', '_0.3')):
        check(e > 0.85, 'TPS61089 efficiency %s: %.1f %% > 85 %%' % (k, e * 100))
i6 = r['ilimit_63']
check(i6['iavg_mA'] < trip, 'resistorless string at VM 6.27 V limited: %.0f mA avg < %.0f mA (unlimited: %.0f mA)'
      % (i6['iavg_mA'], trip, i6['free_mA']))
print('%d failure(s)' % len(fails))
sys.exit(1 if fails else 0)
