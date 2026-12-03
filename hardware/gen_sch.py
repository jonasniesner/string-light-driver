#!/usr/bin/env python3
"""Generate string-light-driver.kicad_sch (v0.4, XIAO nRF54LM20A soldered flat) and bom.csv.
Schematic source of truth = this file. Every pin gets a net label at its connection point (no wires), so the netlist
is exactly the PARTS table. Also writes the local symbols (XIAO module, XC61C detector, TPS61023) to
lib/string-light-driver.kicad_sym. Re-run after edits, then ERC:
    python3 gen_sch.py && kicad-cli sch erc --severity-all --exit-code-violations string-light-driver.kicad_sch
"""
import os
import uuid

import sexp

HERE = os.path.dirname(os.path.abspath(__file__))
SYMDIR = '/usr/share/kicad/symbols'
PROJECT = 'string-light-driver'
ROOT = str(uuid.uuid5(uuid.NAMESPACE_URL, 'string-light-driver/v0.4/root'))


def uid(*k):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, 'string-light-driver/v0.4/' + '/'.join(map(str, k))))


FP = {
    'R0402': 'Resistor_SMD:R_0402_1005Metric',
    'R0805': 'Resistor_SMD:R_0805_2012Metric',
    'C0402': 'Capacitor_SMD:C_0402_1005Metric',
    'C0805': 'Capacitor_SMD:C_0805_2012Metric',
    'LED0603': 'LED_SMD:LED_0603_1608Metric',
    'SOD123F': 'Diode_SMD:D_SOD-123F',
    'SOD323': 'Diode_SMD:D_SOD-323',
    'SOT23': 'Package_TO_SOT_SMD:SOT-23',
    'SOT236': 'Package_TO_SOT_SMD:SOT-23-6',
    'SOT563': 'Package_TO_SOT_SMD:SOT-563',
    'F1206': 'Fuse:Fuse_1206_3216Metric',
    'L3015': 'Inductor_SMD:L_Changjiang_FNR3015S',
    'HTSSOP16': 'string-light-driver:HTSSOP-16-1EP_4.4x5mm_P0.65mm_EP2.46x5mm_Mask2.46x2.31mm',
    'JSTPH': 'Connector_JST:JST_PH_B2B-PH-SM4-TB_1x02-1MP_P2.00mm_Vertical',
    'TB35': 'string-light-driver:TerminalBlock_KF350-3.5-2P_Stackable',
    'TACT': 'Button_Switch_SMD:SW_SPST_PTS810',
    'TB254': 'TerminalBlock_Phoenix:TerminalBlock_Phoenix_MPT-0,5-4-2.54_1x04_P2.54mm_Horizontal',
    'XIAO': 'string-light-driver:XIAO_nRF54LM20A_SMD',
    'TP1': 'TestPoint:TestPoint_Pad_D1.0mm',
    'M2': 'MountingHole:MountingHole_2.2mm_M2',
}

# XIAO nRF54LM20A module pads (xiao_fp.py): pad -> (name, net). None = no connect.
XIAO_PADS = {
    '1': ('D0/P1.00', 'PAIR_BTN'), '2': ('D1/P1.31', 'STATUS_LED'), '3': ('D2/P1.30', 'BOOST_EN'), '4': ('D3/P1.29', 'AIN1'),
    '5': ('D4/P1.03', 'AIN2'), '6': ('D5/P1.07', 'BIN2'), '7': ('D6/P1.08/TX', 'BIN1'),
    '8': ('D7/P1.09/RX', 'PWR_BTN'), '9': ('D8/P1.04/A6', 'NTC_SENSE'), '10': ('D9/P1.05', None),
    '11': ('D10/P1.06', None), '12': ('3V3', '3V3'), '13': ('GND', 'GND'), '14': ('VBUS', 'VBUS'),
    '15': ('D11/P3.00', None), '16': ('D12/P3.01', None), '17': ('D13/P3.02', None), '18': ('D14/P3.03', None),
    '19': ('D15/P3.04', None), '20': ('D16/P3.05', None), '21': ('D17/P3.06', None), '22': ('D18/P3.07', None),
    '23': ('D19/P0.00', None), '24': ('D20/P0.01', 'nFAULT'), '25': ('D21/P0.02', 'nSLEEP'), '26': ('D22/P0.03', None),
    '27': ('D23/P0.04', None), '28': ('D24/P0.05', None), '29': ('D25/P3.09', 'NTC_EN'), '30': ('D26/P3.10', None),
    '31': ('D27/P3.11', None), '32': ('SWDIO', 'SWDIO'), '33': ('SWCLK', 'SWCLK'), '34': ('nRESET', 'nRESET'),
    '35': ('GND', 'GND'), '36': ('SAMD11_SWDIO', None), '37': ('SAMD11_SWCLK', None), '38': ('SAMD11_nRST', None),
    '39': ('3V3', None), '40': ('BAT+', 'BAT_P'), '41': ('BAT-', 'GND'), '42': ('GND', 'GND'),
    '43': ('SHPHLD', 'SHPHLD'), '44': ('NFC1', None), '45': ('NFC2', None), '46': ('GND_EP', 'GND'),
}

# ref, lib_id, value, footprint, LCSC, USD each @100 (JLC, 2026-12-03), (x, y), {pin: net}, MPN
# price None = not a BOM line (PCB-only: test pads, holes)
PARTS = [
    # --- Battery input: reverse polarity, 2S/overvoltage cut-off with soft start, PTC -----------------------------
    ('J3', 'Connector_Generic:Conn_01x02', 'BAT JST-PH', 'JSTPH', 'C160352', 0.1721, (25.4, 50.8),
     {'1': 'GND', '2': 'BAT_IN'}, 'JST B2B-PH-SM4-TB (vertical, top entry)'),
    ('Q1', 'Transistor_FET:Q_PMOS_GSD', 'AO3401A', 'SOT23', 'C15127', 0.0648, (48.26, 50.8),
     {'1': 'GND', '3': 'BAT_IN', '2': 'BAT_RP'}, 'AO3401A'),
    ('U6', 'string-light-driver:XC61CC', 'XC61CC4502MR (4.5 V)', 'SOT23', 'C5448480', 0.1783, (76.2, 76.2),
     {'3': 'BAT_RP', '2': 'GND', '1': 'OVP_DET'}, 'XC61CC4502MR-G'),
    ('R1', 'Device:R', '1M', 'R0402', 'C26083', 0.0011, (99.06, 76.2),
     {'1': 'OVP_DET', '2': 'OVP_G'}, '0402WGF1004TCE'),
    ('C6', 'Device:C', '100nF', 'C0402', 'C1525', 0.006, (111.76, 60.96),
     {'1': 'BAT_RP', '2': 'OVP_G'}, 'CL05B104KO5NNNC'),
    ('Q2', 'Transistor_FET:Q_PMOS_GSD', 'AO3401A', 'SOT23', 'C15127', 0.0648, (129.54, 50.8),
     {'1': 'OVP_G', '2': 'BAT_RP', '3': 'BAT_OVP'}, 'AO3401A'),
    ('F1', 'Device:Polyfuse', '1.5A PTC', 'F1206', 'C118413', 0.053, (152.4, 63.5),
     {'1': 'BAT_OVP', '2': 'BAT_P'}, '1206L150THWR'),
    ('C9', 'Device:C', '10uF 25V', 'C0805', 'C15850', 0.0773, (167.64, 63.5),
     {'1': 'BAT_P', '2': 'GND'}, 'CL21A106KAYNNNE'),
    ('TH1', 'Device:Thermistor_NTC', '10k B3380', 'R0402', 'C77131', 0.0201, (50.8, 104.14),
     {'1': 'NTC_SENSE', '2': 'GND'}, 'NCP15XH103F03RC'),
    ('R2', 'Device:R', '10k', 'R0402', 'C25744', 0.0011, (50.8, 88.9),
     {'1': 'NTC_EN', '2': 'NTC_SENSE'}, '0402WGF1002TCE'),
    # --- XIAO nRF54LM20A, soldered flat -----------------------------------------------------------------------------
    ('MOD1', 'string-light-driver:XIAO_nRF54LM20A', 'Seeed XIAO nRF54LM20A', 'XIAO', '', 9.90, (228.6, 88.9),
     {k: v[1] for k, v in XIAO_PADS.items()}, 'Seeed Studio XIAO nRF54LM20A (no headers), hand-placed or via Seeed Fusion'),
    # --- Power (ship mode) + pair buttons, status LED ----------------------------------------------------------------
    ('SW1', 'Switch:SW_Push', 'POWER (SHPHLD)', 'TACT', 'C221895', 0.3001, (317.5, 50.8),
     {'1': 'SHPHLD', '2': 'GND'}, 'C&K PTS810SJG250SMTRLFS'),
    ('D1', 'Device:D', '1N4148WS', 'SOD323', 'C2128', 0.0097, (317.5, 68.58),
     {'1': 'SHPHLD', '2': 'PWR_BTN'}, '1N4148WS'),
    ('SW2', 'Switch:SW_Push', 'PAIR', 'TACT', 'C221895', 0.3001, (317.5, 88.9),
     {'1': 'PAIR_BTN', '2': 'GND'}, 'C&K PTS810SJG250SMTRLFS'),
    ('R7', 'Device:R', '1k', 'R0402', 'C11702', 0.0011, (309.88, 114.3),
     {'1': 'STATUS_LED', '2': 'LED_A'}, '0402WGF1001TCE'),
    ('D2', 'Device:LED', 'RED', 'LED0603', 'C2286', 0.0073, (330.2, 121.92),
     {'1': 'GND', '2': 'LED_A'}, 'KT-0603R'),
    # --- 4.71 V boost from the cell (after the protection), on only while lit ----------------------------------------
    ('U2', 'string-light-driver:TPS61023', 'TPS61023DRLR', 'SOT563', 'C919459', 0.2154, (60.96, 190.5),
     {'3': 'BAT_P', '2': 'BOOST_EN', '5': 'BST_SW', '6': 'VM', '1': 'BST_FB', '4': 'GND'}, 'TPS61023DRLR'),
    ('L1', 'Device:L', '1uH 2.5A', 'L3015', 'C167743', 0.0376, (40.64, 175.26),
     {'1': 'BAT_P', '2': 'BST_SW'}, 'FNR3015S1R0MT'),
    # VM = 0.595 x (1 + 470k/68k) = 4.71 V (VREF 580-610 mV: 4.59-4.83 V): a fresh 3xAA pack
    ('R11', 'Device:R', '470k', 'R0402', 'C25790', 0.0012, (86.36, 182.88),
     {'1': 'VM', '2': 'BST_FB'}, '0402WGF4703TCE'),
    ('R12', 'Device:R', '68k', 'R0402', 'C36871', 0.0012, (86.36, 203.2),
     {'1': 'BST_FB', '2': 'GND'}, '0402WGF6802TCE'),
    ('R10', 'Device:R', '100k', 'R0402', 'C25741', 0.004, (40.64, 210.82),
     {'1': 'BOOST_EN', '2': 'GND'}, '0402WGF1003TCE'),
    ('C1', 'Device:C', '10uF 25V', 'C0805', 'C15850', 0.0773, (25.4, 190.5),
     {'1': 'BAT_P', '2': 'GND'}, 'CL21A106KAYNNNE'),
    ('C7', 'Device:C', '10uF 25V', 'C0805', 'C15850', 0.0773, (104.14, 190.5),
     {'1': 'VM', '2': 'GND'}, 'CL21A106KAYNNNE'),
    ('C2', 'Device:C', '10uF 25V', 'C0805', 'C15850', 0.0773, (119.38, 190.5),
     {'1': 'VM', '2': 'GND'}, 'CL21A106KAYNNNE'),
    ('C3', 'Device:C', '100nF', 'C0402', 'C1525', 0.006, (134.62, 190.5),
     {'1': 'VM', '2': 'GND'}, 'CL05B104KO5NNNC'),
    ('D4', 'Device:D_Zener', 'SMF5.0A', 'SOD123F', 'C19077497', 0.0284, (152.4, 190.5),
     {'1': 'VM', '2': 'GND'}, 'SMF5.0A'),
    # --- DRV8833 + string terminals + string ESD ---------------------------------------------------------------------
    ('U1', 'Driver_Motor:DRV8833PWP', 'DRV8833PWPR', 'HTSSOP16', 'C50506', 0.6524, (215.9, 190.5),
     {'1': 'nSLEEP', '11': 'VCP', '3': 'AISEN', '6': 'BISEN', '16': 'AIN1', '15': 'AIN2', '9': 'BIN1',
      '10': 'BIN2', '13': 'GND', '17': 'GND', '14': 'VINT', '12': 'VM', '8': 'nFAULT',
      '2': 'AOUT1', '4': 'AOUT2', '7': 'BOUT1', '5': 'BOUT2'}, 'DRV8833PWPR'),
    # current chopping: I_trip = 200 mV (160-240) / 0.68R = 294 mA (235-353) per bridge
    ('R17', 'Device:R', '0R68 1% 0805 250mW', 'R0805', 'C912570', 0.0101, (198.12, 228.6),
     {'1': 'AISEN', '2': 'GND'}, 'RL10FTNR680'),
    ('R18', 'Device:R', '0R68 1% 0805 250mW', 'R0805', 'C912570', 0.0101, (210.82, 228.6),
     {'1': 'BISEN', '2': 'GND'}, 'RL10FTNR680'),
    ('C4', 'Device:C', '10nF 50V', 'C0402', 'C15195', 0.0035, (172.72, 182.88),
     {'1': 'VCP', '2': 'VM'}, 'CL05B103KB5NNNC'),
    ('C5', 'Device:C', '2.2uF', 'C0402', 'C12530', 0.0078, (172.72, 205.74),
     {'1': 'VINT', '2': 'GND'}, 'CL05A225MQ5NSNC'),
    ('R3', 'Device:R', '100k', 'R0402', 'C25741', 0.004, (160.02, 205.74),
     {'1': 'nSLEEP', '2': 'GND'}, '0402WGF1003TCE'),
    # one 4-pole 2.54 mm rising-clamp screw terminal (Dinkle DB125 = Phoenix MPT 0,5 footprint), pin 1 at the top
    ('J4', 'Connector:Screw_Terminal_01x04', 'STRINGS B2 B1 A2 A1', 'TB254', 'C918122', 0.2803, (279.4, 190.5),
     {'1': 'BOUT2', '2': 'BOUT1', '3': 'AOUT2', '4': 'AOUT1'}, 'DB125-2.54-4P-GN-S'),
    ('U5', 'Power_Protection:SRV05-4', 'SRV05-4', 'SOT236', 'C2972082', 0.0362, (243.84, 233.68),
     {'1': 'AOUT1', '3': 'AOUT2', '4': 'BOUT1', '6': 'BOUT2', '5': 'VM', '2': 'GND'}, 'SRV05-4'),
] + [('TP%d' % i, 'Connector:TestPoint', lbl, 'TP1', '', None, (309.88 + 12.7 * ((i - 1) % 5), 165.1 + 17.78 * ((i - 1) // 5)),
      {'1': net}, 'PCB pad') for i, (net, lbl) in enumerate(
    [('VBUS', 'VBUS'), ('BAT_P', 'BAT'), ('3V3', '3V3'), ('VM', 'VM'), ('GND', 'GND'),
     ('SWDIO', 'SWDIO'), ('SWCLK', 'SWCLK'), ('nRESET', 'RST'), ('NTC_SENSE', 'NTC')], 1)] + [
    ('H1', 'Mechanical:MountingHole', 'M2', 'M2', '', None, (309.88, 220.98), {}, 'M2 hole'),
    ('H2', 'Mechanical:MountingHole', 'M2', 'M2', '', None, (325.12, 220.98), {}, 'M2 hole'),
]

# PWR_FLAGs: nets fed only through passive pins (connectors / FETs / fuse / module) or the DRV's own VINT regulator.
FLAGS = [('GND', (25.4, 30.48)), ('VINT', (185.42, 215.9)), ('BAT_P', (167.64, 45.72)), ('3V3', (264.16, 40.64)),
         ('BAT_IN', (38.1, 30.48)), ('BAT_RP', (63.5, 30.48))]

TEXTS = [
    ((20.32, 17.78), 'BATTERY IN: REVERSE POLARITY, 2S / OVERVOLTAGE CUT-OFF, PTC. J3 JST-PH: pin 1 = BAT-, pin 2 = BAT+.\n'
     'Q1 = reverse-polarity guard (gate to GND: a correct cell enhances it, ~60 mOhm, both directions; reversed = off).\n'
     'U6 XC61CC4502 (4.5 V detector, CMOS push-pull, active low, 0.7 uA, 0.7-10 V) drives Q2: VIN < 4.5 V -> OUT low ->\n'
     'Q2 on; VIN > 4.5 V + 5 % hysteresis (~4.73 V) -> OUT = VIN -> Q2 off. 1S (<= 4.35 V) passes, 2S (>= 6 V) is blocked.\n'
     'C6 holds Q2 Vgs = 0 at plug-in (2S never conducts during U6 30 us response); R1 x C6 = 100 ms soft start for 1S.\n'
     'F1 1.5 A PTC (after the OVP: it never sees 2S) feeds BAT_P = XIAO BAT+ pad (nPM1300 VBAT) + the boost.\n'
     'TH1 10k NTC by the cell: R2 from NTC_EN (P3.09) -> NTC_SENSE (D8/A6). Firmware blocks charging < 0 C / > 45 C.'),
    ((190.5, 17.78), 'XIAO nRF54LM20A SOLDERED FLAT (castellated + underside pads, reflowed).\n'
     'Its nPM1300 charges the cell (32-800 mA, set over TWI), makes 3V3, and is the fuel gauge.\n'
     'SHPHLD (pad 43) = ship-mode wake: POWER button. VBUS (pin 14) = test point only.\n'
     'SWD (pads 32/33/34) -> test pads. Unused pads (NFC, SAMD11, D12-D27) left open.\n'
     'External 2.4 GHz antenna on the module IPEX4 connector (keep-out under the module RF end).'),
    ((294.64, 22.86), 'POWER = SW1 to SHPHLD: press to leave ship mode (on). Firmware: hold 3 s -> ship mode (off,\n'
     '< 1 uA board + module); USB still wakes and charges. D1 lets firmware read the button on D7\n'
     '(internal pull-up; SHPHLD sits at VBAT, D1 reverse-biased when released).\n'
     'PAIR = SW2 on D0 (internal pull-up). Status LED red on D1.'),
    ((20.32, 147.32), 'VM = 4.71 V BOOST FROM BAT_P, ON ONLY WHILE LIT. U2 TPS61023: VOUT = 0.595 x (1 + 470k/68k) = 4.71 V\n'
     '(fresh 3xAA), true output disconnect when EN low (0.1 uA). BOOST_EN = D2 + R10 pull-down.\n'
     'D4 SMF5.0A TVS on VM. VM = 0 V when off, so the TVS and string ESD draw nothing at idle.\n'
     'The cell runs the strings directly (not through the nPM1300): firmware cuts the lights at 3.3 V (nPM1300 ADC).'),
    ((165.1, 147.32), 'DRV8833: VM 10 uF + 100 nF, VCP 10 nF to VM, VINT 2.2 uF. xISEN -> R17/R18 0R68 to GND: chopping\n'
     'at 200 mV / 0.68R = 294 mA per bridge (235-353 mA). nSLEEP pulled down (R3). nFAULT open drain (D8 pull-up).\n'
     'U5 SRV05-4 ESD on A1 A2 B1 B2. J4 = 4-pole 2.54 mm screw terminal, top to bottom B2 B1 A2 A1.\n'
     '2-wire: A1+A2 or B1+B2. 3-wire: COM = A1, SETS = B1 + B2.'),
    ((304.8, 152.4), 'TEST POINTS (bring-up, SWD) + 2x M2 HOLES (right end).'),
]

# (ref dx, dy, value dx, dy, justify) per symbol, so text clears the pin labels
TEXTPOS = {
    'Device:R': (2.54, -1.27, 2.54, 1.27, 'left'), 'Device:C': (2.54, -1.27, 2.54, 1.27, 'left'),
    'Device:L': (2.54, -1.27, 2.54, 1.27, 'left'),
    'Device:Polyfuse': (2.54, -1.27, 2.54, 1.27, 'left'), 'Device:Thermistor_NTC': (3.81, -1.27, 3.81, 1.27, 'left'),
    'Transistor_FET:Q_PMOS_GSD': (6.35, -1.27, 6.35, 1.27, 'left'),
    'Device:LED': (0, -3.81, 0, 3.81, ''), 'Device:D_Zener': (0, -3.81, 0, 3.81, ''), 'Device:D': (0, -3.81, 0, 3.81, ''),
    'Connector_Generic:Conn_01x02': (0, -3.81, 0, 5.08, ''), 'Connector:Screw_Terminal_01x02': (0, -3.81, 0, 5.08, ''), 'Connector:Screw_Terminal_01x04': (0, -6.35, 0, 7.62, ''),
    'Switch:SW_Push': (0, -3.81, 0, 3.81, ''), 'Driver_Motor:DRV8833PWP': (-10.16, -19.05, 0, 21.59, ''),
    'power:PWR_FLAG': (0, -6.35, 0, -5.08, ''),
    'string-light-driver:TPS61023': (2.54, -11.43, 8.89, 8.89, 'left'),
    'string-light-driver:XC61CC': (0, -7.62, 0, 7.62, ''),
    'string-light-driver:XIAO_nRF54LM20A': (0, -33.02, 0, 33.02, ''),
    'Power_Protection:SRV05-4': (6.35, -10.16, 6.35, 10.16, 'left'),
    'Connector:TestPoint': (0, -3.81, 0, 3.81, ''),
    'Mechanical:MountingHole': (0, -3.81, 0, 3.81, ''),
}


def _pin(kind, x, y, ang, name, num, length=2.54):
    return ('\t\t\t(pin %s line (at %.2f %.2f %d) (length %.2f)\n\t\t\t\t(name "%s" (effects (font (size 1.27 1.27))))\n'
            '\t\t\t\t(number "%s" (effects (font (size 1.27 1.27))))\n\t\t\t)\n' % (kind, x, y, ang, length, name, num))


def _sym(name, ref, value, fp, desc, rect, pins):
    (x0, y0), (x1, y1) = rect
    return ('\t(symbol "%s"\n\t\t(pin_names (offset 1.016))\n\t\t(exclude_from_sim no)\n\t\t(in_bom yes)\n\t\t(on_board yes)\n'
            '\t\t(property "Reference" "%s" (at %.2f %.2f 0) (effects (font (size 1.27 1.27))))\n'
            '\t\t(property "Value" "%s" (at %.2f %.2f 0) (effects (font (size 1.27 1.27))))\n'
            '\t\t(property "Footprint" "%s" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))\n'
            '\t\t(property "Datasheet" "" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))\n'
            '\t\t(property "Description" "%s" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))\n'
            '\t\t(symbol "%s_0_1"\n\t\t\t(rectangle (start %.2f %.2f) (end %.2f %.2f) (stroke (width 0.254) (type default)) '
            '(fill (type background)))\n\t\t)\n\t\t(symbol "%s_1_1"\n%s\t\t)\n\t\t(embedded_fonts no)\n\t)\n'
            % (name, ref, x0, y0 + 1.27, value, x0, y1 - 1.27, fp, desc, name, x0, y0, x1, y1, name, ''.join(pins)))


def write_symbols():
    """lib/string-light-driver.kicad_sym: TPS61023 (as v0.3), XC61CC detector, XIAO nRF54LM20A module (46 pads)."""
    old = open(os.path.join(HERE, 'v0.3', 'lib', 'string-light-driver.kicad_sym')).read()
    tps = '\t' + sexp.block(old, 'TPS61023') + '\n'
    xc = _sym('XC61CC', 'U', 'XC61CC', FP['SOT23'], 'Torex XC61C CMOS-output voltage detector, active low, SOT-23 '
              '(1 VOUT, 2 VSS, 3 VIN)', ((-5.08, 5.08), (5.08, -5.08)),
              [_pin('power_in', -7.62, 2.54, 0, 'VIN', '3'), _pin('power_in', 0, -7.62, 90, 'VSS', '2'),
               _pin('output', 7.62, 2.54, 180, 'VOUT', '1')])
    nums = sorted(XIAO_PADS, key=int)
    left, right = nums[:23], nums[23:]
    pins = []
    for i, n in enumerate(left):
        pins.append(_pin('passive', -17.78, 27.94 - 2.54 * i, 0, XIAO_PADS[n][0], n))
    for i, n in enumerate(right):
        pins.append(_pin('passive', 17.78, 27.94 - 2.54 * i, 180, XIAO_PADS[n][0], n))
    xiao = _sym('XIAO_nRF54LM20A', 'MOD', 'XIAO_nRF54LM20A', FP['XIAO'], 'Seeed XIAO nRF54LM20A, soldered flat (SMD)',
                ((-15.24, 30.48), (15.24, -30.48)), pins)
    with open(os.path.join(HERE, 'lib', 'string-light-driver.kicad_sym'), 'w') as f:
        f.write('(kicad_symbol_lib\n\t(version 20241209)\n\t(generator "gen_sch.py")\n\t(generator_version "9.0")\n'
                + tps + xc + xiao + ')\n')


def lib_block(lib_id):
    lib, name = lib_id.split(':')
    path = os.path.join(HERE, 'lib', lib + '.kicad_sym') if lib == 'string-light-driver' else os.path.join(SYMDIR, lib + '.kicad_sym')
    text = open(path).read()
    blk = sexp.block(text, name)
    while '(extends' in blk:      # derived symbol: inline the parent's graphics + pins under this name
        parent = blk.split('(extends "', 1)[1].split('"', 1)[0]
        blk = sexp.block(text, parent).replace('(symbol "%s' % parent, '(symbol "%s' % name)
    return blk.replace('(symbol "%s"' % name, '(symbol "%s"' % lib_id, 1)


def q(s):
    return '"' + s.replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n') + '"'


def label(net, x, y, pin_angle, key):
    # Pin angle = direction from the connection point into the symbol; the label points away from it.
    ang = {0: 180, 180: 0, 90: 270, 270: 90}[pin_angle]
    just = 'right' if ang in (180, 270) else 'left'
    return ('\t(label %s (at %.2f %.2f %d) (fields_autoplaced yes)\n\t\t(effects (font (size 1.27 1.27)) (justify %s bottom))\n'
            '\t\t(uuid "%s")\n\t)\n' % (q(net), x, y, ang, just, uid('lbl', key)))


def prop(name, value, x, y, hide=False, just=''):
    h = ' (hide yes)' if hide else ''
    j = ' (justify %s)' % just if just else ''
    return '\t\t(property %s %s (at %.2f %.2f 0) (effects (font (size 1.27 1.27))%s%s))\n' % (q(name), q(value), x, y, j, h)




def symbol_inst(ref, lib_id, value, fp, x, y, pinnums, extra, in_bom=True):
    s = ('\t(symbol (lib_id %s) (at %.2f %.2f 0) (unit 1) (exclude_from_sim no) (in_bom %s) (on_board yes) (dnp no)\n'
         '\t\t(uuid "%s")\n' % (q(lib_id), x, y, 'yes' if in_bom else 'no', uid('sym', ref)))
    rx, ry, vx, vy, j = TEXTPOS[lib_id]
    s += prop('Reference', ref, x + rx, y + ry, hide=ref.startswith('#'), just=j)
    s += prop('Value', value, x + vx, y + vy, just=j)
    s += prop('Footprint', fp, x, y, hide=True)
    s += prop('Datasheet', '~', x, y, hide=True)
    s += prop('Description', '', x, y, hide=True)
    for k, v in extra:
        s += prop(k, v, x, y, hide=True)
    for n in pinnums:
        s += '\t\t(pin %s (uuid "%s"))\n' % (q(n), uid('pin', ref, n))
    s += ('\t\t(instances (project %s (path "/%s" (reference %s) (unit 1))))\n\t)\n' % (q(PROJECT), ROOT, q(ref)))
    return s


def main():
    write_symbols()
    libs, body = {}, []
    for ref, lib_id, value, fpk, lcsc, price, (x, y), nets, mpn in PARTS:
        blk = libs.setdefault(lib_id, lib_block(lib_id))
        pins = {p[0]: p for p in sexp.pins(blk)}
        assert set(nets) == set(pins), (ref, sorted(pins), sorted(nets))
        done = set()
        for num, net in nets.items():
            _, _, _, px, py, pa = pins[num]
            cx, cy = round(x + px, 2), round(y - py, 2)
            if (cx, cy) in done:      # stacked pins (DRV GND + exposed pad)
                continue
            done.add((cx, cy))
            if net is None:
                body.append('\t(no_connect (at %.2f %.2f) (uuid "%s"))\n' % (cx, cy, uid('nc', ref, num)))
            else:
                body.append(label(net, cx, cy, pa, (ref, num)))
        extra = [('LCSC', lcsc), ('MPN', mpn), ('Price_USD_q100', '%.4f' % price)] if price is not None else [('MPN', mpn)]
        body.append(symbol_inst(ref, lib_id, value, FP[fpk], x, y, list(pins), extra, in_bom=price is not None))
    flag = 'power:PWR_FLAG'
    libs[flag] = lib_block(flag)
    for i, (net, (x, y)) in enumerate(FLAGS, 1):
        body.append(label(net, x, y, 90, ('flg', net)))
        body.append(symbol_inst('#FLG%02d' % i, flag, 'PWR_FLAG', '', x, y, ['1'], [], in_bom=False))
    for i, ((x, y), t) in enumerate(TEXTS):
        body.append('\t(text %s (exclude_from_sim no) (at %.2f %.2f 0)\n\t\t(effects (font (size 1.0 1.0)) (justify left top))\n'
                    '\t\t(uuid "%s")\n\t)\n' % (q(t), x, y, uid('txt', i)))

    out = ['(kicad_sch\n\t(version 20250114)\n\t(generator "gen_sch.py")\n\t(generator_version "9.0")\n',
           '\t(uuid "%s")\n\t(paper "A3")\n' % ROOT,
           '\t(title_block\n\t\t(title "String Light Driver v0.4 (XIAO nRF54LM20A, soldered flat)")\n\t\t(date "2026-12-03")\n'
           '\t\t(rev "0.4")\n\t\t(comment 1 "Generated by gen_sch.py: edit the script, not this file")\n\t)\n',
           '\t(lib_symbols\n']
    for blk in libs.values():
        out.append('\t\t' + blk.replace('\n', '\n\t') + '\n')
    out.append('\t)\n')
    out += body
    out.append('\t(sheet_instances (path "/" (page "1")))\n\t(embedded_fonts no)\n)\n')
    with open(os.path.join(HERE, PROJECT + '.kicad_sch'), 'w') as f:
        f.write(''.join(out))
    print('wrote', PROJECT + '.kicad_sch,', len(PARTS), 'parts')


def write_bom():
    """bom.csv: grouped BOM with LCSC numbers, JLC library type and unit prices @5 / @100 boards (prices.json from
    prices.py; falls back to the @100 price in PARTS). The XIAO module is listed with Seeed's unit price."""
    import csv
    import collections
    import json
    pj = os.path.join(HERE, 'prices.json')
    P = json.load(open(pj)) if os.path.exists(pj) else {}
    rows = collections.OrderedDict()
    for ref, lib, val, fpk, lcsc, price, xy, nets, mpn in PARTS:
        if price is not None:
            rows.setdefault((val, FP[fpk], lcsc, mpn, price), []).append(ref)
    key = lambda r: (r.rstrip('0123456789'), int(r[len(r.rstrip('0123456789')):]))
    tot = {5: 0.0, 100: 0.0}
    n = 0
    with open(os.path.join(HERE, 'bom.csv'), 'w', newline='') as f:
        w = csv.writer(f, quoting=csv.QUOTE_ALL)
        w.writerow(['Ref', 'Value', 'Footprint', 'LCSC', 'JLC type', 'MPN', 'Qty', 'Unit USD @5 boards', 'Unit USD @100 boards'])
        for (val, fp, lcsc, mpn, price), refs in sorted(rows.items(), key=lambda kv: key(min(kv[1], key=key))):
            refs.sort(key=key)
            q = len(refs)
            p = P.get(lcsc, {})
            # price break by the parts actually bought: qty per board x boards
            u5 = p.get('price', {}).get(str(5 * q)) if p else None
            u5 = u5 if u5 is not None else (p.get('p5', price) if p else price)
            u100 = p.get('p100', price) if p else price
            if not lcsc:
                u5, u100 = price, price
            w.writerow([','.join(refs), val, fp, lcsc, p.get('type', '' if not lcsc else '?'), mpn, q, '%.4f' % u5, '%.4f' % u100])
            tot[5] += u5 * q; tot[100] += u100 * q; n += q
    print('bom.csv: %d parts on %d lines, US$%.2f per board @5, US$%.2f @100 (parts incl. XIAO, excl. PCB/assembly fees)'
          % (n, len(rows), tot[5], tot[100]))


if __name__ == '__main__':
    main()
    write_bom()
