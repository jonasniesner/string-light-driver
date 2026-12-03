#!/usr/bin/env python3
"""Generate string-light-driver.kicad_sch (schematic source of truth = this file).

Every pin gets a net label at its connection point (no wires): readable per block, and the
netlist is exactly the PARTS table below. Re-run after edits, then ERC:
    python3 gen_sch.py && kicad-cli sch erc --exit-code-violations string-light-driver.kicad_sch
"""
import os
import uuid

import sexp

HERE = os.path.dirname(os.path.abspath(__file__))
SYMDIR = '/usr/share/kicad/symbols'
PROJECT = 'string-light-driver'
ROOT = str(uuid.uuid5(uuid.NAMESPACE_URL, 'string-light-driver/root'))


def uid(*k):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, 'string-light-driver/' + '/'.join(map(str, k))))


FP = {
    'R0603': 'Resistor_SMD:R_0603_1608Metric',
    'R0805': 'Resistor_SMD:R_0805_2012Metric',
    'R0402': 'Resistor_SMD:R_0402_1005Metric',
    'C0402': 'Capacitor_SMD:C_0402_1005Metric',
    'C0603': 'Capacitor_SMD:C_0603_1608Metric',
    'C0805': 'Capacitor_SMD:C_0805_2012Metric',
    'LED0603': 'LED_SMD:LED_0603_1608Metric',
    'SOD123F': 'Diode_SMD:D_SOD-123F',
    'SOT23': 'Package_TO_SOT_SMD:SOT-23',
    'SOT236': 'Package_TO_SOT_SMD:SOT-23-6',
    'TSOT235': 'Package_TO_SOT_SMD:TSOT-23-5',
    'SOT563': 'Package_TO_SOT_SMD:SOT-563',
    'QFN16': 'Package_DFN_QFN:VQFN-16-1EP_3x3mm_P0.5mm_EP1.6x1.6mm',
    'F1206': 'Fuse:Fuse_1206_3216Metric',
    'L3015': 'Inductor_SMD:L_Changjiang_FNR3015S',
    'HTSSOP16': 'string-light-driver:HTSSOP-16-1EP_4.4x5mm_P0.65mm_EP2.46x5mm_Mask2.46x2.31mm',
    'SOCK7': 'Connector_PinSocket_2.54mm:PinSocket_1x07_P2.54mm_Vertical',
    'JSTPH': 'Connector_JST:JST_PH_B2B-PH-SM4-TB_1x02-1MP_P2.00mm_Vertical',
    'TB35': 'string-light-driver:TerminalBlock_KF350-3.5-2P_Stackable',
    'MSK12': 'Button_Switch_SMD:SW_SPDT_PCM12',
    'XIAOM': 'string-light-driver:XIAO_ESP32C6_Model',
    'SJ': 'Jumper:SolderJumper-2_P1.3mm_Bridged_RoundedPad1.0x1.5mm',
    'TP1': 'TestPoint:TestPoint_Pad_D1.0mm',
    'TP15': 'TestPoint:TestPoint_Pad_D1.5mm',
    'M2': 'MountingHole:MountingHole_2.2mm_M2',
}

# ref, lib_id, value, footprint, LCSC, USD each @100 (JLC/LCSC, 2026-12-02), (x, y), {pin: net}, MPN
# price None = not a BOM line (PCB-only: test pads, solder jumper, holes, the 3D-only XIAO)
PARTS = [
    # --- Battery input: reverse-polarity FET, soft power switch, NTC by the cell ------------------
    ('J3', 'Connector_Generic:Conn_01x02', 'BAT JST-PH', 'JSTPH', 'C160352', 0.1721, (35.56, 50.8),
     {'1': 'GND', '2': 'BAT_IN'}, 'JST B2B-PH-SM4-TB (vertical, top entry)'),
    ('Q1', 'Transistor_FET:Q_PMOS_GSD', 'AO3401A', 'SOT23', 'C15127', 0.0596, (60.96, 50.8),
     {'1': 'GND', '3': 'BAT_IN', '2': 'BAT_P'}, 'AO3401A'),
    ('Q2', 'Transistor_FET:Q_PMOS_GSD', 'AO3401A', 'SOT23', 'C15127', 0.0596, (91.44, 50.8),
     {'1': 'PWR_G', '2': 'BAT_P', '3': 'VBAT_SW'}, 'AO3401A'),
    ('R8', 'Device:R', '1M', 'R0402', 'C26083', 0.0011, (76.2, 71.12),
     {'1': 'BAT_P', '2': 'PWR_G'}, '0402WGF1004TCE'),
    ('SW1', 'Switch:SW_SPDT', 'POWER', 'MSK12', 'C431540', 0.0463, (101.6, 76.2),
     {'2': 'GND', '1': 'PWR_G', '3': 'SW_SENSE'}, 'MSK12C02'),
    ('Q4', 'Transistor_FET:Q_NMOS_GSD', '2N7002', 'SOT23', 'C8545', 0.0155, (60.96, 81.28),
     {'1': 'XIAO_5V', '3': 'PWR_G', '2': 'GND'}, '2N7002'),
    ('TH1', 'Device:Thermistor_NTC', '10k B3380', 'R0402', 'C77131', 0.0201, (35.56, 81.28),
     {'1': 'TS', '2': 'GND'}, 'NCP15XH103F03RC'),
    ('C9', 'Device:C', '4.7uF', 'C0603', 'C19666', 0.0209, (124.46, 50.8),
     {'1': 'VBAT_SW', '2': 'GND'}, 'CL10A475KO8NNNC'),
    # --- XIAO ESP32-C6 sockets, 3V3 injection jumper, fallback pads -------------------------------
    ('J1', 'Connector:Conn_01x07_Socket', 'XIAO pins 1-7', 'SOCK7', 'C54876729', 0.1145, (190.5, 50.8),
     {'1': 'AIN1', '2': 'AIN2', '3': 'VBAT_SENSE', '4': 'nSLEEP', '5': 'BIN1', '6': 'BIN2', '7': 'STATUS_LED'},
     'PM2.54-1x7PZZ-H8.5'),
    ('J2', 'Connector:Conn_01x07_Socket', 'XIAO pins 8-14', 'SOCK7', 'C54876729', 0.1145, (246.38, 50.8),
     {'1': 'BOOST_CTL', '2': 'nFAULT', '3': 'SW_SENSE', '4': 'USB_SENSE', '5': '3V3', '6': 'GND', '7': 'XIAO_5V'},
     'PM2.54-1x7PZZ-H8.5'),
    ('MOD1', 'string-light-driver:XIAO_Model', 'XIAO ESP32-C6 (3D only)', 'XIAOM', '', None, (218.44, 81.28), {}, 'Seeed 113991254'),
    ('JP1', 'Jumper:SolderJumper_2_Bridged', '3V3 INJ (closed)', 'SJ', '', None, (269.24, 60.96),
     {'1': '3V3_LDO', '2': '3V3'}, 'PCB solder jumper'),
    ('C13', 'Device:C', '10uF 25V', 'C0805', 'C15850', 0.0773, (284.48, 71.12),
     {'1': '3V3', '2': 'GND'}, 'CL21A106KAYNNNE'),
    ('TP10', 'Connector:TestPoint', 'VSYS_BAT_ALT+', 'TP15', '', None, (190.5, 91.44),
     {'1': 'VSYS'}, 'PCB pad'),
    ('TP11', 'Connector:TestPoint', 'VSYS_BAT_ALT-', 'TP15', '', None, (205.74, 91.44),
     {'1': 'GND'}, 'PCB pad'),
    # --- USB input + BQ24072 power-path charger ------------------------------------------------------
    ('F1', 'Device:Polyfuse', '0.75A PTC', 'F1206', 'C7542951', 0.0382, (25.4, 170.18),
     {'1': 'XIAO_5V', '2': 'VBUS_F'}, '1206L075/16NR'),
    ('C8', 'Device:C', '1uF 25V', 'C0402', 'C52923', 0.0143, (35.56, 170.18),
     {'1': 'VBUS_F', '2': 'GND'}, 'CL05A105KA5NQNC'),
    ('R13', 'Device:R', '1.8k', 'R0402', 'C25871', 0.0011, (45.72, 170.18),
     {'1': 'ISET', '2': 'GND'}, '0402WGF1801TCE'),
    ('R14', 'Device:R', '1.5k', 'R0402', 'C25867', 0.0011, (76.2, 170.18),
     {'1': 'ILIM', '2': 'GND'}, '0402WGF1501TCE'),
    ('U3', 'Battery_Management:BQ24072RGT', 'BQ24072RGTR', 'QFN16', 'C140288', 0.6703, (60.96, 137.16),
     {'13': 'VBUS_F', '17': 'GND', '8': 'GND', '10': 'VSYS', '11': 'VSYS', '2': 'VBAT_SW', '3': 'VBAT_SW',
      '1': 'TS', '7': 'USB_SENSE', '9': 'CHG_K', '15': 'GND', '4': 'GND', '14': None, '6': 'VBUS_F',
      '5': 'GND', '12': 'ILIM', '16': 'ISET'}, 'BQ24072RGTR'),
    ('C10', 'Device:C', '10uF 25V', 'C0805', 'C15850', 0.0773, (93.98, 137.16),
     {'1': 'VSYS', '2': 'GND'}, 'CL21A106KAYNNNE'),
    ('C1', 'Device:C', '10uF 25V', 'C0805', 'C15850', 0.0773, (104.14, 137.16),
     {'1': 'VSYS', '2': 'GND'}, 'CL21A106KAYNNNE'),
    # --- RT9080 3.3 V LDO: VSYS -> XIAO 3V3 pin (via JP1) ---------------------------------------------
    ('U4', 'Regulator_Linear:AP2204K-1.5', 'RT9080-33GJ5', 'TSOT235', 'C841192', 0.0986, (144.78, 132.08),
     {'1': 'VSYS', '3': 'VSYS', '2': 'GND', '4': None, '5': '3V3_LDO'}, 'RT9080-33GJ5'),
    ('C11', 'Device:C', '1uF 25V', 'C0402', 'C52923', 0.0143, (129.54, 152.4),
     {'1': 'VSYS', '2': 'GND'}, 'CL05A105KA5NQNC'),
    ('C12', 'Device:C', '1uF 25V', 'C0402', 'C52923', 0.0143, (160.02, 152.4),
     {'1': '3V3_LDO', '2': 'GND'}, 'CL05A105KA5NQNC'),
    # --- 5 V boost: VSYS -> VM, on whenever lit (USB or battery) -------------------------------------
    ('U2', 'string-light-driver:TPS61023', 'TPS61023DRLR', 'SOT563', 'C919459', 0.2154, (60.96, 220.98),
     {'3': 'VSYS', '2': 'BOOST_CTL', '5': 'BST_SW', '6': 'VM', '1': 'BST_FB', '4': 'GND'}, 'TPS61023DRLR'),
    ('L1', 'Device:L', '1uH 2.5A', 'L3015', 'C167743', 0.0376, (40.64, 213.36),
     {'1': 'VSYS', '2': 'BST_SW'}, 'FNR3015S1R0MT'),
    # VM = 0.595 x (1 + 470k/68k) = 4.71 V (TI VREF 580-610 mV: 4.59-4.83 V; ~4.75 V in light-load PFM): a fresh 3xAA pack
    ('R11', 'Device:R', '470k', 'R0402', 'C25790', 0.0012, (86.36, 213.36),
     {'1': 'VM', '2': 'BST_FB'}, '0402WGF4703TCE'),
    ('R12', 'Device:R', '68k', 'R0402', 'C36871', 0.0012, (86.36, 233.68),
     {'1': 'BST_FB', '2': 'GND'}, '0402WGF6802TCE'),
    ('R10', 'Device:R', '100k', 'R0402', 'C25741', 0.004, (40.64, 241.3),
     {'1': 'BOOST_CTL', '2': 'GND'}, '0402WGF1003TCE'),
    ('C7', 'Device:C', '10uF 25V', 'C0805', 'C15850', 0.0773, (104.14, 220.98),
     {'1': 'VM', '2': 'GND'}, 'CL21A106KAYNNNE'),
    ('C2', 'Device:C', '10uF 25V', 'C0805', 'C15850', 0.0773, (119.38, 220.98),
     {'1': 'VM', '2': 'GND'}, 'CL21A106KAYNNNE'),
    ('C3', 'Device:C', '100nF', 'C0402', 'C1525', 0.006, (134.62, 220.98),
     {'1': 'VM', '2': 'GND'}, 'CL05B104KO5NNNC'),
    ('D4', 'Device:D_Zener', 'SMF5.0A', 'SOD123F', 'C19077497', 0.0284, (152.4, 220.98),
     {'1': 'VM', '2': 'GND'}, 'SMF5.0A'),
    # --- DRV8833 + string terminals + string ESD -----------------------------------------------------
    ('U1', 'Driver_Motor:DRV8833PWP', 'DRV8833PWPR', 'HTSSOP16', 'C50506', 0.6524, (215.9, 139.7),
     {'1': 'nSLEEP', '11': 'VCP', '3': 'AISEN', '6': 'BISEN', '16': 'AIN1', '15': 'AIN2', '9': 'BIN1',
      '10': 'BIN2', '13': 'GND', '17': 'GND', '14': 'VINT', '12': 'VM', '8': 'nFAULT',
      '2': 'AOUT1', '4': 'AOUT2', '7': 'BOUT1', '5': 'BOUT2'}, 'DRV8833PWPR'),
    # current chopping (safety net): I_trip = 200 mV (160-240) / 0.68R = 294 mA (235-353) per bridge; 0805 250 mW (~85 mW worst case)
    ('R17', 'Device:R', '0R68 1% 0805 250mW', 'R0805', 'C912570', 0.0101, (198.12, 170.18),
     {'1': 'AISEN', '2': 'GND'}, 'RL10FTNR680'),
    ('R18', 'Device:R', '0R68 1% 0805 250mW', 'R0805', 'C912570', 0.0101, (210.82, 170.18),
     {'1': 'BISEN', '2': 'GND'}, 'RL10FTNR680'),
    ('C4', 'Device:C', '10nF 50V', 'C0402', 'C15195', 0.0035, (172.72, 134.62),
     {'1': 'VCP', '2': 'VM'}, 'CL05B103KB5NNNC'),
    ('C5', 'Device:C', '2.2uF', 'C0402', 'C12530', 0.0078, (172.72, 157.48),
     {'1': 'VINT', '2': 'GND'}, 'CL05A225MQ5NSNC'),
    ('R3', 'Device:R', '100k', 'R0402', 'C25741', 0.004, (160.02, 157.48),
     {'1': 'nSLEEP', '2': 'GND'}, '0402WGF1003TCE'),
    ('J4', 'Connector:Screw_Terminal_01x02', 'OUT A (A1 A2)', 'TB35', 'C474892', 0.097, (279.4, 142.24),
     {'1': 'AOUT1', '2': 'AOUT2'}, 'KF350-3.5-2P'),
    ('J5', 'Connector:Screw_Terminal_01x02', 'OUT B (B1 B2)', 'TB35', 'C474892', 0.097, (279.4, 154.94),
     {'1': 'BOUT1', '2': 'BOUT2'}, 'KF350-3.5-2P'),
    ('U5', 'Power_Protection:SRV05-4', 'SRV05-4', 'SOT236', 'C2972082', 0.0362, (231.14, 195.58),
     {'1': 'AOUT1', '3': 'AOUT2', '4': 'BOUT1', '6': 'BOUT2', '5': 'VM', '2': 'GND'}, 'SRV05-4'),
    # --- Sensing, status + charge LEDs ---------------------------------------------------------------
    ('R1', 'Device:R', '1M', 'R0402', 'C26083', 0.0011, (322.58, 50.8),
     {'1': 'VBAT_SW', '2': 'VBAT_SENSE'}, '0402WGF1004TCE'),
    ('R2', 'Device:R', '1M', 'R0402', 'C26083', 0.0011, (322.58, 83.82),
     {'1': 'VBAT_SENSE', '2': 'GND'}, '0402WGF1004TCE'),
    ('C6', 'Device:C', '100nF', 'C0402', 'C1525', 0.006, (337.82, 83.82),
     {'1': 'VBAT_SENSE', '2': 'GND'}, 'CL05B104KO5NNNC'),
    ('R15', 'Device:R', '100k', 'R0402', 'C25741', 0.004, (360.68, 66.04),
     {'1': '3V3', '2': 'USB_SENSE'}, '0402WGF1003TCE'),
    ('R7', 'Device:R', '1k', 'R0402', 'C11702', 0.0011, (322.58, 124.46),
     {'1': 'STATUS_LED', '2': 'LED_A'}, '0402WGF1001TCE'),
    ('D2', 'Device:LED', 'RED', 'LED0603', 'C2286', 0.0073, (340.36, 132.08),
     {'1': 'GND', '2': 'LED_A'}, 'KT-0603R'),
    ('R16', 'Device:R', '1k', 'R0402', 'C11702', 0.0011, (360.68, 124.46),
     {'1': 'VBUS_F', '2': 'CHG_A'}, '0402WGF1001TCE'),
    ('D3', 'Device:LED', 'GREEN CHG', 'LED0603', 'C12624', 0.0122, (378.46, 132.08),
     {'1': 'CHG_K', '2': 'CHG_A'}, 'KT-0603G'),
    # --- Test points + mounting holes (PCB only) ----------------------------------------------------
] + [('TP%d' % i, 'Connector:TestPoint', lbl, 'TP1', '', None, (309.88 + 12.7 * ((i - 1) % 5), 175.26 + 15.24 * ((i - 1) // 5)),
      {'1': net}, 'PCB pad') for i, (net, lbl) in enumerate(
    [('XIAO_5V', 'VBUS'), ('VSYS', 'VSYS'), ('VBAT_SW', 'VBAT'), ('3V3', '3V3'), ('VM', 'VM'),
     ('GND', 'GND'), ('BST_SW', 'SW'), ('STATUS_LED', 'TX'), ('BOOST_CTL', 'RX')], 1)] + [
    ('H1', 'Mechanical:MountingHole', 'M2', 'M2', '', None, (309.88, 218.44), {}, 'M2 hole'),
    ('H2', 'Mechanical:MountingHole', 'M2', 'M2', '', None, (325.12, 218.44), {}, 'M2 hole'),
    ('H3', 'Mechanical:MountingHole', 'M2', 'M2', '', None, (340.36, 218.44), {}, 'M2 hole (USB-C end)'),
    ('H4', 'Mechanical:MountingHole', 'M2', 'M2', '', None, (355.6, 218.44), {}, 'M2 hole (USB-C end, bottom)'),
]

# PWR_FLAGs: nets fed only through passive pins (connectors / FETs / fuse) or the DRV's own VINT regulator.
FLAGS = [('GND', (139.7, 50.8)), ('VINT', (185.42, 165.1)), ('XIAO_5V', (139.7, 76.2)),
         ('VBUS_F', (25.4, 187.96)), ('3V3', (284.48, 88.9))]

TEXTS = [
    ((20.32, 22.86), 'BATTERY IN + SOFT POWER SWITCH. JST-PH J3: pin 1 = BAT-, pin 2 = BAT+ (silkscreen + / -; meter every cell).\n'
     'Q1 = reverse-polarity guard, ideal-diode style: gate to GND, so a correct cell turns it fully on (~50 mOhm, also\n'
     'conducts the charge current backwards); a reversed cell leaves it off with its body diode reverse-biased. 0 uA idle.\n'
     'Q2 = power switch between the cell and VBAT_SW (charger BAT): on when PWR_G is low = SW1 ON, or USB present\n'
     '(Q4 pulls PWR_G low), so USB always charges the cell, even when OFF. OFF on battery: drain ~ Q2 leakage (<1 uA).\n'
     'SW1 is a signal switch (no load current): OFF grounds SW_SENSE so firmware keeps the lights off on USB.\n'
     'TH1 10k NTC sits beside J3 (by the cell): BQ24072 TS window ~0-50 C, no charging in the cold.'),
    ((165.1, 22.86), 'XIAO ESP32-C6 (push-in, 2x 1x7 8.5 mm sockets, rows 15.24 mm apart). J2 pin n = XIAO pin 7+n.\n'
     'Seeed Expansion Board pattern: XIAO 5V pin (raw VBUS) -> F1 -> charger IN; charger VSYS -> RT9080 -> JP1 -> XIAO 3V3 pin.\n'
     'Nothing touches the XIAO underside. JP1 (solder jumper, closed by default): cut it if 3V3 injection misbehaves.\n'
     'Fallback: cut JP1, then solder two short wires from the XIAO underside BAT+/BAT- pads to TP10/TP11\n'
     '(VSYS_BAT_ALT +/-, next to the XIAO): the XIAO then runs from VSYS through its own buck.'),
    ((20.32, 101.6), 'USB INPUT + POWER-PATH CHARGER. U3 BQ24072: EN1 = IN, EN2 = GND -> USB500 input limit; ISET 1.8k -> 494 mA\n'
     '(use 3.6k for cells < 1000 mAh); ILIM 1.5k (~1 A, used only if EN2 is lifted high); TMR open = default timers; TD, CE = GND.\n'
     'OUT = VSYS = VBAT + 225 mV (3.6 V min, <= 4.47 V): DPPM gives the system priority, the cell supplements when needed.\n'
     'PGOOD (open drain, low = USB good) -> USB_SENSE on D10 (R15 100k to 3V3). CHG -> green LED from VBUS (off on battery).\n'
     'F1 0.75 A PTC on the 5V pin. The input FET blocks reverse current: the XIAO USB-C VBUS is never driven from the cell.\n'
     'Thermal pad to GND with vias (up to ~0.65 W at 500 mA from 5 V).'),
    ((124.46, 162.56), '3V3 FOR THE XIAO. U4 RT9080-33 (2 uA Iq, 600 mA),\nVSYS -> 3V3_LDO -> JP1 -> XIAO pin 12. C13 10 uF at the pin.\n'
     'The XIAO buck back-feeds through its body diode (benign:\nREVIEW.md); its D1 keeps VBUS dead.'),
    ((20.32, 185.42), 'VM = 4.7 V BOOST FROM VSYS, ON WHENEVER LIT (USB or battery). U2 TPS61023: VOUT = 0.595 x (1 + 470k/68k) = 4.71 V (fresh 3xAA),\n'
     'true output disconnect when off (0.1 uA). BOOST_EN = BOOST_CTL (D7) + R10 pull-down. One VM in every mode: one max_power.\n'
     'D4 SMF5.0A TVS on VM. VM = 0 V when off, so the TVS and string ESD (U5) draw nothing at idle.'),
    ((165.1, 101.6), 'DRV8833: VM 10 uF + 100 nF (C2/C3), VCP 10 nF to VM, VINT 2.2 uF. xISEN -> R17/R18 0R68 to GND: current chopping\n'
     'at 200 mV / 0.68R = 294 mA per bridge (235-353 mA, a safety net), 50 kHz slow decay; internal OCP/TSD still apply. nSLEEP pulled down (R3) so the bridge stays off through boot.\n'
     'nFAULT (open drain) uses the C6 internal pull-up on GPIO19. U5 SRV05-4: ESD on A1 A2 B1 B2 (rail diodes to VM + clamp).\n'
     'J4 + J5 butt into one 4-way 3.5 mm strip A1 A2 B1 B2 (= AOUT1 AOUT2 BOUT1 BOUT2). 2-wire strings: 1 on A1/A2, 2 on B1/B2.\n'
     '3-wire string: COM = A1, G1 = B1, G2 = B2 (common-anode fully independent; see DESIGN.md for common-cathode).'),
    ((297.18, 22.86), 'SENSING. VBAT_SENSE = VBAT_SW/2 (2x 1M, 2 uA, 0 when OFF) on D2 = GPIO2 = ADC1_CH2.\n'
     'USB_SENSE = charger PGOOD on D10 = GPIO18 (LOW = USB present). SW_SENSE on D9 = GPIO20 (pull-up; low = OFF).'),
    ((297.18, 104.14), 'LEDs: red STATUS on D6 (GPIO16, flickers with the boot log); green CHG = charger CHG\n(on while charging, from VBUS only).'),
    ((297.18, 162.56), 'TEST POINTS (bring-up) + 4x M2 MOUNTING HOLES. TX/RX = D6/D7 (UART0).\nEN/BOOT are the XIAO\'s own buttons (not on the header).'),
]

# (ref dx, dy, value dx, dy, justify) per symbol, so text clears the pin labels
TEXTPOS = {
    'Device:R': (2.54, -1.27, 2.54, 1.27, 'left'), 'Device:C': (2.54, -1.27, 2.54, 1.27, 'left'),
    'Device:L': (2.54, -1.27, 2.54, 1.27, 'left'),
    'Device:Polyfuse': (2.54, -1.27, 2.54, 1.27, 'left'), 'Device:Thermistor_NTC': (3.81, -1.27, 3.81, 1.27, 'left'),
    'Transistor_FET:Q_PMOS_GSD': (6.35, -1.27, 6.35, 1.27, 'left'),
    'Transistor_FET:Q_NMOS_GSD': (6.35, -1.27, 6.35, 1.27, 'left'),
    'Device:LED': (0, -3.81, 0, 3.81, ''), 'Device:D_Zener': (0, -3.81, 0, 3.81, ''),
    'Connector:Conn_01x07_Socket': (0, -10.16, 0, 11.43, ''),
    'Connector_Generic:Conn_01x02': (0, -3.81, 0, 5.08, ''), 'Connector:Screw_Terminal_01x02': (0, -3.81, 0, 5.08, ''),
    'Switch:SW_SPDT': (0, -5.08, 0, 5.08, ''), 'Driver_Motor:DRV8833PWP': (-10.16, -19.05, 0, 21.59, ''),
    'power:PWR_FLAG': (0, -6.35, 0, -5.08, ''),
    'string-light-driver:TPS61023': (2.54, -11.43, 8.89, 8.89, 'left'),
    'string-light-driver:XIAO_Model': (0, -7.62, 0, 7.62, ''),
    'Battery_Management:BQ24072RGT': (-2.54, -17.78, 2.54, 17.78, ''),
    'Regulator_Linear:AP2204K-1.5': (0, -6.35, 0, 10.16, ''),
    'Power_Protection:SRV05-4': (6.35, -10.16, 6.35, 10.16, 'left'),
    'Connector:TestPoint': (0, -3.81, 0, 3.81, ''),
    'Jumper:SolderJumper_2_Bridged': (0, -2.54, 0, 2.54, ''),
    'Mechanical:MountingHole': (0, -3.81, 0, 3.81, ''),
}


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
           '\t(title_block\n\t\t(title "String Light Driver (XIAO ESP32-C6 carrier)")\n\t\t(date "2026-12-02")\n'
           '\t\t(rev "0.2 (architecture C)")\n\t\t(comment 1 "Generated by gen_sch.py: edit the script, not this file")\n\t)\n',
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
    """bom.csv: grouped BOM with LCSC numbers and the qty-100 unit price recorded in PARTS."""
    import csv
    import collections
    rows = collections.OrderedDict()
    for ref, lib, val, fpk, lcsc, price, xy, nets, mpn in PARTS:
        if price is not None:
            rows.setdefault((val, FP[fpk], lcsc, mpn, price), []).append(ref)
    key = lambda r: (r.rstrip('0123456789'), int(r[len(r.rstrip('0123456789')):]))
    tot = n = 0
    with open(os.path.join(HERE, 'bom.csv'), 'w', newline='') as f:
        w = csv.writer(f, quoting=csv.QUOTE_ALL)
        w.writerow(['Ref', 'Value', 'Footprint', 'LCSC', 'MPN', 'Unit USD @100', 'Qty'])
        for (val, fp, lcsc, mpn, price), refs in sorted(rows.items(), key=lambda kv: key(min(kv[1], key=key))):
            refs.sort(key=key)
            w.writerow([','.join(refs), val, fp, lcsc, mpn, '%.4f' % price, len(refs)])
            tot += price * len(refs); n += len(refs)
    print('bom.csv: %d parts on %d lines, US$%.2f per board @100 (parts only)' % (n, len(rows), tot))


if __name__ == '__main__':
    main()
    write_bom()
