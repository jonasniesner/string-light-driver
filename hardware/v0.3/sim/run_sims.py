#!/usr/bin/env python3
"""Run all ngspice sims, print a summary and write PNG plots to out/. Usage: python3 run_sims.py"""
import os, re, subprocess
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'out')
os.makedirs(OUT, exist_ok=True)


def ngspice(netlist_text, name):
    path = os.path.join(OUT, name + '.cir')
    open(path, 'w').write(netlist_text)
    r = subprocess.run(['ngspice', '-b', path], cwd=HERE, capture_output=True, text=True, timeout=600)
    if 'aborted' in r.stdout + r.stderr or 'too small' in r.stdout + r.stderr:
        raise RuntimeError(name + ': ngspice aborted')
    meas = {}
    for line in (r.stdout + r.stderr).splitlines():
        m = re.match(r'\s*(\w+)\s+=\s+([-+\d.eE]+)', line)
        if m:
            meas[m.group(1).lower()] = float(m.group(2))
    if not meas:
        print(r.stdout[-2000:], r.stderr[-2000:])
    return meas


def load(path):
    d = np.loadtxt(path)
    return d[:, 0], d[:, 1::2]


CASES = [('switch ON ', '1m', '0 1 99.9m 1 100m 0 399.9m 0 400m 1', '1k'),
         ('switch OFF', '1e12', '0 0 399.9m 0 400m 1', '1e12')]


def power_path():
    """v0.2 architecture C: charger power path, boost on in every mode, LDO -> XIAO 3V3."""
    tpl = open(os.path.join(HERE, 'power_path.cir.in')).read()
    fig, axs = plt.subplots(4, 1, figsize=(9, 11), sharex=True)
    print('POWER PATH v0.2 (BQ24072 -> VSYS -> boost + RT9080 -> XIAO 3V3). Lights ON at 100 % (2 strings) whenever 3V3 is up.')
    print(' ON : USB 0-100 ms, battery 100-400 ms (1k dead host on USB), USB again 400 ms+;  OFF: battery 0-400 ms, USB at 400 ms')
    print(' case       Vbat | USB: VM  VSYS  Ibat(mA,-=chg) Iusb(mA) | batt: VM  VSYS  3V3  Ibat(mA)  I_into_dead_host(uA) VBUS(V)'
          ' | min VM | 3V3 min/max | max I into USB src(mA) | late: VM Ibat(mA) VBAT_SW  P_Q1(mW)')
    rows = []
    for ci, (cname, rsw, pwl, rdead) in enumerate(CASES):
        for vb in (3.0, 3.7, 4.2, -3.7):
            tag = ('%d_%.1f' % (ci, vb)).replace('.', 'v').replace('-', 'm')
            net = (tpl.replace('{VBAT}', str(vb)).replace('pp_TAG', 'pp_' + tag).replace('{RSW}', rsw)
                   .replace('{USBPWL}', pwl).replace('{RDEAD}', rdead))
            m = ngspice(net, 'power_path_' + tag)
            rows.append((cname, vb, m))
            print(' %s %+.1f | %.2f %.2f %+8.1f %7.1f | %.2f %.2f %.2f %9.3f %10.3f %.3f | %.2f | %.2f/%.2f | %.3f | %.2f %+7.1f %.2f %6.1f' % (
                cname, vb, m['vm_usb'], m['vsys_usb'], -m['ibat_usb'] * 1e3, -m['iusb_usb'] * 1e3,
                m['vm_bat'], m['vsys_bat'], m['v3_bat'], -m['ibat_bat'] * 1e3, m['idead'] * 1e6, m['vbusd'],
                m['vm_min'], m['v3_min'], m['v3_max'], m['iusb_sink'] * 1e3, m['vm_late'], -m['ibat_late'] * 1e3,
                m['vbsw_late'], abs(m['ibat_late'] * m['vq1_late']) * 1e3))
            if vb in (3.7, -3.7):
                t, y = load(os.path.join(OUT, 'pp_%s.dat' % tag))
                lab = '%s, %+.1f V cell' % (cname.strip(), vb)
                ls = '-' if vb > 0 else ':'
                axs[0].plot(t * 1e3, y[:, 0], ls, label='VM, ' + lab)
                axs[1].plot(t * 1e3, y[:, 2], ls, label='VSYS, ' + lab)
                axs[1].plot(t * 1e3, y[:, 1], ls, alpha=.5, label='XIAO 5V pin, ' + lab)
                axs[2].plot(t * 1e3, y[:, 3], ls, label='XIAO 3V3, ' + lab)
                axs[3].plot(t * 1e3, -y[:, 4] * 1e3, ls, label='cell mA (+ = discharge), ' + lab)
    for a in axs:
        a.grid(alpha=.3); a.legend(fontsize=6)
    axs[0].set_title('ON = USB / battery / USB;  OFF = battery (off) then USB (charging);  dotted = reversed cell')
    axs[0].set_ylabel('V'); axs[1].set_ylabel('V'); axs[2].set_ylabel('V'); axs[2].set_ylim(-0.2, 3.8)
    axs[3].set_ylabel('mA'); axs[3].set_ylim(-600, 700); axs[3].set_xlabel('ms')
    fig.tight_layout(); fig.savefig(os.path.join(OUT, 'power_path.png'), dpi=90)
    return rows


def charge():
    """Lights off, USB plugged, switch ON: how fast does the cell charge (USB500 input limit, ESP32-C6 on Zigbee)?"""
    tpl = open(os.path.join(HERE, 'power_path.cir.in')).read()
    print('CHARGE (USB, lights off, ESP ~100 mA): cell V -> charge mA / VSYS / USB mA')
    for vb in (3.0, 3.7, 4.1):
        net = (tpl.replace('{VBAT}', str(vb)).replace('pp_TAG', 'pp_chg').replace('{RSW}', '1m').replace('{USBPWL}', '0 1 1 1')
               .replace('{RDEAD}', '1k'))
        net = re.sub(r'(?m)^Bctl ben 0 V=.*$', 'Bctl ben 0 V=0', net)
        m = ngspice(net, 'charge_%s' % vb)
        print('  %.1f V -> %5.0f mA  VSYS %.2f V  USB %4.0f mA' % (vb, m['ibat_usb'] * 1e3, m['vsys_usb'], -m['iusb_usb'] * 1e3))


def idle():
    tpl = open(os.path.join(HERE, 'idle.cir.in')).read()
    on = -ngspice(tpl.replace('{RSW}', '1k'), 'idle_on')['i_idle']
    off = -ngspice(tpl.replace('{RSW}', '1e12'), 'idle_off')['i_idle']
    print('IDLE (battery 3.8 V, lights off, ESP32-C6 itself excluded; rshunt 1e12 adds ~nA): switch ON %.1f uA, '
          'switch OFF %.3f uA (model; AO3401A IDSS <= 1 uA max)' % (on * 1e6, off * 1e6))
    return on, off


def boost():
    tpl = open(os.path.join(HERE, 'boost.cir.in')).read()
    print('BOOST (TPS61023 behavioural, VOUT 4.71 V)')
    print(' Vin   Iout(mA)  Vout   Iin(mA)  eta(%)')
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(10, 4))
    res = {}
    for vin in (3.0, 3.3, 3.7, 4.2):
        effs = []
        for il in (0.01, 0.05, 0.13, 0.26, 0.5):
            m = ngspice(tpl.replace('{VIN}', str(vin)).replace('{ILOAD}', str(il)), 'boost_%s_%s' % (vin, il))
            iin = -m['iin']
            eta = m['vout'] * il / (vin * iin)
            effs.append((il, eta)); res[(vin, il)] = iin
            print(' %.1f  %6.0f   %.3f  %6.1f   %.1f' % (vin, il * 1e3, m['vout'], iin * 1e3, eta * 100))
        a1.semilogx([e[0] * 1e3 for e in effs], [e[1] * 100 for e in effs], 'o-', label='Vin %.1f V' % vin)
    a1.set_xlabel('load mA'); a1.set_ylabel('efficiency %'); a1.grid(alpha=.3); a1.legend(); a1.set_title('TPS61023 model, 4.71 V out')
    vins = (3.0, 3.3, 3.7, 4.2)
    for il, lab in ((0.13, '1 string (130 mA)'), (0.26, '2 strings (260 mA)')):
        a2.plot(vins, [res[(v, il)] * 1e3 for v in vins], 'o-', label=lab)
    a2.set_xlabel('battery V'); a2.set_ylabel('battery mA (boost input)'); a2.grid(alpha=.3); a2.legend()
    fig.tight_layout(); fig.savefig(os.path.join(OUT, 'boost.png'), dpi=90)
    i2 = res[(3.7, 0.26)]
    print(' runtime, 2000 mAh, 2 strings 100 %% at 3.7 V: ~%.1f h (+ ESP ~30 mA avg: ~%.1f h)' % (2.0 / i2, 2.0 / (i2 + 0.03)))
    return res


def divider():
    m = ngspice(open(os.path.join(HERE, 'divider.cir')).read(), 'divider')
    t, y = load(os.path.join(OUT, 'divider_dc.dat'))
    print('DIVIDER: settle to 90%% after switch-on %.0f ms; at 4.2 V: %.4f V (ideal 2.1000) -> leakage error %.1f mV at pin (%.1f mV battery); '
          'sample droop p-p %.2f mV' % ((m['t90'] - 0.001) * 1e3, m['vs_end'], (2.1 - m['vs_end']) * 1e3, (2.1 - m['vs_end']) * 2e3, m['vs_ripple'] * 1e3))
    print('         ADC range: %.2f V (2.8 V cell) .. %.2f V (4.3 V)' % (y[0, 0], y[-1, 0]))
    t2, y2 = load(os.path.join(OUT, 'divider_tran.dat'))
    fig, a = plt.subplots(figsize=(8, 3)); a.plot(t2 * 1e3, y2[:, 0]); a.set_xlabel('ms'); a.set_ylabel('V(GPIO2)'); a.grid(alpha=.3)
    fig.tight_layout(); fig.savefig(os.path.join(OUT, 'divider.png'), dpi=90)
    return m


STRING = dict(NLED='30', RWIRE='4', RSTR='12')   # ~100 mA at 4.5 V: a typical 3xAA 30-LED string (assumed)


def hbridge():
    tpl = open(os.path.join(HERE, 'hbridge.cir.in')).read()
    print('H-BRIDGE: 30 warm-white LEDs in parallel, 4 Ohm wire + 12 Ohm built-in (calibrated ~100 mA at 4.5 V); 4 kHz PWM')
    print(' VM    duty  I_avg(mA)  I_on(mA)  per-LED on(mA)  P_from_VM(mW)  DRV conduction loss(mW)')
    res = []
    for vm in (3.0, 3.3, 3.7, 4.2, 4.5, 4.71, 4.95):
        for duty in (0.1, 0.5, 1.0):
            net = tpl.replace('{VM}', str(vm)).replace('{DUTY*250u}', '%gu' % (duty * 250 - (0.1 if duty == 1 else 0)))
            for k, v in STRING.items():
                net = net.replace('{%s}' % k, v)
            m = ngspice(net, 'hb_%s_%s' % (vm, duty))
            ion = m['iavg'] / duty
            res.append((vm, duty, m))
            print(' %.2f  %.1f   %7.1f   %7.1f      %6.2f        %7.1f         %5.2f' % (
                vm, duty, m['iavg'] * 1e3, ion * 1e3, ion * 1e3 / 30, -m['ivm'] * vm * 1e3, ion ** 2 * 0.36 * duty * 1e3))
    fig, a = plt.subplots(figsize=(7, 4))
    for vm in (3.0, 3.3, 3.7, 4.2, 4.5, 4.71, 4.95):
        pts = [(d, m['iavg'] * 1e3) for v, d, m in res if v == vm]
        a.plot(*zip(*pts), 'o-', label='VM %.2f V' % vm)
    a.set_xlabel('PWM duty'); a.set_ylabel('string mA (avg)'); a.grid(alpha=.3); a.legend()
    fig.tight_layout(); fig.savefig(os.path.join(OUT, 'hbridge.png'), dpi=90)
    return res


VM = 4.71          # v0.3: boost set for a fresh 3xAA pack under load (R11/R12 = 470k/68k)
RISEN = '0.68'     # v0.3: R17/R18 0R68 -> I_trip 294 mA (235-353 mA)


def hbl(st, vm, risen, vtrip, duty, tag='hbl'):
    """One run of hbridge_ilimit.cir.in; returns (measurements, waveform file)."""
    tpl = open(os.path.join(HERE, 'hbridge_ilimit.cir.in')).read()
    out = os.path.join(OUT, '%s_%s_%s_%s_%s_%s.txt' % (tag, st['RSTR'], vm, risen, vtrip, duty))
    net = tpl.replace('{VM}', str(vm)).replace('{VTRIP}', vtrip).replace('{RISEN}', risen)
    net = net.replace('{TON}', '%gu' % (duty * 250 - (0.1 if duty == 1 else 0))).replace('{OUT}', out)
    for k, v in st.items():
        net = net.replace('{%s}' % k, v)
    return ngspice(net, tag), out


def hbridge_ilimit():
    """v0.3: DRV8833 current chopping with 0R68 xISEN resistors (I_trip = 200 mV / 0.68R = 294 mA, TI 235-353 mA)."""
    strings = [('3xAA string (12R built in)', dict(NLED='30', RWIRE='4', RSTR='12')),
               ('2xAA-type string, no resistor', dict(NLED='30', RWIRE='1', RSTR='1e-3'))]
    print('H-BRIDGE + CURRENT LIMIT: 4 kHz firmware PWM, 50 kHz chopping, 3.75 us blanking, VM %.2f V, R_ISEN %s' % (VM, RISEN))
    print(' string                          R_ISEN  Vtrip  duty  I_avg(mA)  I_peak(mA)  P_from_VM(mW)')
    waves = {}
    for label, st in strings:
        for risen, vtrip in (('1e-6', '0.2'), (RISEN, '0.16'), (RISEN, '0.2'), (RISEN, '0.24')):
            for duty in (0.5, 1.0):
                m, out = hbl(st, VM, risen, vtrip, duty)
                print(' %-31s %5s  %5s  %.1f   %7.1f    %7.1f     %7.1f' % (
                    label, 'GND' if risen == '1e-6' else risen + 'R', vtrip, duty, m['iavg'] * 1e3, m['ipk'] * 1e3,
                    -m['ivm'] * VM * 1e3))
                if duty == 1.0 and vtrip == '0.2':
                    waves[(label, risen)] = (np.loadtxt(out), m['iavg'])
    fig, ax = plt.subplots(1, 2, figsize=(11, 4))
    for a, (label, _) in zip(ax, strings):
        for risen, c, name in (('1e-6', '#c0392b', 'no sense resistor'), (RISEN, '#2471a3', 'R_ISEN 0R68 (v0.3)')):
            d, iavg = waves[(label, risen)]
            sel = (d[:, 0] >= 1.05e-3) & (d[:, 0] <= 1.15e-3)   # clear of the 4 kHz PWM edges
            a.plot((d[sel, 0] - 1.05e-3) * 1e6, d[sel, 1] * 1e3, color=c, lw=1.2,
                   label='%s: avg %.0f mA' % (name, iavg * 1e3))
        a.axhline(294, color='0.4', ls='--', lw=.8); a.text(1, 300, 'I_trip 294 mA', fontsize=8, color='0.3')
        a.set_title('%s, VM %.2f V' % (label, VM), fontsize=10); a.set_xlabel('time (us), 100 % duty')
        a.set_ylabel('string current (mA)')
        a.set_ylim(-50, None)   # (ns turn-off spikes from the LED capacitance are clipped)
        a.grid(alpha=.3); a.legend(fontsize=8, loc='upper right')
    fig.tight_layout(); fig.savefig(os.path.join(OUT, 'hbridge_ilimit.png'), dpi=100)


STOCK = r"""* Stock: 3xAA in the string's own battery box (on/off switch, no PWM): Voc + internal resistance -> string
.include ../models.lib
Vb b 0 {VOC}
Rint b o {RINT}
Rw o s1 {RWIRE}
Rs s1 s2 {RSTR}
Dled s2 k WWLED m={NLED}
Vsense k 0 0
.control
op
let istr = i(Vsense)
print istr
quit
.endc
.end
"""


def stock_vs_board():
    """Brightness match: a typical 3xAA string on its stock battery box vs the board at 100 % duty."""
    st = dict(NLED='30', RWIRE='4', RSTR='12')
    # Fresh alkaline AA: ~1.6 V open circuit, ~1.5-1.55 V at 100 mA; ~0.15 Ohm each + box contacts/switch ~0.15 Ohm
    stock = [('fresh 3xAA, 4.8 V', 4.8), ('3xAA, 4.65 V', 4.65), ('settled 3xAA, 4.5 V', 4.5)]
    print('STOCK vs BOARD: typical 3xAA string (30 LEDs, 12R built in + 4R wire), 100 % duty')
    rows = []
    for lab, voc in stock:
        net = STOCK.replace('{VOC}', str(voc)).replace('{RINT}', '0.6')
        for k, v in st.items():
            net = net.replace('{%s}' % k, v)
        i = abs(ngspice(net, 'stock_%s' % voc)['istr'])
        rows.append(('Stock box: ' + lab + ' + 0.6R', i))
    for lab, vm in (('Board, VM 4.59 V (VREF min)', 4.59), ('Board, VM 4.71 V (typ)', 4.71), ('Board, VM 4.83 V (VREF max)', 4.83)):
        m, _ = hbl(st, vm, RISEN, '0.2', 1.0, tag='sb')
        rows.append((lab, abs(m['iavg'])))
    ref = rows[0][1]
    for lab, i in rows:
        print(' %-42s %6.1f mA  %5.0f %% of fresh stock' % (lab, i * 1e3, i / ref * 100))
    fig, a = plt.subplots(figsize=(8, 3.6))
    labs = [r[0] for r in rows][::-1]; vals = [r[1] * 1e3 for r in rows][::-1]
    cols = ['#2471a3' if l.startswith('Board') else '#7f8c8d' for l in labs]
    a.barh(labs, vals, color=cols)
    for y, v in enumerate(vals):
        a.text(v + 1, y, '%.0f mA' % v, va='center', fontsize=8)
    a.set_xlabel('string current at 100 % (mA)'); a.set_xlim(0, max(vals) * 1.15); a.grid(axis='x', alpha=.3)
    a.set_title('Typical 3xAA string: stock battery box vs board (0R68 sense, 100 % duty)', fontsize=10)
    fig.tight_layout(); fig.savefig(os.path.join(OUT, 'stock_vs_board.png'), dpi=100)
    return rows


if __name__ == '__main__':
    power_path(); print(); charge(); print(); idle(); print(); boost(); print(); divider(); print(); hbridge(); print(); hbridge_ilimit(); print(); stock_vs_board()
