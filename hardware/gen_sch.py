#!/usr/bin/env python3
"""Generate string-light-driver.kicad_sch (v0.4, XIAO nRF54LM20A soldered flat) and bom.csv.
Schematic source of truth = this file. Every pin gets a net label at its connection point (no wires), so the netlist
is exactly the PARTS table. Also writes the local symbols (XIAO module, XC61C detector, TPS61089, BAV99S) to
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
    'SOT235': 'Package_TO_SOT_SMD:SOT-23-5',
    'RNR11': 'string-light-driver:Texas_VQFN-RNR0011A-11_NoVia',   # KiCad's, minus the 0.2 mm via in the SW pad (JLC min 0.3)
    'SOT363': 'Package_TO_SOT_SMD:SOT-363_SC-70-6',
    'L4030': 'Inductor_SMD:L_Changjiang_FNR4030S',
    'C0603': 'Capacitor_SMD:C_0603_1608Metric',
    'DIP2': 'Button_Switch_SMD:SW_DIP_SPSTx02_Slide_KingTek_DSHP02TS_W7.62mm_P1.27mm',
    'R1206': 'Resistor_SMD:R_1206_3216Metric',
    'F1206': 'Fuse:Fuse_1206_3216Metric',
    'L3015': 'Inductor_SMD:L_Changjiang_FNR3015S',
    'HTSSOP16': 'string-light-driver:HTSSOP-16-1EP_4.4x5mm_P0.65mm_EP2.46x5mm_Mask2.46x2.31mm',
    'JSTPH': 'Connector_JST:JST_PH_B2B-PH-SM4-TB_1x02-1MP_P2.00mm_Vertical',
    'TB35': 'string-light-driver:TerminalBlock_KF350-3.5-2P_Stackable',
    'TACT': 'Button_Switch_SMD:SW_SPST_PTS810',
    'TB254': 'TerminalBlock_Phoenix:TerminalBlock_Phoenix_MPT-0,5-4-2.54_1x04_P2.54mm_Horizontal',
    'XIAO': 'string-light-driver:XIAO_nRF54LM20A_SMD',
    'TP1': 'TestPoint:TestPoint_Pad_D1.0mm',
    'M2': 'string-light-driver:MountingHole_2.2mm_M2_Compact',
}

# XIAO nRF54LM20A module pads (xiao_fp.py): pad -> (name, net). None = no connect.
XIAO_PADS = {
    '1': ('D0/P1.00', 'PAIR_BTN'), '2': ('D1/P1.31', 'STATUS_LED'), '3': ('D2/P1.30', 'BOOST_EN'), '4': ('D3/P1.29', 'AIN1'),
    '5': ('D4/P1.03', 'AIN2'), '6': ('D5/P1.07', 'BIN2'), '7': ('D6/P1.08/TX', 'BIN1'),
    '8': ('D7/P1.09/RX', 'PWR_BTN'), '9': ('D8/P1.04/A6', 'NTC_SENSE'), '10': ('D9/P1.05', 'VSEL'),
    '11': ('D10/P1.06/A4', 'ISNS'), '12': ('3V3', '3V3'), '13': ('GND', 'GND'), '14': ('VBUS', 'VBUS'),
    '15': ('D11/P3.00', None), '16': ('D12/P3.01', None), '17': ('D13/P3.02', None), '18': ('D14/P3.03', None),
    '19': ('D15/P3.04', None), '20': ('D16/P3.05', None), '21': ('D17/P3.06', None), '22': ('D18/P3.07', None),
    '23': ('D19/P0.00', None), '24': ('D20/P0.01', 'nFAULT'), '25': ('D21/P0.02', 'nSLEEP'), '26': ('D22/P0.03', 'BST_ON'),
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
     {'1': 'Q1_G', '3': 'BAT_IN', '2': 'BAT_RP'}, 'AO3401A'),
    # Q1's gate follows the CELL's polarity (EE review P1): a correct cell turns Q5 on (gate from BAT_IN via R23), which
    # pulls Q1's gate low (10M/1M/10M: ~0.7 uA from a 3.7 V cell); reversed or missing cell -> Q5 off, R22 holds Q1 off, even with USB powering the board side
    ('Q5', 'Transistor_FET:Q_NMOS_GSD', 'AO3400A', 'SOT23', 'C20917', 0.0183, (30.48, 266.7),
     {'1': 'Q5_G', '2': 'GND', '3': 'Q1_G'}, 'AO3400A'),
    ('R22', 'Device:R', '10M', 'R0402', 'C26082', 0.0011, (55.88, 266.7),
     {'1': 'BAT_RP', '2': 'Q1_G'}, '0402WGF1005TCE'),
    ('R23', 'Device:R', '1M', 'R0402', 'C26083', 0.0011, (73.66, 266.7),
     {'1': 'BAT_IN', '2': 'Q5_G'}, '0402WGF1004TCE'),
    ('R24', 'Device:R', '10M', 'R0402', 'C26082', 0.0011, (91.44, 266.7),
     {'1': 'Q5_G', '2': 'GND'}, '0402WGF1005TCE'),
    ('U6', 'string-light-driver:XC61CC', 'XC61CC4502MR (4.5 V)', 'SOT23', 'C5448480', 0.1783, (76.2, 76.2),
     {'3': 'BAT_RP', '2': 'GND', '1': 'OVP_DET'}, 'XC61CC4502MR-G'),
    ('R1', 'Device:R', '1M', 'R0402', 'C26083', 0.0011, (99.06, 76.2),
     {'1': 'OVP_DET', '2': 'OVP_G'}, '0402WGF1004TCE'),
    ('C6', 'Device:C', '100nF', 'C0402', 'C1525', 0.006, (111.76, 60.96),
     {'1': 'BAT_RP', '2': 'OVP_G'}, 'CL05B104KO5NNNC'),
    ('Q2', 'Transistor_FET:Q_PMOS_GSD', 'AO3401A', 'SOT23', 'C15127', 0.0648, (129.54, 50.8),
     {'1': 'OVP_G', '2': 'BAT_RP', '3': 'BAT_OVP'}, 'AO3401A'),
    ('F1', 'Device:Polyfuse', '2A PTC 6V', 'F1206', 'C19078715', 0.053, (152.4, 63.5),
     {'1': 'BAT_OVP', '2': 'BAT_P'}, '1206L200/6NR'),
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
    # --- String-voltage boost: TPS61089 from BAT_P through a load switch (true off), 4.69 V or 6.27 V by SW3 ------------
    ('Q3', 'Transistor_FET:Q_PMOS_GSD', 'AO3401A', 'SOT23', 'C15127', 0.0648, (25.4, 160.02),
     {'1': 'BST_G', '2': 'BAT_P', '3': 'BST_SUP'}, 'AO3401A'),
    # boost input current sense for the firmware fuel gauge (the strings bypass the nPM1300's battery sense):
    # 20 mOhm x INA180A3 (100 V/V) = 2 V/A on D10/A4; powered from the switched rail, so 0 uA when the lights are off
    ('R20', 'Device:R', '20m 1% 0805', 'R0805', 'C22450687', 0.0451, (40.64, 160.02),
     {'1': 'BST_SUP', '2': 'BOOST_IN'}, 'HoYLR0805-1/2W-20mR-1%'),
    ('U8', 'Amplifier_Current:INA180A1', 'INA180A3IDBVR', 'SOT235', 'C122882', 0.1847, (40.64, 142.24),
     {'3': 'BST_SUP', '4': 'BOOST_IN', '5': 'BST_SUP', '2': 'GND', '1': 'ISNS_RAW'}, 'INA180A3IDBVR'),
    ('C16', 'Device:C', '100nF', 'C0402', 'C1525', 0.006, (55.88, 142.24),
     {'1': 'BST_SUP', '2': 'GND'}, 'CL05B104KO5NNNC'),
    ('R21', 'Device:R', '1k', 'R0402', 'C11702', 0.0011, (71.12, 142.24),
     {'1': 'ISNS_RAW', '2': 'ISNS'}, '0402WGF1001TCE'),
    ('C15', 'Device:C', '100nF', 'C0402', 'C1525', 0.006, (86.36, 142.24),
     {'1': 'ISNS', '2': 'GND'}, 'CL05B104KO5NNNC'),
    ('R19', 'Device:R', '1M', 'R0402', 'C26083', 0.0011, (25.4, 142.24),
     {'1': 'BAT_P', '2': 'BST_G'}, '0402WGF1004TCE'),
    ('Q4', 'Transistor_FET:Q_NMOS_GSD', '2N7002', 'SOT23', 'C8545', 0.0151, (10.16, 175.26),
     {'1': 'BOOST_EN', '2': 'GND', '3': 'BST_GD'}, '2N7002'),
    # Q3 soft turn-on (EE review B1): R25 x C17 = 10 ms gate ramp; turn-off through R19 (1M x 100 nF = 100 ms)
    ('R25', 'Device:R', '100k', 'R0402', 'C25741', 0.004, (114.3, 266.7),
     {'1': 'BST_GD', '2': 'BST_G'}, '0402WGF1003TCE'),
    ('C17', 'Device:C', '100nF', 'C0402', 'C1525', 0.006, (132.08, 266.7),
     {'1': 'BST_G', '2': 'BAT_P'}, 'CL05B104KO5NNNC'),
    # TPS61089 EN on its own GPIO (D22/P0.03): firmware sequences load switch on -> 10 ms -> EN -> 8 ms -> nSLEEP
    ('R26', 'Device:R', '100k', 'R0402', 'C25741', 0.004, (152.4, 266.7),
     {'1': 'BST_ON', '2': 'GND'}, '0402WGF1003TCE'),
    ('U2', 'string-light-driver:TPS61089', 'TPS61089RNRR', 'RNR11', 'C165129', 0.6244, (66.04, 200.66),
     {'9': 'BOOST_IN', '7': 'BST_ON', '1': 'BST_FSW', '8': 'BST_ILIM', '2': 'BST_VCC', '11': 'BST_SW',
      '10': 'BST_BOOT', '6': 'VM', '3': 'BST_FB', '4': 'BST_COMP', '5': 'GND'}, 'TPS61089RNRR'),
    ('L1', 'Device:L', '2.2uH 3.2A', 'L4030', 'C167869', 0.0435, (45.72, 182.88),
     {'1': 'BOOST_IN', '2': 'BST_SW'}, 'FNR4030S2R2MT'),
    ('C1', 'Device:C', '10uF 25V', 'C0805', 'C15850', 0.0773, (30.48, 200.66),
     {'1': 'BOOST_IN', '2': 'GND'}, 'CL21A106KAYNNNE'),
    # f_SW ~1 MHz: R_FREQ = 4 (1/f - 86 ns x VOUT/VIN) / 24 pF = 143k (VOUT 6.3 V, VIN 3.7 V)
    ('R13', 'Device:R', '143k', 'R0402', 'C82292', 0.0011, (43.18, 215.9),
     {'1': 'BST_FSW', '2': 'BST_SW'}, '0402WGF1433TCE'),
    # peak current limit = 1 030 000 / R_ILIM = 3.1 A (inductor rated 3.2 A, 5.8 A sat)
    ('R14', 'Device:R', '330k', 'R0402', 'C25778', 0.0013, (43.18, 228.6),
     {'1': 'BST_ILIM', '2': 'GND'}, '0402WGF3303TCE'),
    ('C10', 'Device:C', '4.7uF 16V', 'C0603', 'C19666', 0.0209, (30.48, 228.6),
     {'1': 'BST_VCC', '2': 'GND'}, 'CL10A475KO8NNNC'),
    ('C11', 'Device:C', '100nF', 'C0402', 'C1525', 0.006, (81.28, 175.26),
     {'1': 'BST_BOOT', '2': 'BST_SW'}, 'CL05B104KO5NNNC'),
    # loop compensation (TI eq. 17-19, fc ~15 kHz at 6.3 V / 0.6 A, 18 uF effective): 8.2k + 10 nF, 22 pF
    ('R15', 'Device:R', '8.2k', 'R0402', 'C25924', 0.0012, (99.06, 220.98),
     {'1': 'BST_COMP', '2': 'BST_RC'}, '0402WGF8201TCE'),
    ('C12', 'Device:C', '10nF 50V', 'C0402', 'C15195', 0.0035, (99.06, 233.68),
     {'1': 'BST_RC', '2': 'GND'}, 'CL05B103KB5NNNC'),
    ('C13', 'Device:C', '22pF', 'C0402', 'C1555', 0.0019, (111.76, 233.68),
     {'1': 'BST_COMP', '2': 'GND'}, '0402CG220J500NT'),
    # VOUT = 1.212 V x (1 + R11 / (R12 || R16 when SW3 is ON)): OFF 4.69 V (3xAA), ON 6.27 V (4xAA)
    ('R11', 'Device:R', '430k', 'R0402', 'C25786', 0.0016, (124.46, 190.5),
     {'1': 'VM', '2': 'BST_FB'}, '0402WGF4303TCE'),
    ('R12', 'Device:R', '150k', 'R0402', 'C25755', 0.0011, (124.46, 213.36),
     {'1': 'BST_FB', '2': 'GND'}, '0402WGF1503TCE'),
    ('R16', 'Device:R', '330k', 'R0402', 'C25778', 0.0013, (139.7, 213.36),
     {'1': 'BST_FB', '2': 'BST_SEL'}, '0402WGF3303TCE'),
    # 2-pole DIP (EE review V1): pole 1 (pins 1-4) grounds R16 = 6.3 V; pole 2 (pins 2-3) is a separate contact read on
    # D9, so no GPIO state can select 6.3 V and the switch can be read at any time
    ('SW3', 'Switch:SW_DIP_x02', 'STRING V 4.7 / 6.3', 'DIP2', 'C3293142', 0.4769, (154.94, 223.52),
     {'1': 'BST_SEL', '4': 'GND', '2': 'VSEL', '3': 'GND'}, 'KingTek DSHP02TSGER (2-pos recessed slide DIP, 1.27 mm)'),
    ('R10', 'Device:R', '100k', 'R0402', 'C25741', 0.004, (10.16, 210.82),
     {'1': 'BOOST_EN', '2': 'GND'}, '0402WGF1003TCE'),
    ('C7', 'Device:C', '10uF 25V', 'C0805', 'C15850', 0.0773, (104.14, 190.5),
     {'1': 'VM', '2': 'GND'}, 'CL21A106KAYNNNE'),
    ('C2', 'Device:C', '10uF 25V', 'C0805', 'C15850', 0.0773, (111.76, 190.5),
     {'1': 'VM', '2': 'GND'}, 'CL21A106KAYNNNE'),
    ('C8', 'Device:C', '10uF 25V', 'C0805', 'C15850', 0.0773, (88.9, 190.5),
     {'1': 'VM', '2': 'GND'}, 'CL21A106KAYNNNE'),
    ('C3', 'Device:C', '100nF', 'C0402', 'C1525', 0.006, (134.62, 190.5),
     {'1': 'VM', '2': 'GND'}, 'CL05B104KO5NNNC'),
    ('D4', 'Device:D_Zener', 'SMF7.0A', 'SOD123F', 'C707468', 0.0323, (152.4, 190.5),
     {'1': 'VM', '2': 'GND'}, 'SMF7.0A'),
    # --- DRV8833 + string terminals + string ESD ---------------------------------------------------------------------
    ('U1', 'Driver_Motor:DRV8833PWP', 'DRV8833PWPR', 'HTSSOP16', 'C50506', 0.6524, (215.9, 190.5),
     {'1': 'nSLEEP', '11': 'VCP', '3': 'ISEN', '6': 'ISEN', '16': 'AIN1', '15': 'AIN2', '9': 'BIN1',
      '10': 'BIN2', '13': 'GND', '17': 'GND', '14': 'VINT', '12': 'VM', '8': 'nFAULT',
      '2': 'AOUT1', '4': 'AOUT2', '7': 'BOUT1', '5': 'BOUT2'}, 'DRV8833PWPR'),
    # ONE shared sense node for both bridges (EE review D2): AISEN = BISEN -> R17 || R18 (0.34 R), so both bridges chop
    # together and the limit also holds in 3-wire mode: 200 mV (160-240) / 0.34R = 588 mA combined (466-714 mA)
    ('R17', 'Device:R', '0R68 1% 1206 500mW', 'R1206', 'C188074', 0.0101, (198.12, 228.6),
     {'1': 'ISEN', '2': 'GND'}, 'RL12FTNR680'),
    ('R18', 'Device:R', '0R68 1% 1206 500mW', 'R1206', 'C188074', 0.0101, (210.82, 228.6),
     {'1': 'ISEN', '2': 'GND'}, 'RL12FTNR680'),
    ('C4', 'Device:C', '10nF 50V', 'C0402', 'C15195', 0.0035, (172.72, 182.88),
     {'1': 'VCP', '2': 'VM'}, 'CL05B103KB5NNNC'),
    ('C5', 'Device:C', '2.2uF', 'C0402', 'C12530', 0.0078, (172.72, 205.74),
     {'1': 'VINT', '2': 'GND'}, 'CL05A225MQ5NSNC'),
    ('R3', 'Device:R', '100k', 'R0402', 'C25741', 0.004, (160.02, 205.74),
     {'1': 'nSLEEP', '2': 'GND'}, '0402WGF1003TCE'),
    # one 4-pole 2.54 mm rising-clamp screw terminal (Dinkle DB125 = Phoenix MPT 0,5 footprint), pin 1 at the top
    ('J4', 'Connector:Screw_Terminal_01x04', 'STRINGS B2 B1 A2 A1', 'TB254', 'C918122', 0.2803, (279.4, 190.5),
     {'1': 'BOUT2', '2': 'BOUT1', '3': 'AOUT2', '4': 'AOUT1'}, 'DB125-2.54-4P-GN-S'),
    ('D7', 'string-light-driver:BAV99S', 'BAV99S', 'SOT363', 'C68987', 0.0345, (231.14, 233.68),
     {'3': 'AOUT1', '6': 'AOUT2', '2': 'VM', '5': 'VM', '1': 'GND', '4': 'GND'}, 'BAV99S'),
    ('D8', 'string-light-driver:BAV99S', 'BAV99S', 'SOT363', 'C68987', 0.0345, (256.54, 233.68),
     {'3': 'BOUT1', '6': 'BOUT2', '2': 'VM', '5': 'VM', '1': 'GND', '4': 'GND'}, 'BAV99S'),
] + [('TP%d' % i, 'Connector:TestPoint', lbl, 'TP1', '', None, (309.88 + 12.7 * ((i - 1) % 5), 165.1 + 17.78 * ((i - 1) // 5)),
      {'1': net}, 'PCB pad') for i, (net, lbl) in enumerate(
    [('VBUS', 'VBUS'), ('BAT_P', 'BAT'), ('3V3', '3V3'), ('VM', 'VM'), ('GND', 'GND'),
     ('SWDIO', 'SWDIO'), ('SWCLK', 'SWCLK'), ('nRESET', 'RST'), ('NTC_SENSE', 'NTC')], 1)] + [
    ('H1', 'Mechanical:MountingHole', 'M2', 'M2', '', None, (309.88, 220.98), {}, 'M2 hole'),
    ('H2', 'Mechanical:MountingHole', 'M2', 'M2', '', None, (325.12, 220.98), {}, 'M2 hole'),
    ('H3', 'Mechanical:MountingHole', 'M2', 'M2', '', None, (340.36, 220.98), {}, 'M2 hole (bottom left, below the XIAO)'),
    ('H4', 'Mechanical:MountingHole', 'M2', 'M2', '', None, (355.6, 220.98), {}, 'M2 hole (top left, above the XIAO)'),
]

# PWR_FLAGs: nets fed only through passive pins (connectors / FETs / fuse / module) or the DRV's own VINT regulator.
FLAGS = [('BST_SUP', (55.88, 129.54)), ('BOOST_IN', (71.12, 129.54)), ('GND', (25.4, 30.48)), ('VINT', (185.42, 215.9)), ('BAT_P', (167.64, 45.72)), ('3V3', (264.16, 40.64)),
         ('BAT_IN', (38.1, 30.48)), ('BAT_RP', (63.5, 30.48))]

TEXTS = [
    ((20.32, 17.78), 'BATTERY IN: REVERSE POLARITY, 2S / OVERVOLTAGE CUT-OFF, PTC. J3 JST-PH: pin 1 = BAT-, pin 2 = BAT+.\n'
     'Q1 = reverse-polarity guard; its gate follows the CELL (Q5 + R22/R23/R24), so a reversed cell stays cut off\n'
     'even with USB powering the board (a correct cell enhances Q1, ~60 mOhm, both directions).\n'
     'U6 XC61CC4502 (4.5 V detector, CMOS push-pull, active low, 0.7 uA, 0.7-10 V) drives Q2: VIN < 4.5 V -> OUT low ->\n'
     'Q2 on; VIN > 4.5 V + 5 % hysteresis (~4.73 V) -> OUT = VIN -> Q2 off. 1S (<= 4.35 V) passes, 2S (>= 6 V) is blocked.\n'
     'C6 holds Q2 Vgs = 0 at plug-in (2S never conducts during U6 30 us response); R1 x C6 = 100 ms soft start for 1S.\n'
     'F1 2 A PTC (after the OVP: it never sees 2S) feeds BAT_P = XIAO BAT+ pad (nPM1300 VBAT) + the boost.\n'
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
    ((20.32, 125.0), 'STRING VOLTAGE BOOST, ON ONLY WHILE LIT. Q3 (Q4 from BOOST_EN on D2, R25/C17 10 ms soft turn-on) switches BAT_P to\n'
     'the boost (EN = BST_ON on D22, its own GPIO), so VM = 0 V\n'
     'and nothing on VM draws current when off. R20 20 mOhm + U8 INA180A3 (100 V/V) -> ISNS on D10/A4 = 2 V/A: the\n'
     'firmware adds the string current to the nPM1300 fuel gauge (the module exposes no VSYS pin). U2 TPS61089, 1 MHz,\n'
     '3.1 A peak limit. VOUT = 1.212 x (1 + 430k / R): SW3 OFF R = 150k -> 4.69 V (3xAA strings); SW3 ON R = 150k || 330k\n'
     '-> 6.27 V (4xAA strings). SW3 pole 2 is a separate contact on D9 (low = ON) so firmware can read but never set it.\n'
     'ONE boost feeds BOTH outputs: both strings must be the same type. D4 SMF7.0A on VM; caps 25 V.'),
    ((165.1, 147.32), 'DRV8833: VM 10 uF + 100 nF, VCP 10 nF to VM, VINT 2.2 uF. AISEN + BISEN = one node -> R17 || R18 (2x 0R68 1206):\n'
     'chopping at 200 mV / 0.34R = 588 mA combined (466-714 mA), 2-wire and 3-wire. nSLEEP pulled down (R3). nFAULT open drain (D8 pull-up).\n'
     'D7/D8 BAV99S clamp A1 A2 B1 B2 to VM / GND (SRV05-4 would conduct at 6.3 V). J4 = 4-pole 2.54 mm screw\n'
     'terminal, top to bottom B2 B1 A2 A1. BOTH OUTPUTS: SAME STRING TYPE.\n'
     '2-wire: A1+A2 or B1+B2. 3-wire: COM = A1, SETS = B1 + B2.'),
    ((304.8, 152.4), 'TEST POINTS (bring-up, SWD) + 4x M2 HOLES (one per corner).'),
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
    'string-light-driver:TPS61089': (2.54, -11.43, 8.89, 8.89, 'left'), 'string-light-driver:BAV99S': (0, -7.62, 0, 7.62, ''),
    'Switch:SW_DIP_x01': (0, -3.81, 0, 3.81, ''), 'Switch:SW_DIP_x02': (0, -5.08, 0, 5.08, ''), 'Amplifier_Current:INA180A1': (2.54, -6.35, 2.54, 6.35, 'left'), 'Transistor_FET:Q_NMOS_GSD': (6.35, -1.27, 6.35, 1.27, 'left'),
    'string-light-driver:XC61CC': (0, -7.62, 0, 7.62, ''),
    'string-light-driver:XIAO_nRF54LM20A': (0, -33.02, 0, 33.02, ''),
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
    """lib/string-light-driver.kicad_sym: TPS61089, BAV99S, XC61CC detector, XIAO nRF54LM20A module (46 pads)."""
    tps = _sym('TPS61089', 'U', 'TPS61089', FP['RNR11'], 'TI TPS61089 10 A synchronous boost, 2.7-12 V in, 4.5-12.6 V out, '
               'VQFN-HR-11 2x2.5 mm', ((-7.62, 7.62), (7.62, -7.62)),
               [_pin('power_in', -10.16, 5.08, 0, 'VIN', '9'), _pin('input', -10.16, 2.54, 0, 'EN', '7'),
                _pin('passive', -10.16, 0, 0, 'FSW', '1'), _pin('passive', -10.16, -2.54, 0, 'ILIM', '8'),
                _pin('passive', -10.16, -5.08, 0, 'VCC', '2'), _pin('passive', 0, 10.16, 270, 'SW', '11'),
                _pin('passive', 2.54, 10.16, 270, 'BOOT', '10'), _pin('power_out', 10.16, 5.08, 180, 'VOUT', '6'),
                _pin('input', 10.16, 0, 180, 'FB', '3'), _pin('passive', 10.16, -2.54, 180, 'COMP', '4'),
                _pin('power_in', 0, -10.16, 90, 'GND', '5')])
    bav = _sym('BAV99S', 'D', 'BAV99S', FP['SOT363'], 'Dual BAV99 (two series pairs), SOT-363: line pins 3 and 6, '
               'anodes 1/4 to GND, cathodes 2/5 to the rail', ((-5.08, 5.08), (5.08, -5.08)),
               [_pin('passive', -7.62, 2.54, 0, 'K1A2', '3'), _pin('passive', -7.62, -2.54, 0, 'K3A4', '6'),
                _pin('passive', 7.62, 2.54, 180, 'K2', '2'), _pin('passive', 7.62, -2.54, 180, 'K4', '5'),
                _pin('passive', -2.54, -7.62, 90, 'A1', '1'), _pin('passive', 2.54, -7.62, 90, 'A3', '4')])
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
                + tps + bav + xc + xiao + ')\n')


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
