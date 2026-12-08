#!/usr/bin/env python3
"""Generate the KiCad schematic of the fresh string-light-driver design: root sheet + sheets A, B1, B2, C, D.

Source of truth = this file (same idea as Darren's hardware/gen_sch.py for v0.4). Two parts:
  * SPEC: every part with its value, footprint, MPN column and a {pin: net} table (the intended netlist);
  * drawing functions: where each part sits and how it is wired (wires, junctions, labels where a net leaves the sheet).
check_netlist.py exports KiCad's netlist and compares it pin by pin with SPEC, so the drawing cannot drift from the spec.
    python3 gen_sch.py && python3 check_netlist.py && kicad-cli sch erc --severity-all string-light-driver-fresh.kicad_sch
Reasoning and review drawings: reference/fresh-design-schematics/index.html.
"""
import collections
import math
import os
import re
import textwrap
import uuid

import sexp

HERE = os.path.dirname(os.path.abspath(__file__))
SYMDIR = '/usr/share/kicad/symbols'
PROJECT = 'string-light-driver-fresh'
LIB = 'fresh'
G = 2.54


def uid(*k):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, 'string-light-driver/fresh/' + '/'.join(map(str, k))))


ROOT = uid('root')

FP = {
    'R0402': 'Resistor_SMD:R_0402_1005Metric', 'R1206': 'Resistor_SMD:R_1206_3216Metric',
    'C0402': 'Capacitor_SMD:C_0402_1005Metric', 'C0603': 'Capacitor_SMD:C_0603_1608Metric',
    'C1206': 'Capacitor_SMD:C_1206_3216Metric',
    'SOT23': 'Package_TO_SOT_SMD:SOT-23', 'SOT363': 'Package_TO_SOT_SMD:SOT-363_SC-70-6',
    'SOT583': 'Package_TO_SOT_SMD:SOT-583-8',
    'HTSSOP16': 'Package_SO:HTSSOP-16-1EP_4.4x5mm_P0.65mm_EP3.4x5mm_Mask2.46x2.31mm_ThermalVias',
    'SOD128': 'Diode_SMD:D_SOD-128', 'SMF': 'Diode_SMD:D_SMF', 'F1812': 'Fuse:Fuse_1812_4532Metric',
    'XFL4020': 'Inductor_SMD:L_Coilcraft_XxL4020',
    'JSTPH_RA': 'Connector_JST:JST_PH_S2B-PH-SM4-TB_1x02-1MP_P2.00mm_Horizontal',
    'TB35_4': 'fresh:TerminalBlock_DORABO_DB125-3.5-4P_P3.50mm',
    'TP': 'TestPoint:TestPoint_Pad_D1.0mm', 'M2': LIB + ':MountingHole_2.2mm_M2_Compact', 'XIAO': LIB + ':XIAO_nRF54LM20A_SMD',
    'RNM15': 'fresh:TI_RNM0015A_VQFN-HR-15_2.5x3mm', 'TACT34': 'fresh:SW_XKB_TS-1185EC-B-D-B_4x3mm',
}

# ==== SPEC ==========================================================================================================
# ref, lib_id, value, footprint key, {pin: net} (None = no connect), MPN column, note
# MPN column follows Seeed Fusion: Seeed SKU for SEEED-OPL parts (and the XIAO), manufacturer part number otherwise.
# Multi-unit parts (Q2) list all pins once; the drawing places each unit.
NC = None
SHEETS = collections.OrderedDict()
SHEETS['A'] = dict(file='a_battery.kicad_sch', name='A Battery input', paper='A4',
                   title='A · Battery input: reverse polarity, 2S cut-off, PTC', parts=[
    ('J3', 'Connector_Generic:Conn_01x02', 'BAT 1S JST-PH', 'JSTPH_RA', {'1': 'CELL_N', '2': 'BAT_RAW'},
     'S2B-PH-SM4-TB(LF)(SN)', 'ShenZhen OPL; pin 2 = +'),
    ('R1', 'Device:R', '100k', 'R0402', {'1': 'BAT_RAW', '2': 'Q1_G'}, '301010456', ''),
    ('Q1', 'Transistor_FET:AO3400A', 'AO3400A', 'SOT23', {'1': 'Q1_G', '2': 'GND', '3': 'CELL_N'},
     '305031501', 'reverse polarity: drain on CELL_N, source on GND'),
    ('C20', 'Device:C', '100n', 'C0402', {'1': 'Q3_G', '2': 'BAT_RAW'}, '302010004', 'Q3 gate-source: hot-plug hold-off'),
    ('Q3', 'Transistor_FET:AO3401A', 'AO3401A', 'SOT23', {'1': 'Q3_G', '2': 'BAT_RAW', '3': 'BAT_PROT'},
     '305031702', '2S cut-off, source on the cell side'),
    ('R23', 'Device:R', '1M', 'R0402', {'1': 'Q3_G', '2': 'OV_DET'}, '301010043', 'R23 x C20 = 100 ms soft start'),
    ('U4', LIB + ':XC61CC', 'XC61CC4502MR-G', 'SOT23', {'3': 'BAT_RAW', '2': 'GND', '1': 'OV_DET'},
     'XC61CC4502MR-G', 'ShenZhen OPL; 4.5 V detect, CMOS out'),
    ('F1', 'Device:Polyfuse', '2 A hold', 'F1812', {'1': 'BAT_PROT', '2': 'BAT_P'}, '1812L200/16DR', 'ShenZhen OPL'),
    ('C2', 'Device:C', '10µ 25 V', 'C0603', {'1': 'BAT_P', '2': 'GND'}, '302010410', ''),
    ('TP10', 'Connector:TestPoint', 'BAT_P', 'TP', {'1': 'BAT_P'}, '', 'test pad: bench / jig supply without a cell'),
    ('TP11', 'Connector:TestPoint', 'BAT_RAW', 'TP', {'1': 'BAT_RAW'}, '', 'test pad: cell side of the 2S cut-off'),
], notes=[
    'Q1: drain on CELL_N, source on board GND, gate from BAT_RAW via R1. Correct cell: on (both directions). Reversed cell: off.',
    'Q3 + U4 (2S cut-off): U4 output 0 V below 4.41-4.59 V, so Q3 is on; above 4.50-4.96 V it equals the cell voltage, so Q3 is off. '
    'Every 1S cell incl. 4.35 V HV passes, every 2S pack is blocked. Q3 body diode conducts board -> cell only (charging works).',
    'C20 holds Q3 off for the U4 response (<= 0.2 ms) on a 2S hot plug; R23 x C20 = 100 ms soft start for a 1S cell. U4 about 1 uA.',
    'F1 holds about 1.4-1.6 A warm: firmware caps the cell current at 1.5 A.',
    'Layout: J3 pin 1 reaches GND ONLY through Q1 (no pour, no via on CELL_N). XIAO BAT- pad stays on board GND.'])

SHEETS['B1'] = dict(file='b1_input_switch.kicad_sch', name='B1 Input switch', paper='A4',
                    title='B1 · Input switch TPS2116: XIAO 3V3_OUT or cell -> VIN_BB', parts=[
    ('U3', 'Power_Management:TPS2116DRL', 'TPS2116DRLR', 'SOT583',
     {'3': '3V3_OUT', '6': 'BAT_P', '5': 'PWR_EN', '4': 'PR1', '1': 'GND', '2': 'VIN_BB', '7': 'VIN_BB', '8': NC},
     '310000008', ''),
    ('C3', 'Device:C', '1µ', 'C0402', {'1': '3V3_OUT', '2': 'GND'}, '302013249', '<= 25 µF total on 3V3_OUT'),
    ('DN1', 'Diode:BAV70', 'BAV70', 'SOT23', {'1': 'BAT_P', '2': '3V3_OUT', '3': 'PR1_PU'}, 'BAV70LT1G', 'ShenZhen OPL'),
    ('R14', 'Device:R', '1M', 'R0402', {'1': 'PR1_PU', '2': 'PR1'}, '301010043', ''),
    ('C12', 'Device:C', '1n', 'C0402', {'1': 'PR1', '2': 'GND'}, '302010005', ''),
    ('Q2', 'Transistor_FET:Q_Dual_NMOS_S1G1D2S2G2D1', '2N7002DW', 'SOT363',
     {'1': 'GND', '2': 'SRC_BAT', '6': 'Q2_MID', '4': 'Q2_MID', '5': 'PWR_EN', '3': 'PR1'},
     '305040008', 'PR1 low only when PWR_EN AND SRC_BAT'),
    ('R3', 'Device:R', '100k', 'R0402', {'1': 'PWR_EN', '2': 'GND'}, '301010456', 'holds PWR_EN low in reset / sleep'),
    ('R24', 'Device:R', '100k', 'R0402', {'1': 'SRC_BAT', '2': 'GND'}, '301010456', 'holds SRC_BAT low in reset / sleep'),
    ('TP8', 'Connector:TestPoint', 'VIN_BB', 'TP', {'1': 'VIN_BB'}, '', 'test pad'),
], notes=[
    'Off: PWR_EN low -> Q2 (unit 2) off -> PR1 high -> VIN_BB off, whatever SRC_BAT does. R3 / R24 hold PWR_EN / SRC_BAT low in reset / sleep, R14 holds PR1 high.',
    'Low power: PWR_EN high, SRC_BAT low -> VIN1 (3V3_OUT, the gauge sees the lights). High power: SRC_BAT high, then PWR_EN high -> PR1 low -> VIN2 (cell).',
    'PR1 pull-up from BAT_P OR 3V3_OUT via DN1 (nA leakage). AUTO mode only for about 0.3 ms after PWR_EN drops (C12 x R14); lights are off then.',
    'Firmware: lights off before any mux change; switch to the cell only from off, after VIN_BB < 1 V (wait >= 8 s: R5+R6 bleed, tau about 3 s). TPS2116: 2.5 A cont., 4 A pulsed.'])

SHEETS['B2'] = dict(file='b2_buck_boost.kicad_sch', name='B2 Buck-boost', paper='A3',
                    title='B2 · Buck-boost TPS63070 -> VM 2.8-3.53 V (VSEL low) / 2.8-6.94 V (VSEL high), trim, VM sense', parts=[
    ('U1', LIB + ':TPS63070', 'TPS63070RNMR', 'RNM15',
     {'12': 'VIN_BB', '13': 'VIN_BB', '14': 'U1_EN', '15': 'VSEL', '1': 'U1_PS', '7': 'VM', '8': 'VM', '5': 'FB', '6': 'FB2',
      '2': NC, '11': 'U1_L1', '9': 'U1_L2', '3': 'U1_VAUX', '4': 'GND', '10': 'GND'}, 'TPS63070RNMR', 'ShenZhen OPL'),
    ('L1', 'Device:L', '1.5µH XFL4020', 'XFL4020', {'1': 'U1_L1', '2': 'U1_L2'}, '303011011', 'XFL4020-152MEB'),
    ('C4a', 'Device:C', '10µ 25 V', 'C0603', {'1': 'VIN_BB', '2': 'GND'}, '302010410', 'at U1 VIN/PGND'),
    ('C4b', 'Device:C', '10µ 25 V', 'C0603', {'1': 'VIN_BB', '2': 'GND'}, '302010410', ''),
    ('R5', 'Device:R', '110k', 'R0402', {'1': 'VIN_BB', '2': 'U1_EN'}, '301010701', 'EN on 2.94-3.17 V'),
    ('R6', 'Device:R', '39k', 'R0402', {'1': 'U1_EN', '2': 'GND'}, '301012686', ''),
    ('R15', 'Device:R', '10k', 'R0402', {'1': 'VIN_BB', '2': 'U1_PS'}, '301010047', 'PS/SYNC high = power save'),
    ('R18', 'Device:R', '100k', 'R0402', {'1': 'VSEL', '2': 'GND'}, '301010456', 'VSEL low by default'),
    ('C5', 'Device:C', '100n', 'C0402', {'1': 'U1_VAUX', '2': 'GND'}, '302010004', ''),
    ('C18', 'Device:C', '10µ 25 V', 'C0603', {'1': 'VM', '2': 'GND'}, '302010410', 'at U1 VOUT/PGND'),
    ('C6', 'Device:C', '47µ', 'C1206', {'1': 'VM', '2': 'GND'}, '302012041', ''),
    ('C7', 'Device:C', '47µ', 'C1206', {'1': 'VM', '2': 'GND'}, '302012041', ''),
    ('C8', 'Device:C', '47µ', 'C1206', {'1': 'VM', '2': 'GND'}, '302012041', ''),
    ('TVS1', 'Device:D_Zener', 'SMF7.5A', 'SMF', {'1': 'VM', '2': 'GND'}, 'SMF7.5A', 'ShenZhen OPL; unidirectional TVS'),
    ('R7', 'Device:R', '470k', 'R0402', {'1': 'VM', '2': 'FB'}, '301010069', ''),
    ('R8', 'Device:R', '220k', 'R0402', {'1': 'FB', '2': 'GND'}, '301010629', ''),
    ('R11', 'Device:R', '110k', 'R0402', {'1': 'FB2', '2': 'FB'}, '301010701', 'VSEL high range'),
    ('R9', 'Device:R', '270k', 'R0402', {'1': 'FB', '2': 'TRIM_RC'}, '301010666', ''),
    ('C10', 'Device:C', '100n', 'C0402', {'1': 'TRIM_RC', '2': 'GND'}, '302010004', ''),
    ('R10', 'Device:R', '100k', 'R0402', {'1': 'TRIM_RC', '2': 'TRIM'}, '301010456', 'D7 PWM >= 16 kHz'),
    ('R12', 'Device:R', '22k', 'R0402', {'1': 'VM', '2': 'VM_SENSE'}, '301010063', 'also the VM bleed'),
    ('R13', 'Device:R', '5.6k', 'R0402', {'1': 'VM_SENSE', '2': 'GND'}, '301010546', ''),
    ('C11', 'Device:C', '100n', 'C0402', {'1': 'VM_SENSE', '2': 'GND'}, '302010004', ''),
    ('TP7', 'Connector:TestPoint', 'VM', 'TP', {'1': 'VM'}, '', 'test pad'),
], notes=[
    'EN = VIN_BB x 0.262 (R5/R6): on at 2.94-3.17 V (U1 needs >= 3.0 V to start), off at 2.56-2.79 V. PS/SYNC high via R15 = power save: no back-feed into VIN_BB.',
    'VSEL low (R18; reset, boot, D1 floating): VM 3.53 V at D7 0 %. VSEL high: U1 pulls FB2 low, R11 || R8 -> 6.94 V. Trim: dVM = -dV(D7 avg) x 470k / 370k. '
    'Floor 2.8 V (DRV8833 UVLO): D7 <= 17 % in the low range. Worst case 3.7 V / 7.3 V, under the TVS1 standoff 7.5 V.',
    'VM_SENSE = VM x 0.203 (R12/R13), also the VM bleed (tau about 2 s). R10 x C10 about 7 ms filter for the D7 PWM.',
    'Layout: C4a and C18 right at the U1 VIN/VOUT and PGND pins, C6-C8 behind C18; 4-layer, solid GND under U1 (EVM layout); FB network (R7-R11) tight at FB, away from L1.'])

SHEETS['C'] = dict(file='c_driver.kicad_sch', name='C String driver', paper='A4',
                   title='C · String driver DRV8833, per-output sense + readback, J4', parts=[
    ('U2', 'Driver_Motor:DRV8833PWP', 'DRV8833PWPR', 'HTSSOP16',
     {'1': 'PWR_EN', '2': 'OUT_A1', '3': 'ISEN_A', '4': 'OUT_A2', '5': 'OUT_B2', '6': 'ISEN_B', '7': 'OUT_B1', '8': 'nFAULT',
      '9': 'BIN1', '10': 'BIN2', '11': 'U2_VCP', '12': 'VM', '13': 'GND', '14': 'U2_VINT', '15': 'AIN2', '16': 'AIN1', '17': 'GND'},
     'DRV8833PWPR', 'ShenZhen OPL; nSLEEP = PWR_EN'),
    ('C19', 'Device:C', '10µ 25 V', 'C0603', {'1': 'VM', '2': 'GND'}, '302010410', 'at U2 pin 12'),
    ('C9', 'Device:C', '100n', 'C0402', {'1': 'VM', '2': 'GND'}, '302010004', 'at U2 pin 12'),
    ('C14', 'Device:C', '10n', 'C0402', {'1': 'VM', '2': 'U2_VCP'}, '302012899', ''),
    ('C15', 'Device:C', '2.2µ', 'C0402', {'1': 'U2_VINT', '2': 'GND'}, '302013266', ''),
    ('J4', 'Connector_Generic:Conn_01x04', 'STRINGS', 'TB35_4', {'1': 'OUT_A1', '2': 'OUT_A2', '3': 'OUT_B2', '4': 'OUT_B1'},
     'DB125-3.5-4P-GN-S', 'ShenZhen OPL; wire entry side of the footprint assumed, check with a sample'),
    ('R16', 'Device:R', '0.33', 'R1206', {'1': 'ISEN_A', '2': 'GND'}, '301012439', 'trip 485-727 mA'),
    ('DS1', 'Device:D_Schottky', 'RSX301LAM30', 'SOD128', {'1': 'GND', '2': 'ISEN_A'}, 'RSX301LAM30TR', 'ShenZhen OPL; xISEN clamp'),
    ('R19', 'Device:R', '10k', 'R0402', {'1': 'ISEN_A', '2': 'IMON_A'}, '301010047', ''),
    ('C16', 'Device:C', '1µ', 'C0402', {'1': 'IMON_A', '2': 'GND'}, '302013249', ''),
    ('R20', 'Device:R', '0.33', 'R1206', {'1': 'ISEN_B', '2': 'GND'}, '301012439', 'trip 485-727 mA'),
    ('DS2', 'Device:D_Schottky', 'RSX301LAM30', 'SOD128', {'1': 'GND', '2': 'ISEN_B'}, 'RSX301LAM30TR', 'ShenZhen OPL; xISEN clamp'),
    ('R22', 'Device:R', '10k', 'R0402', {'1': 'ISEN_B', '2': 'IMON_B'}, '301010047', ''),
    ('C17', 'Device:C', '1µ', 'C0402', {'1': 'IMON_B', '2': 'GND'}, '302013249', ''),
], notes=[
    'VM 2.8-7.3 V worst case. UVLO 2.6 V max: firmware ignores nFAULT until VM_SENSE > 2.8 V + 1 ms; after that nFAULT -> PWR_EN low (mux off, driver sleeps).',
    'One 0.33 ohm per bridge: trip 485-727 mA, a backstop (firmware keeps each target <= 300 mA). DS1/DS2 keep xISEN <= 0.5 V (abs max) during OCP spikes.',
    'IMON = RC-filtered sense voltage (tau 10 ms), 99 mV at 300 mA. Kelvin: take R19/R22 from the top of R16/R20; DS1/DS2 right at the xISEN pins.',
    'No output diodes: the DRV8833 body diodes clamp the outputs to VM/GND, TVS1 on VM (sheet B2) absorbs it. C19 + C9 at VM pin 12.'])

XIAO_PADS = {
    '1': ('D0/P1.00/A0', 'VM_SENSE'), '2': ('D1/P1.31', 'VSEL'), '3': ('D2/P1.30', 'PWR_EN'), '4': ('D3/P1.29', 'AIN1'),
    '5': ('D4/P1.03', 'AIN2'), '6': ('D5/P1.07', 'BIN2'), '7': ('D6/P1.08', 'BIN1'), '8': ('D7/P1.09', 'TRIM'),
    '9': ('D8/P1.04', 'SRC_BAT'), '10': ('D9/P1.05/A5', 'IMON_A'), '11': ('D10/P1.06/A4', 'IMON_B'), '12': ('3V3', '3V3_OUT'),
    '13': ('GND', 'GND'), '14': ('VBUS', 'VBUS'), '15': ('D11/P3.00', NC), '16': ('D12/P3.01', NC), '17': ('D13/P3.02', NC),
    '18': ('D14/P3.03', NC), '19': ('D15/P3.04', NC), '20': ('D16/P3.05', NC), '21': ('D17/P3.06', NC), '22': ('D18/P3.07', NC),
    '23': ('D19/P0.00', NC), '24': ('D20/P0.01', 'nFAULT'), '25': ('D21/P0.02', NC), '26': ('D22/P0.03', NC),
    '27': ('D23/P0.04', NC), '28': ('D24/P0.05', NC), '29': ('D25/P3.09', NC), '30': ('D26/P3.10', NC), '31': ('D27/P3.11', NC),
    '32': ('SWDIO', 'SWDIO'), '33': ('SWCLK', 'SWCLK'), '34': ('nRESET', 'nRESET'), '35': ('GND', 'GND'),
    '36': ('SAMD11_SWDIO', NC), '37': ('SAMD11_SWCLK', NC), '38': ('SAMD11_nRST', NC), '39': ('3V3', NC),
    '40': ('BAT+', 'BAT_P'), '41': ('BAT-', 'GND'), '42': ('GND', 'GND'), '43': ('SHPHLD', 'SHPHLD'), '44': ('NFC1', NC),
    '45': ('NFC2', NC), '46': ('GND_EP', 'GND'),
}
SHEETS['D'] = dict(file='d_xiao.kicad_sch', name='D XIAO module', paper='A4',
                   title='D · XIAO nRF54LM20A V1.0, button, test pads', parts=[
    ('MOD1', LIB + ':XIAO_nRF54LM20A', 'XIAO nRF54LM20A', 'XIAO', {n: v[1] for n, v in XIAO_PADS.items()},
     '100023651', 'Seeed SKU (MPN column); reflowed flat by Seeed'),
    ('H1', 'Mechanical:MountingHole', 'M2', 'M2', {}, '', 'M2 hole, top right'),
    ('H2', 'Mechanical:MountingHole', 'M2', 'M2', {}, '', 'M2 hole, bottom right'),
    ('H3', 'Mechanical:MountingHole', 'M2', 'M2', {}, '', 'M2 hole, bottom left under the XIAO USB end'),
    ('SW2', 'Switch:SW_Push', 'SHPHLD', 'TACT34', {'1': 'SHPHLD', '2': 'GND'}, '311020068', 'TS-1185EC-B-D-B (4x3x2 mm); wake from ship mode'),
    ('TP1', 'Connector:TestPoint', 'VBUS', 'TP', {'1': 'VBUS'}, '', 'test pad, bottom'),
    ('TP2', 'Connector:TestPoint', '3V3', 'TP', {'1': '3V3_OUT'}, '', 'test pad, bottom'),
    ('TP3', 'Connector:TestPoint', 'SWDIO', 'TP', {'1': 'SWDIO'}, '', 'test pad, bottom'),
    ('TP4', 'Connector:TestPoint', 'SWCLK', 'TP', {'1': 'SWCLK'}, '', 'test pad, bottom'),
    ('TP5', 'Connector:TestPoint', 'nRST', 'TP', {'1': 'nRESET'}, '', 'test pad, bottom'),
    ('TP6', 'Connector:TestPoint', 'SHPHLD', 'TP', {'1': 'SHPHLD'}, '', 'test pad, bottom'),
    ('TP9', 'Connector:TestPoint', 'GND', 'TP', {'1': 'GND'}, '', 'test pad, bottom'),
], notes=[
    "Pad numbers = Darren's footprint (hardware/lib/.../XIAO_nRF54LM20A_SMD, made by xiao_fp.py), NOT Seeed's numbering: check every used pad by position.",
    'Unused pads stay on isolated copper (pasted, not connected). D21 (pad 25) kept as a pad only. nFAULT uses the GPIO pull-up, on only while lit.',
    'Firmware: start low power at the 2.8 V floor; high power only from cold (trim settled, D8, then D2); off = D3-D6 low, then D2 low, then D8 low.',
    'SW2 on SHPHLD: wake from ship mode; press events via the nPM1300 interrupt. Test pads on the bottom for a pogo jig.'])


# ==== custom symbols ===============================================================================================
def _pin(kind, x, y, ang, name, num, length=2.54):
    return ('\t\t\t(pin %s line (at %.2f %.2f %d) (length %.2f)\n\t\t\t\t(name "%s" (effects (font (size 1.27 1.27))))\n'
            '\t\t\t\t(number "%s" (effects (font (size 1.27 1.27))))\n\t\t\t)\n' % (kind, x, y, ang, length, name, num))


def _sym(name, ref, value, fp, desc, rect, pins, refpos, valpos):
    (x0, y0), (x1, y1) = rect
    return ('\t(symbol "%s"\n\t\t(pin_names (offset 1.016))\n\t\t(exclude_from_sim no)\n\t\t(in_bom yes)\n\t\t(on_board yes)\n'
            '\t\t(property "Reference" "%s" (at %.2f %.2f 0) (effects (font (size 1.27 1.27)) (justify left)))\n'
            '\t\t(property "Value" "%s" (at %.2f %.2f 0) (effects (font (size 1.27 1.27)) (justify left)))\n'
            '\t\t(property "Footprint" "%s" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))\n'
            '\t\t(property "Datasheet" "" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))\n'
            '\t\t(property "Description" "%s" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))\n'
            '\t\t(symbol "%s_0_1"\n\t\t\t(rectangle (start %.2f %.2f) (end %.2f %.2f) (stroke (width 0.254) (type default)) '
            '(fill (type background)))\n\t\t)\n\t\t(symbol "%s_1_1"\n%s\t\t)\n\t\t(embedded_fonts no)\n\t)\n'
            % (name, ref, refpos[0], refpos[1], value, valpos[0], valpos[1], fp, desc, name, x0, y0, x1, y1, name, ''.join(pins)))


def write_symbols():
    tps = _sym('TPS63070', 'U', 'TPS63070', '', 'TI TPS63070 buck-boost, 2-16 V in, adjustable out, VQFN-HR 15 (RNM0015A)',
               ((-10.16, 10.16), (10.16, -12.7)),
               [_pin('power_in', -12.7, 7.62, 0, 'VIN', '12'), _pin('passive', -12.7, 5.08, 0, 'VIN', '13'),
                _pin('input', -12.7, 0, 0, 'EN', '14'), _pin('input', -12.7, -2.54, 0, 'VSEL', '15'),
                _pin('input', -12.7, -5.08, 0, 'PS/SYNC', '1'),
                _pin('passive', -2.54, 12.7, 270, 'L1', '11'), _pin('passive', 2.54, 12.7, 270, 'L2', '9'),
                _pin('power_out', 12.7, 7.62, 180, 'VOUT', '7'), _pin('passive', 12.7, 5.08, 180, 'VOUT', '8'),
                _pin('input', 12.7, 0, 180, 'FB', '5'), _pin('passive', 12.7, -2.54, 180, 'FB2', '6'),
                _pin('open_collector', 12.7, -5.08, 180, 'PG', '2'),
                _pin('passive', -5.08, -15.24, 90, 'VAUX', '3'), _pin('power_in', 0, -15.24, 90, 'GND', '4'),
                _pin('power_in', 5.08, -15.24, 90, 'PGND', '10')], (5.08, 16.51), (5.08, 13.97))
    xc = _sym('XC61CC', 'U', 'XC61CC', FP['SOT23'], 'Torex XC61C CMOS-output voltage detector, SOT-23 (1 VOUT, 2 VSS, 3 VIN)',
              ((-7.62, 5.08), (7.62, -5.08)),
              [_pin('power_in', -10.16, 2.54, 0, 'VIN', '3'), _pin('power_in', 0, -7.62, 90, 'VSS', '2'),
               _pin('output', 10.16, 2.54, 180, 'VOUT', '1')], (-7.62, 7.62), (-7.62, 6.35))
    nums = sorted(XIAO_PADS, key=int)
    left, right = nums[:23], nums[23:]
    pins = [_pin('passive', -17.78, 27.94 - 2.54 * i, 0, XIAO_PADS[n][0], n) for i, n in enumerate(left)]
    pins += [_pin('passive', 17.78, 27.94 - 2.54 * i, 180, XIAO_PADS[n][0], n) for i, n in enumerate(right)]
    xiao = _sym('XIAO_nRF54LM20A', 'MOD', 'XIAO_nRF54LM20A', FP['XIAO'], 'Seeed XIAO nRF54LM20A, soldered flat (SMD)',
                ((-15.24, 30.48), (15.24, -30.48)), pins, (-15.24, 33.02), (-15.24, -33.02))
    os.makedirs(os.path.join(HERE, 'lib'), exist_ok=True)
    with open(os.path.join(HERE, 'lib', LIB + '.kicad_sym'), 'w') as f:
        f.write('(kicad_symbol_lib\n\t(version 20241209)\n\t(generator "gen_sch.py")\n\t(generator_version "9.0")\n'
                + tps + xc + xiao + ')\n')


# ==== library helpers ==============================================================================================
def lib_block(lib_id):
    lib, name = lib_id.split(':')
    path = os.path.join(HERE, 'lib', lib + '.kicad_sym') if lib == LIB else os.path.join(SYMDIR, lib + '.kicad_sym')
    text = open(path).read()
    blk = sexp.block(text, name)
    while '(extends' in blk:      # derived symbol: parent's graphics + pins under this name, own property values
        parent = blk.split('(extends "', 1)[1].split('"', 1)[0]
        own = blk
        blk = sexp.block(text, parent).replace('(symbol "%s' % parent, '(symbol "%s' % name)
        for p, v in re.findall(r'\(property "([^"]+)" "((?:[^"\\]|\\.)*)"', own):
            if p == 'Reference':
                continue
            pat = r'(\(property "%s" ")((?:[^"\\]|\\.)*)(")' % re.escape(p)
            if re.search(pat, blk):
                blk = re.sub(pat, lambda mm, v=v: mm.group(1) + v + mm.group(3), blk, count=1)
    return blk.replace('(symbol "%s"' % name, '(symbol "%s"' % lib_id, 1)


def sexp_text(node):
    if isinstance(node, list):
        return '(' + ' '.join(sexp_text(c) for c in node) + ')'
    if isinstance(node, tuple):
        return '"' + node[1].replace('"', '\\"') + '"'
    return node


def unit_pins(blk):
    """{unit: {number: (x, y, angle)}} in library coordinates (mm, y up); unit 0 pins belong to every unit."""
    tree = sexp.parse(blk)[0]
    out = collections.defaultdict(dict)
    for c in tree:
        if isinstance(c, list) and c and c[0] == 'symbol':
            unit = int(sexp.val(c[1]).rsplit('_', 2)[1])
            for n, nm, kind, x, y, a in sexp.pins(sexp_text(c)):
                out[unit][n] = (x, y, a)
    return out


def q(s):
    return '"' + s.replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n') + '"'


def mm(v):
    return round(v * G, 3)


def prop(name, value, x, y, hide=False, just='', ang=0):
    h = ' (hide yes)' if hide else ''
    j = ' (justify %s)' % just if just else ''
    return '\t\t(property %s %s (at %.3f %.3f %d) (effects (font (size 1.27 1.27))%s%s))\n' % (q(name), q(value), x, y, ang, j, h)


# ==== drawing framework (all coordinates in grid units of 2.54 mm, y down) =========================================
DIRS = {'right': (0, 'left'), 'up': (90, 'left'), 'left': (180, 'right'), 'down': (270, 'right')}
GND_ROT = {'down': 0, 'right': 90, 'up': 180, 'left': 270}


class Sheet:
    def __init__(self, key, ox=2, oy=4):
        self.key, self.ox, self.oy = key, ox, oy
        self.spec = {p[0]: p for p in SHEETS[key]['parts']}
        self.path = '/%s/%s' % (ROOT, uid('sheet', key))
        self.place = {}       # (ref, unit) -> (x, y, rot, mirror, textpos)
        self.wires, self.labels, self.gnds, self.flags, self.ncs, self.texts = [], [], [], [], [], []
        self.libs = {}

    def P(self, x, y):
        return (x + self.ox, y + self.oy)

    def part(self, ref, x, y, rot=0, mirror='', unit=1, txt=None):
        self.place[(ref, unit)] = (x + self.ox, y + self.oy, rot, mirror, txt)

    def _pins(self, ref, unit):
        lib_id = self.spec[ref][1]
        blk = self.libs.setdefault(lib_id, lib_block(lib_id))
        up = unit_pins(blk)
        pins = dict(up.get(0, {}))
        pins.update(up.get(unit, {}))
        return pins

    def _xy(self, place, lp):
        x, y, rot, mir, _ = place
        px, py, _a = lp
        c, s = round(math.cos(math.radians(rot))), round(math.sin(math.radians(rot)))
        px, py = px * c - py * s, px * s + py * c
        if mir == 'y':
            px = -px
        if mir == 'x':
            py = -py
        return (round(x + px / G, 2), round(y - py / G, 2))

    def pin(self, ref, num):
        for (r, unit), place in self.place.items():
            if r == ref:
                pins = self._pins(ref, unit)
                if num in pins:
                    return self._xy(place, pins[num])
        raise KeyError((ref, num))

    def _pt(self, p):
        if isinstance(p[0], str):
            return self.pin(*p)
        return self.P(*p)

    def w(self, *pts):
        pts = [self._pt(p) for p in pts]
        for a, b in zip(pts, pts[1:]):
            assert a[0] == b[0] or a[1] == b[1], ('diagonal wire', self.key, a, b)
            self.wires.append((a, b))

    def gl(self, net, p, d):
        self.labels.append(('g', net, self._pt(p), d))

    def ll(self, net, p, d):
        self.labels.append(('l', net, self._pt(p), d))

    def gnd(self, p, d='down'):
        self.gnds.append((self._pt(p), d))

    def flag(self, p):
        self.flags.append(self._pt(p))

    def nc(self, ref, *nums):
        for n in nums:
            self.ncs.append(self.pin(ref, n))

    def note(self, x, y):
        lines = []
        for n in SHEETS[self.key]['notes']:
            wrapped = textwrap.wrap(n, 150 if SHEETS[self.key]['paper'] == 'A3' else 105)
            lines.append('• ' + '\n   '.join(wrapped))
        self.texts.append(('\n'.join(lines), self.P(x, y)))

    # ---- output ----
    def all_pin_points(self):
        return [self._xy(place, lp) for (ref, unit), place in self.place.items() for lp in self._pins(ref, unit).values()]

    def emit(self, pwr):
        k = self.key
        body = []
        # split wires at every connection point lying inside a segment, then add junctions
        cps = set(self.all_pin_points()) | {l[2] for l in self.labels} | {g[0] for g in self.gnds} | set(self.flags)
        for a, b in self.wires:
            cps |= {a, b}
        segs = []
        for a, b in self.wires:
            inner = [p for p in cps if p not in (a, b) and _on(p, a, b)]
            chain = sorted([a, b] + inner, key=lambda p: (p[0] - a[0]) ** 2 + (p[1] - a[1]) ** 2)
            segs += [(chain[i], chain[i + 1]) for i in range(len(chain) - 1)]
        deg = collections.Counter()
        for a, b in segs:
            deg[a] += 1
            deg[b] += 1
        pinpts = set(self.all_pin_points()) | set(self.flags) | {g[0] for g in self.gnds}
        for p, n in deg.items():
            if n + (1 if p in pinpts else 0) >= 3:
                body.append('\t(junction (at %.3f %.3f) (diameter 0) (color 0 0 0 0) (uuid "%s"))\n' % (mm(p[0]), mm(p[1]), uid(k, 'j', p)))
        for a, b in segs:
            body.append('\t(wire (pts (xy %.3f %.3f) (xy %.3f %.3f)) (stroke (width 0) (type default)) (uuid "%s"))\n'
                        % (mm(a[0]), mm(a[1]), mm(b[0]), mm(b[1]), uid(k, 'w', a, b)))
        for kind, net, (x, y), d in self.labels:
            ang, just = DIRS[d]
            if kind == 'g':
                body.append('\t(global_label %s (shape passive) (at %.3f %.3f %d) (fields_autoplaced yes)\n'
                            '\t\t(effects (font (size 1.27 1.27)) (justify %s))\n\t\t(uuid "%s")\n'
                            '\t\t(property "Intersheetrefs" "${INTERSHEET_REFS}" (at %.3f %.3f 0) (effects (font (size 1.27 1.27)) (hide yes)))\n\t)\n'
                            % (q(net), mm(x), mm(y), ang, just, uid(k, 'gl', net, x, y), mm(x), mm(y)))
            else:
                body.append('\t(label %s (at %.3f %.3f %d) (fields_autoplaced yes)\n\t\t(effects (font (size 1.27 1.27)) (justify %s bottom))\n'
                            '\t\t(uuid "%s")\n\t)\n' % (q(net), mm(x), mm(y), ang, just, uid(k, 'l', net, x, y)))
        for (x, y), d in self.gnds:
            pwr[0] += 1
            rot = GND_ROT[d]
            s = ('\t(symbol (lib_id "power:GND") (at %.3f %.3f %d) (unit 1) (exclude_from_sim no) (in_bom no) (on_board yes) (dnp no)\n'
                 '\t\t(uuid "%s")\n' % (mm(x), mm(y), rot, uid(k, 'gnd', x, y)))
            s += prop('Reference', '#PWR%03d' % pwr[0], mm(x), mm(y), hide=True)
            vx, vy = {'down': (0, 1.6), 'up': (0, -1.6), 'right': (1.7, 0), 'left': (-1.7, 0)}[d]
            s += prop('Value', 'GND', mm(x + vx), mm(y + vy), hide=(d != 'down'))
            s += prop('Footprint', '', mm(x), mm(y), hide=True) + prop('Datasheet', '', mm(x), mm(y), hide=True)
            s += '\t\t(pin "1" (uuid "%s"))\n' % uid(k, 'gndpin', x, y)
            s += '\t\t(instances (project %s (path %s (reference "#PWR%03d") (unit 1))))\n\t)\n' % (q(PROJECT), q(self.path), pwr[0])
            body.append(s)
        for (x, y) in self.flags:
            pwr[1] += 1
            s = ('\t(symbol (lib_id "power:PWR_FLAG") (at %.3f %.3f 0) (unit 1) (exclude_from_sim no) (in_bom no) (on_board yes) (dnp no)\n'
                 '\t\t(uuid "%s")\n' % (mm(x), mm(y), uid(k, 'flg', x, y)))
            s += prop('Reference', '#FLG%02d' % pwr[1], mm(x), mm(y - 2), hide=True) + prop('Value', 'PWR_FLAG', mm(x), mm(y - 1.6))
            s += prop('Footprint', '', mm(x), mm(y), hide=True) + prop('Datasheet', '', mm(x), mm(y), hide=True)
            s += '\t\t(pin "1" (uuid "%s"))\n' % uid(k, 'flgpin', x, y)
            s += '\t\t(instances (project %s (path %s (reference "#FLG%02d") (unit 1))))\n\t)\n' % (q(PROJECT), q(self.path), pwr[1])
            body.append(s)
        for (x, y) in self.ncs:
            body.append('\t(no_connect (at %.3f %.3f) (uuid "%s"))\n' % (mm(x), mm(y), uid(k, 'nc', x, y)))
        for t, (x, y) in self.texts:
            body.append('\t(text %s (exclude_from_sim no) (at %.3f %.3f 0)\n\t\t(effects (font (size 1.27 1.27)) (justify left top))\n'
                        '\t\t(uuid "%s")\n\t)\n' % (q(t), mm(x), mm(y), uid(k, 'txt', x, y)))
        for (ref, unit), (x, y, rot, mir, txt) in self.place.items():
            body.append(self.symbol(ref, unit, x, y, rot, mir, txt))
        return body

    def symbol(self, ref, unit, x, y, rot, mir, txt):
        ref_, lib_id, value, fpk, nets, mpn, note = self.spec[ref]
        blk = self.libs[lib_id]
        up = unit_pins(blk)
        pins = list(up.get(0, {})) + list(up.get(unit, {}))
        s = ('\t(symbol (lib_id %s) (at %.3f %.3f %d)%s (unit %d) (exclude_from_sim no) (in_bom %s) (on_board yes) (dnp no)\n'
             '\t\t(uuid "%s")\n' % (q(lib_id), mm(x), mm(y), rot, ' (mirror %s)' % mir if mir else '', unit,
                                    'no' if ref.startswith('TP') else 'yes', uid(self.key, 'sym', ref, unit)))
        (rx, ry, rj), (vx, vy, vj) = txt or default_text(lib_id, rot, mir)
        fa = rot if rot in (90, 270) else 0
        s += prop('Reference', ref, mm(x + rx), mm(y + ry), just=rj, ang=fa)
        s += prop('Value', value, mm(x + vx), mm(y + vy), just=vj, ang=fa)
        s += prop('Footprint', FP[fpk], mm(x), mm(y), hide=True)
        s += prop('Datasheet', '~', mm(x), mm(y), hide=True)
        s += prop('Description', '', mm(x), mm(y), hide=True)
        s += prop('MPN', mpn, mm(x), mm(y), hide=True)
        s += prop('Note', note, mm(x), mm(y), hide=True)
        for n in pins:
            s += '\t\t(pin %s (uuid "%s"))\n' % (q(n), uid(self.key, 'pin', ref, unit, n))
        s += '\t\t(instances (project %s (path %s (reference %s) (unit %d))))\n\t)\n' % (q(PROJECT), q(self.path), q(ref), unit)
        return s


def _on(p, a, b):
    if a[0] == b[0] == p[0]:
        return min(a[1], b[1]) < p[1] < max(a[1], b[1])
    if a[1] == b[1] == p[1]:
        return min(a[0], b[0]) < p[0] < max(a[0], b[0])
    return False


def default_text(lib_id, rot, mir):
    lib = lib_id.split(':')[0]
    two = lib_id in ('Device:R', 'Device:C', 'Device:L', 'Device:Polyfuse')
    diode = lib_id in ('Device:D_Schottky', 'Device:D_Zener')
    vertical = (two and rot in (0, 180)) or (diode and rot in (90, 270))
    if two or diode:
        if vertical:
            return (1.0, -0.5, 'left'), (1.0, 0.5, 'left')
        return (0, -1.4, ''), (0, 1.5, '')
    if lib == 'Transistor_FET':
        if rot == 270:
            return (2.6, -1.6, 'left'), (2.6, -0.6, 'left')
        if mir == 'y':
            return (-2.0, -0.75, 'left'), (-2.0, 0.25, 'left')
        return (2.0, -0.75, 'left'), (2.0, 0.25, 'left')
    if lib_id == 'Connector:TestPoint':
        return (0, -2.7, ''), (0, -1.9, '')
    blk = lib_block(lib_id)

    def pos(name):
        m = re.search(r'\(property "%s" "(?:[^"\\]|\\.)*"\s*\(at ([-\d.]+) ([-\d.]+)' % name, blk)
        x, y = float(m.group(1)) / G, -float(m.group(2)) / G
        jm = re.search(r'\(property "%s".*?\(justify (left|right)' % name, blk, re.S)
        j = jm.group(1) if jm and jm.start() < blk.find('(property', m.end()) else ''
        if mir == 'y':
            x = -x
        return (x, y, j)
    return pos('Reference'), pos('Value')


# ==== the sheets ====================================================================================================
def draw_A():
    s = Sheet('A', 2, 4)
    s.part('J3', 8, 20, rot=180, txt=((-2.5, -0.9, ''), (-2.5, 1.9, '')))
    s.part('Q1', 13, 28, mirror='y')
    s.part('R1', 17, 22.5)
    s.part('Q3', 26, 13, rot=270)
    s.part('C20', 21, 12.5)
    s.part('R23', 29.5, 6, rot=90)
    s.part('U4', 36, 7, mirror='y', txt=((0, -3.4, ''), (3, 3.4, '')))
    s.part('F1', 46.5, 14, rot=90)
    s.part('C2', 52, 15.5)
    s.part('TP10', 50, 14); s.part('TP11', 19, 14)
    s.w(('J3', '2'), (10, 14), ('Q3', '2'))
    s.w(('J3', '1'), (10, 26), ('Q1', '3'))
    s.w(('R1', '1'), (17, 14))
    s.w(('R1', '2'), (17, 28), ('Q1', '1'))
    s.w(('Q1', '2'), (12, 31)); s.gnd((12, 31))
    s.w(('C20', '1'), ('Q3', '1'))
    s.w(('Q3', '1'), (26, 6), ('R23', '1'))
    s.w(('R23', '2'), ('U4', '1'))
    s.w(('U4', '3'), (40, 3), (20, 3), (20, 14))
    s.w(('U4', '2'), (36, 11)); s.gnd((36, 11))
    s.w(('Q3', '3'), ('F1', '1'))
    s.w(('F1', '2'), (58, 14)); s.gl('BAT_P', (58, 14), 'right')
    s.w(('C2', '2'), (52, 18)); s.gnd((52, 18))
    s.ll('BAT_RAW', (10, 17), 'up'); s.ll('CELL_N', (10, 23), 'up'); s.ll('BAT_PROT', (34, 14), 'right')
    s.ll('Q3_G', (26, 9), 'up')
    s.flag((13, 14)); s.flag((55, 14))
    s.w((6, 31), (6, 32)); s.flag((6, 31)); s.gnd((6, 32))
    s.texts.append(('2S / overvoltage cut-off', s.P(22, 1)))
    s.texts.append(('reverse polarity', s.P(15, 31)))
    s.note(2, 38)
    return s


def draw_B1():
    s = Sheet('B1', 2, 4)
    s.part('U3', 40, 16)
    s.part('C3', 28, 15.5)
    s.part('DN1', 27, 26)
    s.part('R14', 27, 30.5)
    s.part('Q2', 39, 37, unit=2)
    s.part('Q2', 39, 42, unit=1)
    s.part('C12', 44, 35.5)
    s.part('R3', 14, 30.5)
    s.part('R24', 19, 30.5)
    s.w(('R24', '1'), (19, 27)); s.gl('SRC_BAT', (19, 27), 'up')
    s.w(('R24', '2'), (19, 33)); s.gnd((19, 33))
    s.part('TP8', 50, 14)
    s.gl('3V3_OUT', (22, 14), 'left'); s.w((22, 14), ('U3', '3'))
    s.w(('C3', '2'), (28, 18)); s.gnd((28, 18))
    s.w(('U3', '4'), (33, 15)); s.ll('PR1', (33, 15), 'left')
    s.w(('U3', '5'), (31, 17)); s.gl('PWR_EN', (31, 17), 'left')
    s.w(('U3', '6'), (34, 18), (34, 22), (18, 22)); s.gl('BAT_P', (18, 22), 'left')
    s.w((24, 22), ('DN1', '1'))
    s.w(('DN1', '2'), (32, 26)); s.gl('3V3_OUT', (32, 26), 'right')
    s.w(('DN1', '3'), ('R14', '1'))
    s.w(('R14', '2'), (27, 34), (44, 34))
    s.w((40, 34), ('Q2', '3'))
    s.w(('Q2', '4'), ('Q2', '6'))
    s.w(('Q2', '1'), (40, 45)); s.gnd((40, 45))
    s.w(('Q2', '5'), (34, 37)); s.gl('PWR_EN', (34, 37), 'left')
    s.w(('Q2', '2'), (34, 42)); s.gl('SRC_BAT', (34, 42), 'left')
    s.w(('C12', '2'), (44, 38)); s.gnd((44, 38))
    s.ll('PR1', (30, 34), 'right')
    s.w(('R3', '1'), (14, 27)); s.gl('PWR_EN', (14, 27), 'up')
    s.w(('R3', '2'), (14, 33)); s.gnd((14, 33))
    s.w(('U3', '2'), (56, 14)); s.gl('VIN_BB', (56, 14), 'right')
    s.nc('U3', '8')
    s.w(('U3', '1'), (40, 21)); s.gnd((40, 21))
    s.texts.append(('Q2: 2N7002DW, unit 2 (pins 3-5) on top, unit 1 (pins 1, 2, 6) below', s.P(46, 41)))
    s.note(2, 50)
    return s


def draw_B2():
    s = Sheet('B2', 4, 6)
    s.part('U1', 50, 26, txt=((2, -11.5, 'left'), (2, -10.5, 'left')))
    s.part('L1', 50.5, 17, rot=90)
    for ref, x in [('C4b', 14), ('C4a', 20)]:
        s.part(ref, x, 24.5)
        s.w((ref, '2'), (x, 27)); s.gnd((x, 27))
    s.part('R5', 26, 24.5)
    s.part('R6', 28, 27.5)
    s.part('R18', 36, 34.5)
    s.part('R15', 41.5, 28, rot=90)
    s.part('C5', 46, 34.5)
    s.gl('VIN_BB', (8, 23), 'left'); s.w((8, 23), ('U1', '12'))
    s.w(('U1', '13'), (43, 24), (43, 23))
    s.w(('R5', '2'), ('U1', '14'))
    s.w(('R6', '2'), (28, 30)); s.gnd((28, 30))
    s.w(('U1', '15'), (36, 27), ('R18', '1'))
    s.w(('R18', '2'), (36, 37)); s.gnd((36, 37))
    s.w((36, 30), (33, 30)); s.gl('VSEL', (33, 30), 'left')
    s.w(('R15', '2'), ('U1', '1'))
    s.w(('R15', '1'), (40, 30)); s.gl('VIN_BB', (40, 30), 'down')
    s.w(('U1', '3'), (48, 33), ('C5', '1'))
    s.w(('C5', '2'), (46, 37)); s.gnd((46, 37))
    s.w(('U1', '4'), (50, 34)); s.w(('U1', '10'), (52, 34), (50, 34)); s.w((50, 34), (50, 35)); s.gnd((50, 35))
    s.w(('U1', '11'), ('L1', '1'))
    s.w(('U1', '9'), (51, 19), (52, 19), ('L1', '2'))
    s.w(('U1', '7'), (114, 23))
    s.w(('U1', '8'), (57, 24), (57, 23))
    s.w(('U1', '5'), (59, 26), (59, 38), (86, 38))
    s.w(('U1', '6'), (57, 27), (57, 30))
    s.part('R11', 57, 31.5)
    s.w(('R11', '2'), (57, 35), (59, 35))
    s.nc('U1', '2')
    for ref, x in [('C18', 60), ('C6', 65), ('C7', 69), ('C8', 73)]:
        s.part(ref, x, 24.5)
        s.w((ref, '2'), (x, 27)); s.gnd((x, 27))
    s.part('TVS1', 78, 24.5, rot=270, txt=((1.5, -0.5, 'right'), (1.5, 0.5, 'right')))
    s.w(('TVS1', '2'), (78, 27)); s.gnd((78, 27))
    s.part('R7', 86, 24.5); s.w(('R7', '2'), (86, 38))
    s.part('R8', 86, 40.5); s.w((86, 38), ('R8', '1')); s.w(('R8', '2'), (86, 43)); s.gnd((86, 43))
    s.part('R9', 89.5, 38, rot=90); s.w((86, 38), ('R9', '1'))
    s.part('C10', 93, 40.5); s.w(('R9', '2'), (95, 38)); s.w((93, 38), ('C10', '1')); s.w(('C10', '2'), (93, 43)); s.gnd((93, 43))
    s.part('R10', 96.5, 38, rot=90)
    s.w(('R10', '2'), (102, 38)); s.gl('TRIM', (102, 38), 'right')
    s.part('R12', 100, 24.5); s.w(('R12', '2'), (100, 29))
    s.part('R13', 100, 30.5); s.w(('R13', '2'), (100, 33)); s.gnd((100, 33))
    s.part('C11', 104, 30.5); s.w((100, 28), (104, 28), ('C11', '1')); s.w(('C11', '2'), (104, 33)); s.gnd((104, 33))
    s.w((104, 28), (108, 28)); s.gl('VM_SENSE', (108, 28), 'right')
    s.part('TP7', 110, 23)
    s.gl('VM', (114, 23), 'right')
    s.ll('U1_EN', (31, 26), 'right'); s.ll('FB', (66, 38), 'right'); s.ll('TRIM_RC', (91, 38), 'right')
    s.texts.append(('VSEL / FB2 range: VSEL low -> 3.53 V max, VSEL high -> 6.94 V max', s.P(62, 32)))
    s.note(4, 48)
    return s


def draw_C():
    s = Sheet('C', 2, 4)
    s.part('U2', 40, 22, txt=((2, 7.6, 'left'), (2, 8.6, 'left')))
    s.w(('U2', '12'), (43, 12), (60, 12)); s.gl('VM', (60, 12), 'right')
    for ref, x in [('C19', 47), ('C9', 52)]:
        s.part(ref, x, 13.5)
        s.w((ref, '2'), (x, 16)); s.gnd((x, 16))
    s.part('C14', 57, 13.5); s.w(('C14', '2'), (57, 16)); s.ll('U2_VCP', (57, 16), 'down')
    s.w(('U2', '14'), (42, 14), (37, 14)); s.ll('U2_VINT', (37, 14), 'left'); s.flag((40, 14))
    s.part('C15', 20, 15.5); s.w(('C15', '1'), (20, 13)); s.ll('U2_VINT', (20, 13), 'up')
    s.w(('C15', '2'), (20, 18)); s.gnd((20, 18))
    for pin, net, glob in [('1', 'PWR_EN', 1), ('11', 'U2_VCP', 0), ('3', 'ISEN_A', 0), ('6', 'ISEN_B', 0),
                           ('16', 'AIN1', 1), ('15', 'AIN2', 1), ('9', 'BIN1', 1), ('10', 'BIN2', 1)]:
        p = s.pin('U2', pin)
        L = 6 if net == 'PWR_EN' else 3
        s.w(('U2', pin), (p[0] - s.ox - L, p[1] - s.oy))
        (s.gl if glob else s.ll)(net, (p[0] - s.ox - L, p[1] - s.oy), 'left')
    s.w(('U2', '8'), (49, 21)); s.gl('nFAULT', (49, 21), 'right')
    s.part('J4', 56, 24, txt=((1, -1.9, ''), (1, 4.4, '')))
    # J4 order (top to bottom on the board edge): B1 B2 A2 A1 = pins 4..1, matching the DRV8833 pin order (no crossings)
    for upin, jpin, net in [('2', '1', 'OUT_A1'), ('4', '2', 'OUT_A2')]:
        s.w(('U2', upin), ('J4', jpin))
        p = s.pin('U2', upin)
        s.ll(net, (p[0] - s.ox + 2, p[1] - s.oy), 'right')
    for upin, jpin, net in [('7', '4', 'OUT_B1'), ('5', '3', 'OUT_B2')]:
        p = s.pin('U2', upin); q = s.pin('J4', jpin)
        s.w(('U2', upin), (p[0] - s.ox + 3, p[1] - s.oy)); s.ll(net, (p[0] - s.ox + 3, p[1] - s.oy), 'right')
        xd = q[0] - s.ox - (1.5 if jpin == '3' else 0.5)
        s.w(('J4', jpin), (xd, q[1] - s.oy), (xd, q[1] - s.oy + 3)); s.ll(net, (xd, q[1] - s.oy + 3), 'down')
    s.w(('U2', '13'), (40, 29)); s.gnd((40, 29))
    for x0, tag, rs, ds, rf, cf, out in [(8, 'ISEN_A', 'R16', 'DS1', 'R19', 'C16', 'IMON_A'),
                                         (48, 'ISEN_B', 'R20', 'DS2', 'R22', 'C17', 'IMON_B')]:
        y = 38
        s.ll(tag, (x0, y), 'left')
        s.part(rs, x0 + 4, y + 1.5); s.part(ds, x0 + 10, y + 1.5, rot=90, txt=((1.5, -0.5, 'right'), (1.5, 0.5, 'right')))
        s.part(rf, x0 + 20.5, y, rot=90); s.part(cf, x0 + 25, y + 1.5)
        s.w((x0, y), (rf, '1')); s.w((rf, '2'), (x0 + 29, y)); s.gl(out, (x0 + 29, y), 'right')
        for r, gp in ((rs, '2'), (ds, '1'), (cf, '2')):   # DS: anode (2) on xISEN, cathode (1) to GND
            p = s.pin(r, gp)
            s.w((r, gp), (p[0] - s.ox, p[1] - s.oy + 1)); s.gnd((p[0] - s.ox, p[1] - s.oy + 1))
    s.texts.append(('per-output sense, clamp and readback (Kelvin from the top of R16 / R20)', s.P(8, 34)))
    s.note(2, 46)
    return s


def draw_D():
    s = Sheet('D', 2, 2)
    s.part('MOD1', 40, 24, txt=((-6, -12.6, 'left'), (-6, 12.6, 'left')))
    glob = {'VM_SENSE', 'VSEL', 'PWR_EN', 'AIN1', 'AIN2', 'BIN2', 'BIN1', 'TRIM', 'SRC_BAT', 'IMON_A', 'IMON_B', '3V3_OUT',
            'nFAULT', 'BAT_P'}
    for n, (name, net) in XIAO_PADS.items():
        if net is None:
            s.nc('MOD1', n)
            continue
        if net == 'GND' and n in ('41', '42'):
            continue
        p = s.pin('MOD1', n)
        d = 'left' if int(n) <= 23 else 'right'
        L = 6 if n == '14' else 3
        e = (p[0] - s.ox + (-L if d == 'left' else L), p[1] - s.oy)
        s.w(('MOD1', n), e)
        if net == 'GND':
            s.gnd(e, d)
        else:
            (s.gl if net in glob else s.ll)(net, e, d)
    p41, p42 = s.pin('MOD1', '41'), s.pin('MOD1', '42')
    s.w(('MOD1', '41'), (p41[0] - s.ox + 3, p41[1] - s.oy)); s.gnd((p41[0] - s.ox + 3, p41[1] - s.oy), 'right')
    s.w(('MOD1', '42'), (p42[0] - s.ox + 1, p42[1] - s.oy), (p41[0] - s.ox + 1, p41[1] - s.oy))
    s.part('SW2', 12, 16, rot=270, txt=((3, -0.5, 'right'), (3, 0.5, 'right')))
    for i, h in enumerate(('H1', 'H2', 'H3')):
        s.part(h, 6 + 4 * i, 40)
    s.w(('SW2', '1'), (12, 12), (18, 12)); s.ll('SHPHLD', (18, 12), 'right')
    s.part('TP6', 15, 12)
    s.w(('SW2', '2'), (12, 19)); s.gnd((12, 19))
    for i, (tp, net, g_) in enumerate([('TP1', 'VBUS', 0), ('TP2', '3V3_OUT', 1), ('TP3', 'SWDIO', 0), ('TP4', 'SWCLK', 0),
                                       ('TP5', 'nRESET', 0), ('TP9', 'GND', 0)]):
        x = 6 + 3 * i
        s.part(tp, x, 28)
        if net == 'GND':
            s.gnd((x, 28))
        else:
            s.w((tp, '1'), (x, 30)); (s.gl if g_ else s.ll)(net, (x, 30), 'down')
    s.w((26, 33), (26, 35)); s.flag((26, 33)); s.gl('3V3_OUT', (26, 35), 'down')
    s.texts.append(('test pads (bottom, pogo jig)', s.P(4, 23)))
    s.note(2, 40)
    return s


DRAW = {'A': draw_A, 'B1': draw_B1, 'B2': draw_B2, 'C': draw_C, 'D': draw_D}


def header(u, title, paper):
    return ('(kicad_sch\n\t(version 20250114)\n\t(generator "gen_sch.py")\n\t(generator_version "9.0")\n\t(uuid "%s")\n\t(paper "%s")\n'
            '\t(title_block\n\t\t(title %s)\n\t\t(date "2026-12-07")\n\t\t(rev "fresh-1")\n'
            '\t\t(comment 1 "Generated by gen_sch.py: edit the script, not this file")\n'
            '\t\t(comment 2 "Reasoning and review drawings: reference/fresh-design-schematics/index.html")\n\t)\n' % (u, paper, q(title)))


def build():
    write_symbols()
    pwr = [0, 0]
    for k, sh in SHEETS.items():
        s = DRAW[k]()
        placed = {r for r, u in s.place}
        assert placed == set(s.spec), (k, sorted(set(s.spec) - placed), sorted(placed - set(s.spec)))
        body = s.emit(pwr)
        ids = sorted(set(s.libs) | {'power:GND', 'power:PWR_FLAG'})
        libs = ''.join('\t\t' + lib_block(i).replace('\n', '\n\t') + '\n' for i in ids)
        txt = header(uid('file', k), sh['title'], sh['paper']) + '\t(lib_symbols\n' + libs + '\t)\n' + ''.join(body) + '\t(embedded_fonts no)\n)\n'
        open(os.path.join(HERE, sh['file']), 'w').write(txt)
    body = []
    for i, (k, sh) in enumerate(SHEETS.items()):
        x, y = mm(6 + 22 * i), mm(14)
        body.append('\t(sheet (at %.3f %.3f) (size %.3f %.3f) (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no) (fields_autoplaced yes)\n'
                    '\t\t(stroke (width 0.1524) (type solid)) (fill (color 0 0 0 0.0000))\n\t\t(uuid "%s")\n'
                    '\t\t(property "Sheetname" %s (at %.3f %.3f 0) (effects (font (size 1.27 1.27)) (justify left bottom)))\n'
                    '\t\t(property "Sheetfile" %s (at %.3f %.3f 0) (effects (font (size 1.27 1.27)) (justify left top)))\n'
                    '\t\t(instances (project %s (path "/%s" (page "%d"))))\n\t)\n'
                    % (x, y, mm(18), mm(10), uid('sheet', k), q(sh['name']), x, y - 0.7, q(sh['file']), x, y + mm(10) + 0.6,
                       q(PROJECT), ROOT, i + 2))
    lines = ['String Light Driver, fresh design (XIAO nRF54LM20A). Sheets in signal order: A -> B1 -> B2 -> C; D = the XIAO pin map.',
             '',
             'Power: J3 cell -> Q1 (reverse polarity) -> Q3/U4 (2S cut-off) -> F1 -> BAT_P -> XIAO BAT+ (nPM1300: charger, gauge, 3V3_OUT) and U3 VIN2.',
             'U3 TPS2116 selects 3V3_OUT (low power, the gauge sees the lights) or the cell (high power) -> VIN_BB -> U1 TPS63070 -> VM 2.8-6.94 V',
             '-> U2 DRV8833 -> J4 (two strings). Off: PWR_EN low -> U3 off, U1 and U2 unpowered: about 2-3 uA from the cell.',
             '',
             'BOM fields: MPN = Seeed SKU for SEEED-OPL parts and the XIAO, manufacturer part number otherwise (Seeed Fusion rule). Note = sourcing / role.',
             'Custom footprints in lib/fresh.pretty (gen_fp.py): U1 TI RNM0015A, SW2 TS-1185EC-B-D-B, J4 DB125-3.5-4P; XIAO pads checked against Seeed V1.0 board file.',
             'Assembly: Seeed Fusion PCBA, everything incl. the XIAO (reflowed flat). Board: 4-layer.']
    root_txt = '\t(text %s (exclude_from_sim no) (at %.3f %.3f 0)\n\t\t(effects (font (size 1.8 1.8)) (justify left top))\n\t\t(uuid "%s")\n\t)\n' % (
        q('\n'.join(lines)), mm(6), mm(30), uid('root', 'txt'))
    txt = header(ROOT, 'String Light Driver, fresh design (XIAO nRF54LM20A)', 'A3') + '\t(lib_symbols)\n' + ''.join(body) + root_txt
    txt += '\t(sheet_instances (path "/" (page "1")))\n\t(embedded_fonts no)\n)\n'
    open(os.path.join(HERE, PROJECT + '.kicad_sch'), 'w').write(txt)
    print('wrote root + %d sheets' % len(SHEETS))


if __name__ == '__main__':
    build()
