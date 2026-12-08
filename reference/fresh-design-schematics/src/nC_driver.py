import sys
import schemdraw.elements as elm
from lib import Sheet, box
s = Sheet('C · String driver DRV8833, per-output current limit + current readback, J4')
s.title_at = (-4, 5.2)
P = box(s, 6, 0, 7, 8, 'U2\nDRV8833', {
    'AIN1': ('left', 1, 16), 'AIN2': ('left', 2, 15), 'BIN1': ('left', 3, 9), 'BIN2': ('left', 4, 10),
    'nFAULT': ('left', 5.5, 8), 'nSLEEP': ('left', 7, 1),
    'VM': ('top', 2, 12), 'VCP': ('top', 4.5, 11),
    'AOUT1': ('right', 0.6, 2), 'AOUT2': ('right', 2.9, 4), 'BOUT1': ('right', 5.2, 7), 'BOUT2': ('right', 7.5, 5),
    'AISEN': ('bottom', 1, 3), 'BISEN': ('bottom', 2.2, 6), 'VINT': ('bottom', 5, 14), 'GND': ('bottom', 6.3, '13, EP')})
VMY = 2.6
s.port((2, VMY), 'VM\n(sheet B2)', side='left')
s.wire((2, VMY), (8, VMY), P['VM']); s.dot((8, VMY))
s.dot((3.2, VMY)); s.C((3.2, VMY), (3.2, VMY - 1.8), 'C19\n10µ', loc='bottom'); s.gnd((3.2, VMY - 1.8))
s.dot((5.4, VMY)); s.C((5.4, VMY), (5.4, VMY - 1.8), 'C9\n100n', loc='bottom'); s.gnd((5.4, VMY - 1.8))
s.text((4.3, VMY + 0.6), 'at U2 pin 12', size=8.5)
s.wire((8, VMY), (10.5, VMY)); s.dot((10.5, VMY))
s.C(P['VCP'], (10.5, VMY), 'C14 10n', loc='bottom')
for name, txt in [('AIN1', 'AIN1 ← D3'), ('AIN2', 'AIN2 ← D4'), ('BIN1', 'BIN1 ← D6'), ('BIN2', 'BIN2 ← D5'),
                  ('nFAULT', 'nFAULT → D20\n(pull-up only while lit)'), ('nSLEEP', 'nSLEEP ← PWR_EN (D2)\n= U3 MODE net (B1)')]:
    p = P[name]; s.wire(p, (1.0, p[1])); s.port((1.0, p[1]), txt, side='left')
# per-output sense: each bridge has its own sense resistor, Schottky clamp and RC readback
for pin, tag in [('AISEN', 'ISEN_A'), ('BISEN', 'ISEN_B')]:
    p = P[pin]; s.wire(p, (p[0], p[1] - 0.8)); s.net((p[0], p[1] - 0.8), tag, loc='bottom', ofst=0.1)

def sense(x0, y0, tag, rs, dn, rf, cf, out):  # noqa
    s.port((x0 - 2.0, y0), tag, side='left'); s.wire((x0 - 2.0, y0), (x0, y0)); s.dot((x0, y0))
    s.R((x0, y0), (x0, y0 - 2.4), rs + '\n0.33 Ω 1 %', loc='bottom'); s.gnd((x0, y0 - 2.4))
    s.wire((x0, y0), (x0 + 2.6, y0)); s.dot((x0 + 2.6, y0))
    s.D((x0 + 2.6, y0), (x0 + 2.6, y0 - 2.4), dn + '\nRSX301LAM30', loc='bottom'); s.gnd((x0 + 2.6, y0 - 2.4))
    s.R((x0 + 2.6, y0), (x0 + 5.2, y0), rf + ' 10k', loc='top'); s.dot((x0 + 5.2, y0))
    s.C((x0 + 5.2, y0), (x0 + 5.2, y0 - 2.2), cf + '\n1µ', loc='bottom'); s.gnd((x0 + 5.2, y0 - 2.2))
    s.wire((x0 + 5.2, y0), (x0 + 7.2, y0)); s.port((x0 + 7.2, y0), out)

sense(4.0, -13.2, 'ISEN_A', 'R16', 'DS1', 'R19', 'C16', 'IMON_A → D9 / A5')
sense(21.0, -13.2, 'ISEN_B', 'R20', 'DS2', 'R22', 'C17', 'IMON_B → D10 / A4')
s.text((16.0, -16.6), 'Kelvin: take R19 / R22 from the top of R16 / R20; DS1 / DS2 right at the xISEN pins', size=9.5)
s.C(P['VINT'], (P['VINT'][0], P['VINT'][1] - 2.2), 'C15\n2.2µ', loc='bottom'); s.gnd((P['VINT'][0], P['VINT'][1] - 2.2))
s.gnd(P['GND'])
# outputs to the screw terminal
JX = 19
J = box(s, 21.5, 0, 3.0, 8.2, 'J4\n4P 3.5 mm\nscrew\nterminal', {
    'A1': ('left', 0.6, 4), 'A2': ('left', 2.9, 3), 'B1': ('left', 5.2, 2), 'B2': ('left', 7.5, 1)})
for pin, lab in [('AOUT1', 'A1'), ('AOUT2', 'A2'), ('BOUT1', 'B1'), ('BOUT2', 'B2')]:
    s.wire(P[pin], J[lab]); s.net(((P[pin][0] + J[lab][0]) / 2, P[pin][1]), 'OUT_' + lab, loc='top', ofst=0.1)
s.note((-4, -18.0),
       'Intent (DRV8833 SLVSAR1E):\n'
       '• VM 2.7–10.8 V (abs max 11.8 V); VM here 2.8–7.3 V worst case. UVLO 2.6 V max (nFAULT low in UVLO): firmware ignores nFAULT until VM_SENSE > 2.8 V + 1 ms.\n'
       '• One 0.33 Ω sense resistor per bridge: VTRIP 160–240 mV → trip 485–727 mA (higher when hot: the clamp diode shares current).\n'
       '   Fixed 50 kHz chopping, slow decay, 3.75 µs blanking: with a resistive LED load the trip is only a backstop, not a clean limit.\n'
       '   Firmware keeps each target ≤ 300 mA, ramps VM only upward, and treats "current falls while VM rises" as a fault (mux off).\n'
       '• OCP: ≥ 2 A (3.3 A typ) per FET, 4 µs deglitch, retry every 1.35 ms, nFAULT low → firmware drops D2 (PWR_EN = nSLEEP: mux off, driver sleeps).\n'
       '   xISEN abs max 0.5 V: DS1 / DS2 RSX301LAM30 (SOD-128, ShenZhen OPL): 0.42 V max at 3 A, ≈ 0.38 V typ at 2 A → clamps the µs OCP spikes. Calibrate warm and cold.\n'
       '• One VM for both outputs: VM-based constant current works for ONE output / polarity at a time; the other is dimmed with PWM.\n'
       '• IMON_A / IMON_B: RC (τ 10 ms) → per-output average current, 99 mV at 300 mA; SAADC single-ended range at gain 2 = 0.225 V (≈ 680 mA).\n'
       '   ±2–3 % near 300 mA, ±10–20 % at 20–50 mA strings, plus clamp current at 0.1 V (≈ 1–2 mA at 25 °C, ≈ 10–20 mA hot). Zero offset with outputs off.\n'
       '• No external output diodes: the DRV8833 body diodes clamp the outputs to VM/GND; TVS1 on VM (sheet B2) absorbs it.\n'
       '• VM pin: C19 10 µF + C9 100 nF at pin 12 (datasheet: ≥ 10 µF at VM). Place U2 next to COUT (B2). PowerPAD: a few tented vias (< 0.1 W).\n'
       '• Internal pull-downs: xINx 150 kΩ, nSLEEP 500 kΩ (nSLEEP VIH 2.5 V min: fine from 3.3 V GPIO). Lights off = xINx low (coast).\n'
       '   Sleep: inputs + PWR_EN low, nFAULT pull-up off, VM = 0 V → 0 µA. VINT 2.2 µF, VCP 10 nF 16 V per datasheet.')
s.save(sys.argv[1])
