"""Plain-English descriptions of every part and net on the v0.4 board, for gen_explorer.py.

Sources: hardware/DESIGN.md, SPEC.md (sections 3-5) and AI-DESIGN-REVIEW-v0.4.md. Names follow the current silkscreen
("Light voltage" switch, "Lights" A and B, "shared wire"). gen_explorer.py warns about any reference or net on the
board that is missing here, and about entries here that are no longer on the board.
"""

GROUPS = [
    'Battery input and protection',
    'XIAO module, buttons and LED',
    'Boost on/off and current sense',
    'Light voltage boost',
    'Light outputs',
    'Test pads and mounting holes',
]
G_BAT, G_MCU, G_SW, G_BST, G_DRV, G_MISC = GROUPS

# ref: (group, short name, what it is, why it's here)
PARTS = {
    # Battery input and protection
    'J3': (G_BAT, 'Battery socket',
           'JST-PH 2-pin vertical socket (top entry) for the LiPo lead.',
           'Where the one-cell 3.7 V LiPo plugs in. Pin 1 is −, pin 2 is +; the big − and + on the silk show the way '
           'round. It sits on the top edge so the cell lead comes up past the board and plugs in from above.'),
    'Q1': (G_BAT, 'Reverse-polarity switch',
           'AO3401A P-channel MOSFET in series with the battery.',
           'Conducts (about 60 mΩ) only when the cell is the right way round, so a reversed cell is cut off, even '
           'while USB is powering the board.'),
    'Q5': (G_BAT, 'Polarity sense for Q1',
           'AO3400A N-channel MOSFET.',
           'Pulls Q1\'s gate low, turning Q1 on, only while the cell itself is positive (gate fed from the cell '
           'through R23/R24). Fix from the AI design review (P1): with the gate simply on GND, a USB-held battery rail could '
           'turn Q1 on into a reversed cell.'),
    'R22': (G_BAT, 'Q1 hold-off resistor',
            '10 MΩ resistor from Q1\'s gate to its source.',
            'Keeps Q1 off unless Q5 pulls its gate down. The high value keeps the standby cost tiny.'),
    'R23': (G_BAT, 'Q5 gate feed',
            '1 MΩ resistor from the battery + to Q5\'s gate.',
            'With R24 it switches Q5 on only when the cell\'s + really is positive.'),
    'R24': (G_BAT, 'Q5 gate pull-down',
            '10 MΩ resistor from Q5\'s gate to GND.',
            'Holds Q5 (and so Q1) off when the cell is missing or reversed.'),
    'U6': (G_BAT, 'Over-voltage detector (4.5 V)',
           'Torex XC61CC4502 voltage detector: 4.5 V ±2 %, push-pull output, about 0.7 µA.',
           'Watches the cell. Below 4.5 V its output is low and Q2 conducts; above about 4.73 V (any 2-cell pack) '
           'its output goes high and Q2 turns off, so a 2S pack never reaches the rest of the board.'),
    'Q2': (G_BAT, 'Over-voltage cut-off switch',
           'AO3401A P-channel MOSFET controlled by U6.',
           'Blocks 2S packs (6.0-8.4 V). In simulation the protected rail stays at 0.000 V during a 2S hot plug, '
           'while every 1S cell (3.0-4.35 V) passes.'),
    'R1': (G_BAT, 'Q2 soft-start resistor',
           '1 MΩ resistor from U6\'s output to Q2\'s gate.',
           'With C6 it turns Q2 on slowly (about 100 ms) for a 1S cell, keeping the inrush under about 73 mA.'),
    'C6': (G_BAT, 'Q2 gate capacitor',
           '100 nF capacitor from Q2\'s gate to its source.',
           'Holds Q2 off for the ~30 µs U6 needs to react when a 2S pack is plugged in hot; also the soft-start '
           'capacitor with R1.'),
    'F1': (G_BAT, 'Battery fuse (resettable)',
           '1206L200/6NR polymer PTC: 2 A hold, 3.5 A trip, 6 V.',
           'Limits a short on the battery side. It sits after the over-voltage switch, so it only ever sees one '
           'cell. Raised from 1.5 A to 2 A hold in the AI design review (P4) for the 1.4 A worst case plus the XIAO.'),
    'C9': (G_BAT, 'Battery capacitor at the XIAO',
           '10 µF ceramic capacitor on the protected battery rail.',
           'Local reservoir right at the XIAO\'s BAT+ pad.'),
    'TH1': (G_BAT, 'Battery temperature sensor',
            '10 kΩ NTC thermistor (B 3380).',
            'Sits by the battery socket, on the cell-lead side. The XIAO does not bring out the nPM1300\'s own NTC '
            'pin, so firmware reads this one and stops charging outside 0-45 °C.'),
    'R2': (G_BAT, 'NTC divider resistor',
           '10 kΩ resistor from NTC_EN to the thermistor.',
           'Top half of the temperature divider. It is powered from a GPIO only while firmware takes a reading, '
           'so it draws nothing the rest of the time.'),
    # XIAO module, buttons and LED
    'MOD1': (G_MCU, 'XIAO nRF54LM20A (the brain)',
             'Seeed XIAO nRF54LM20A module: nRF54LM20A radio MCU (Zigbee / Thread / BLE), nPM1300 power chip, '
             'USB-C and an IPEX4 antenna connector. Reflowed flat on its edge and underside pads.',
             'Runs the firmware and the radio. Its nPM1300 charges the cell from USB-C, makes 3.3 V and is the fuel '
             'gauge, so this board needs no charger or regulator of its own. Not stocked at JLC: consigned or '
             'soldered by hand after assembly.'),
    'SW1': (G_MCU, 'POWER button',
            'C&K PTS810 push button to GND on the nPM1300\'s SHPHLD pin.',
            'Press: wakes the nPM1300 from ship mode (on). Hold 3 s: firmware puts it into ship mode (off, about '
            '0.33 µA for the XIAO). A very long press hard-resets the power chip. USB also wakes it and charges.'),
    'D1': (G_MCU, 'POWER button sense diode',
           '1N4148WS small-signal diode from D7 to SHPHLD.',
           'Lets firmware see POWER presses on D7 without loading SHPHLD: it is reverse-biased while the button is '
           'up, because SHPHLD sits at the cell voltage.'),
    'SW2': (G_MCU, 'PAIR button',
            'C&K PTS810 push button to GND.',
            'Starts Zigbee pairing; read on D0 with the internal pull-up. Placed for a case (the XIAO\'s own buttons '
            'stay usable too).'),
    'D2': (G_MCU, 'Status LED',
           'Red 0603 LED.',
           'Firmware status light (pairing, faults), driven from D1 through R7.'),
    'R7': (G_MCU, 'LED resistor',
           '1 kΩ resistor in series with D2.',
           'Sets the status LED current to about 1.3 mA.'),
    # Boost on/off and current sense
    'Q3': (G_SW, 'Boost on/off switch',
           'AO3401A P-channel MOSFET between the battery rail and the boost.',
           'Cuts the cell off from the boost while the lights are off. The TPS61089 cannot fully disconnect on its '
           'own; with Q3 the light voltage is 0 V when off and the board idles at about 1.6 µA.'),
    'Q4': (G_SW, 'Q3 driver',
           '2N7002 N-channel MOSFET.',
           'Firmware\'s BOOST_EN (D2) turns Q4 on, which pulls Q3\'s gate low through R25 and switches the boost '
           'supply on.'),
    'R19': (G_SW, 'Q3 gate pull-up',
            '1 MΩ resistor from Q3\'s gate to the battery rail.',
            'Holds Q3 off whenever Q4 is off.'),
    'R25': (G_SW, 'Soft turn-on resistor',
            '100 kΩ resistor between Q4 and Q3\'s gate.',
            'With C17 it ramps Q3 on over about 10 ms so the boost input capacitors charge gently (AI review B1).'),
    'C17': (G_SW, 'Soft turn-on capacitor',
            '100 nF capacitor from Q3\'s gate to the battery rail.',
            'Slows Q3\'s turn-on together with R25 (about 10 ms).'),
    'R10': (G_SW, 'BOOST_EN pull-down',
            '100 kΩ resistor from BOOST_EN to GND.',
            'Keeps the boost switch off while the XIAO boots or sleeps.'),
    'R20': (G_SW, 'Current-sense resistor',
            '20 mΩ 1 % 0805 shunt in the boost input.',
            'Carries all the current going to the lights. The nPM1300 fuel gauge cannot see it, so it is measured '
            'here and firmware adds it back to the gauge.'),
    'U8': (G_SW, 'Current-sense amplifier',
           'TI INA180A3 current-sense amplifier, gain 100.',
           'Turns R20\'s tiny voltage into 2 V per amp on ISNS (read on D10/A4). Powered from the switched rail, '
           'so it draws nothing while the lights are off.'),
    'R21': (G_SW, 'ISNS filter resistor',
            '1 kΩ resistor between U8\'s output and the XIAO.',
            'With C15 it averages the 4 kHz light PWM ripple before the ADC.'),
    'C15': (G_SW, 'ISNS filter capacitor',
            '100 nF capacitor on ISNS.',
            'With R21 it averages the PWM ripple so the ADC reads the mean current.'),
    'C16': (G_SW, 'Current-sense supply capacitor',
            '100 nF capacitor on the switched boost supply.',
            'Decouples U8\'s supply pin.'),
    # Light voltage boost
    'U2': (G_BST, 'Boost converter',
           'TI TPS61089 synchronous boost converter (2.7-12 V in), VQFN 2 x 2.5 mm.',
           'Raises the cell\'s 3.0-4.2 V to the light voltage: 4.69 V for 3xAA lights or 6.27 V for 4xAA lights '
           '(Light voltage switch), so the lights stay as bright as with fresh batteries until the cell is flat. '
           'Its enable has its own GPIO (BST_ON).'),
    'L1': (G_BST, 'Boost inductor',
           '2.2 µH power inductor (FNR4030S, 3.2 A rated).',
           'Stores energy each switching cycle of the boost; the worst-case peak is about 1.8 A.'),
    'C1': (G_BST, 'Boost input capacitor',
           '10 µF ceramic capacitor at the boost input.',
           'Supplies the boost\'s pulsed input current right at L1.'),
    'C10': (G_BST, 'Boost VCC capacitor',
            '4.7 µF ceramic capacitor on the TPS61089\'s internal supply pin.',
            'Required by the TPS61089 for its internal regulator.'),
    'C11': (G_BST, 'Bootstrap capacitor',
            '100 nF capacitor between BOOT and SW.',
            'Powers the gate drive of the boost\'s high-side switch; placed directly on the two pins.'),
    'R13': (G_BST, 'Switching frequency resistor',
            '143 kΩ resistor from FSW to SW.',
            'Sets the boost to about 1 MHz.'),
    'R14': (G_BST, 'Current limit resistor',
            '330 kΩ resistor from ILIM to GND.',
            'Sets the boost\'s peak current limit to about 3.1 A (1 030 000 / R14).'),
    'R11': (G_BST, 'Feedback divider (top)',
            '430 kΩ resistor from the light voltage to FB.',
            'Sets the output with the bottom resistor: VOUT = 1.212 V x (1 + R11 / R_bottom).'),
    'R12': (G_BST, 'Feedback divider (bottom)',
            '150 kΩ resistor from FB to GND.',
            'On its own it gives 4.69 V (Light voltage switch OFF, 3xAA lights).'),
    'R16': (G_BST, '6.3 V select resistor',
            '330 kΩ resistor from FB to the Light voltage switch.',
            'When pole 1 of the switch grounds it, it sits in parallel with R12 and the boost makes 6.27 V (4xAA '
            'lights).'),
    'SW3': (G_BST, 'Light voltage switch',
            'Recessed 2-position slide DIP switch (KingTek DSHP02TSGER). Silk: LIGHT VOLTAGE, 3xAA / 4xAA, OFF / ON.',
            'Sets the light voltage for both outputs in hardware: OFF = 4.7 V for 3xAA lights (default), ON = 6.3 V '
            'for 4xAA lights. Pole 1 sets the boost; pole 2 is a separate contact the firmware reads on D9. No '
            'setting or OTA update can put 6.3 V on 3xAA lights. Set both levers.'),
    'R15': (G_BST, 'Compensation resistor',
            '8.2 kΩ resistor in the boost\'s COMP network.',
            'With C12/C13 it keeps the boost loop stable (crossover about 15 kHz). Calculated, to be checked with a '
            'load step on the first board.'),
    'C12': (G_BST, 'Compensation capacitor',
            '10 nF capacitor in the boost\'s COMP network.',
            'Part of the loop compensation with R15.'),
    'C13': (G_BST, 'Compensation capacitor (high frequency)',
            '22 pF capacitor from COMP to GND.',
            'Adds a high-frequency pole to the loop compensation.'),
    'R26': (G_BST, 'BST_ON pull-down',
            '100 kΩ resistor from the boost enable to GND.',
            'Keeps the TPS61089 off while the XIAO boots.'),
    'C7': (G_BST, 'Boost output capacitor',
           '10 µF 25 V ceramic capacitor on the light voltage.',
           'Sits right on the TPS61089\'s VOUT and GND pins for a tight output loop (about 6 µF left at 6.3 V).'),
    'C2': (G_BST, 'Boost output capacitor',
           '10 µF 25 V ceramic capacitor on the light voltage.',
           'Second output capacitor on U2\'s VOUT and GND pins; with C7 and C8 about 18 µF at 6.3 V.'),
    'C8': (G_BST, 'Light voltage bulk capacitor',
           '10 µF 25 V ceramic capacitor on the light voltage.',
           'Bulk capacitance at the light driver.'),
    'C3': (G_BST, 'Light voltage decoupling',
           '100 nF ceramic capacitor on the light voltage.',
           'High-frequency decoupling at the driver\'s supply pin.'),
    'D4': (G_BST, 'Surge clamp (TVS)',
           'SMF7.0A transient voltage suppressor on the light voltage.',
           'Absorbs static and spikes coming back from the light wires. Its 7.0 V standoff keeps it off at 6.3 V '
           '(an SMF5.0A would conduct).'),
    # Light outputs
    'U1': (G_DRV, 'Light driver',
           'TI DRV8833 dual H-bridge (HTSSOP-16 with a thermal pad).',
           'Switches lights A and B with PWM (brightness and effects) and can reverse polarity for anti-parallel '
           'lights. It chops the current at 588 mA combined (R17/R18) and has its own over-current and thermal '
           'shutdown.'),
    'R17': (G_DRV, 'Current-limit resistor (1 of 2)',
            '0.68 Ω 1 % 1206 0.5 W resistor on the shared ISEN node.',
            'With R18 in parallel (0.34 Ω) both bridges chop together at 588 mA combined, so 2-wire, parallel and '
            '3-wire lights are all protected. 1206 0.5 W after the AI design review (D3).'),
    'R18': (G_DRV, 'Current-limit resistor (2 of 2)',
            '0.68 Ω 1 % 1206 0.5 W resistor on the shared ISEN node.',
            'Parallel partner of R17: together they set the 588 mA combined current limit.'),
    'C4': (G_DRV, 'Charge pump capacitor',
           '10 nF capacitor from the DRV8833\'s VCP pin to the light voltage.',
           'Lets the driver make the gate voltage for its high-side switches.'),
    'C5': (G_DRV, 'Driver regulator capacitor',
           '2.2 µF capacitor on the DRV8833\'s VINT pin.',
           'Required for the driver\'s internal regulator.'),
    'R3': (G_DRV, 'nSLEEP pull-down',
           '100 kΩ resistor from nSLEEP to GND.',
           'Keeps the driver asleep (outputs off) while the XIAO boots.'),
    'D7': (G_DRV, 'Static protection, lights A',
           'BAV99S dual series diode pair.',
           'Steers static from the A1 / A2 wires into the light voltage (clamped by D4) or GND.'),
    'D8': (G_DRV, 'Static protection, lights B',
           'BAV99S dual series diode pair.',
           'Steers static from the B1 / B2 wires into the light voltage (clamped by D4) or GND.'),
    'J4': (G_DRV, 'Lights terminal',
           '4-pole 2.54 mm rising-clamp screw terminal (Dinkle DB125), B2 B1 A2 A1 top to bottom. Silk: LIGHTS.',
           'Where the lights connect. 2-wire lights: A1 + A2 and/or B1 + B2. 3-wire lights: the shared wire on A1, '
           'the others on B1 + B2. A screw clamp holds thin 26-28 AWG stranded wire without ferrules.'),
    # Test pads and mounting holes
    'TP1': (G_MISC, 'Test pad 5V (USB)', 'Bare test pad on the bottom, silk "5V".',
            'Probe point for USB VBUS from the XIAO.'),
    'TP2': (G_MISC, 'Test pad BAT', 'Bare test pad on the bottom, silk "BAT".',
            'Probe point for the protected battery rail (after Q1, Q2 and F1).'),
    'TP3': (G_MISC, 'Test pad 3V3', 'Bare test pad on the bottom, silk "3V3".',
            'Probe point for the XIAO\'s 3.3 V output.'),
    'TP4': (G_MISC, 'Test pad VM', 'Bare test pad on the bottom, silk "VM".',
            'Probe point for the light voltage (4.7 / 6.3 V while lit, 0 V when off).'),
    'TP5': (G_MISC, 'Test pad GND', 'Bare test pad on the bottom, silk "GND".',
            'Ground reference for probing and for the SWD programmer.'),
    'TP6': (G_MISC, 'Test pad SWDIO', 'Bare test pad on the bottom, silk "DIO".',
            'SWD data for programming / debugging the nRF54 directly (module pad 32).'),
    'TP7': (G_MISC, 'Test pad SWCLK', 'Bare test pad on the bottom, silk "CLK".',
            'SWD clock for programming / debugging the nRF54 directly (module pad 33).'),
    'TP8': (G_MISC, 'Test pad RST', 'Bare test pad on the bottom, silk "RST".',
            'nRF54 reset for the SWD programmer (module pad 34).'),
    'TP9': (G_MISC, 'Test pad NTC', 'Bare test pad on the bottom, silk "NTC".',
            'Probe point for the battery temperature divider.'),
    'H1': (G_MISC, 'Mounting hole', 'M2 mounting hole.', 'One of three M2 holes for fixing the board in a case.'),
    'H2': (G_MISC, 'Mounting hole', 'M2 mounting hole.', 'One of three M2 holes for fixing the board in a case.'),
    'H3': (G_MISC, 'Mounting hole', 'M2 mounting hole.', 'One of three M2 holes for fixing the board in a case.'),
}

# Shown instead of the board's Value field where the silkscreen naming has moved on.
DISPLAY_VALUE = {
    'SW3': 'LIGHT VOLTAGE 3xAA (OFF) / 4xAA (ON)',
    'J4': 'LIGHTS B2 B1 A2 A1',
    'SW1': 'POWER',
}

# Pin names where the schematic symbol has generic names.
PIN_NAMES = {
    'J4': {'1': 'B2', '2': 'B1', '3': 'A2', '4': 'A1'},
    'J3': {'1': '− (Pin 1)', '2': '+ (Pin 2)'},
    'SW3': {'1': 'pole 1 (6.3 V select)', '4': 'pole 1', '2': 'pole 2 (sense)', '3': 'pole 2'},
    'U8': {'1': 'OUT'},
}

# net (without the leading '/'): description
NETS = {
    'GND': 'Ground: battery −, the solid inner layer 2 plane and pours on the other layers.',
    'BAT_IN': 'Raw battery + straight from the socket, before any protection.',
    'BAT_RP': 'Battery after the reverse-polarity switch Q1; U6 watches this node for over-voltage.',
    'BAT_OVP': 'Battery after the over-voltage switch Q2, before the fuse F1.',
    'BAT_P': 'Protected battery rail (after Q1, Q2 and F1): feeds the XIAO\'s BAT+ pad (charging, 3.3 V, fuel '
             'gauge) and the boost switch Q3.',
    'Q1_G': 'Gate of the reverse-polarity switch Q1: pulled low by Q5 only when the cell is the right way round.',
    'Q5_G': 'Gate of Q5, fed from the battery + by R23/R24: high only when the cell is connected correctly.',
    'OVP_DET': 'Output of the 4.5 V detector U6: low for a 1S cell, high (Q2 off) for anything above about 4.73 V.',
    'OVP_G': 'Gate of the over-voltage switch Q2 (R1/C6 soft start).',
    'VBUS': 'USB 5 V from the XIAO\'s USB-C (test pad only; the nPM1300 on the module uses it to charge).',
    '3V3': 'XIAO 3.3 V output (its own buck): test pad.',
    'SHPHLD': 'nPM1300 ship-mode pin: the POWER button pulls it to GND to wake the board.',
    'PWR_BTN': 'POWER button sense on D7 (through D1): firmware sees a 3 s hold and switches off.',
    'PAIR_BTN': 'PAIR button on D0 (internal pull-up, low = pressed).',
    'STATUS_LED': 'Status LED drive from D1 (active high).',
    'LED_A': 'Between R7 and the status LED D2.',
    'NTC_EN': 'Powers the temperature divider from P3.09 (D25) only while firmware takes a reading.',
    'NTC_SENSE': 'Battery temperature reading (TH1 / R2 divider) into D8/A6.',
    'BOOST_EN': 'Turns the boost supply switch on (D2 → Q4 → Q3); R10 holds it off at boot.',
    'BST_G': 'Gate of the boost supply switch Q3 (R19 pull-up, R25/C17 soft turn-on).',
    'BST_GD': 'Q4 drain: pulls Q3\'s gate down through R25.',
    'BST_SUP': 'Switched battery after Q3, before the 20 mΩ sense resistor; also powers U8.',
    'BOOST_IN': 'Boost input after the sense resistor R20: feeds L1 and the TPS61089 (an island on inner layer 3).',
    'BST_SW': 'Boost switch node (L1 to U2 SW): fast, noisy, kept short and wide.',
    'BST_BOOT': 'TPS61089 bootstrap pin (C11 to SW).',
    'BST_VCC': 'TPS61089 internal supply (C10).',
    'BST_FSW': 'TPS61089 frequency set (R13 to SW, about 1 MHz).',
    'BST_ILIM': 'TPS61089 current-limit set (R14, about 3.1 A).',
    'BST_FB': 'Boost feedback node (R11 / R12 / R16): high impedance, kept short, no GPIO trace on it.',
    'BST_SEL': 'R16 to the Light voltage switch pole 1: grounded = 6.3 V (4xAA lights).',
    'BST_COMP': 'Boost loop compensation node (R15, C13).',
    'BST_RC': 'Between the compensation resistor R15 and capacitor C12.',
    'BST_ON': 'TPS61089 enable from D22 (P0.03); R26 holds it off at boot.',
    'VM': 'Light voltage: 4.69 V (3xAA lights) or 6.27 V (4xAA lights) from the boost, 0 V while the lights are '
          'off. Powers the DRV8833 light driver (an island on inner layer 3).',
    'VSEL': 'Light voltage switch pole 2 sense on D9 (pull-up; low = ON = 6.3 V). Separate from the boost '
            'feedback.',
    'ISNS_RAW': 'Current-sense amplifier output (2 V per amp of boost input) before the R21/C15 filter.',
    'ISNS': 'Filtered boost input current to D10/A4 (2 V/A) for the fuel-gauge correction and the 1.0 A budget.',
    'ISEN': 'Shared current-sense node of both H-bridges (R17 ∥ R18 = 0.34 Ω): trips at 588 mA combined.',
    'VCP': 'DRV8833 charge pump (C4 to VM).',
    'VINT': 'DRV8833 internal regulator (C5).',
    'AIN1': 'Lights A PWM input 1 (D3).',
    'AIN2': 'Lights A PWM input 2 (D4).',
    'BIN1': 'Lights B PWM input 1 (D6).',
    'BIN2': 'Lights B PWM input 2 (D5).',
    'AOUT1': 'Lights output A1 (terminal A1; the shared wire of 3-wire lights).',
    'AOUT2': 'Lights output A2 (terminal A2).',
    'BOUT1': 'Lights output B1 (terminal B1).',
    'BOUT2': 'Lights output B2 (terminal B2).',
    'nSLEEP': 'DRV8833 enable from D21 (P0.02); R3 keeps the driver asleep at boot.',
    'nFAULT': 'DRV8833 fault flag (open drain) into D20 (P0.01).',
    'SWDIO': 'nRF54 SWD data: bottom test pad.',
    'SWCLK': 'nRF54 SWD clock: bottom test pad.',
    'nRESET': 'nRF54 reset: bottom test pad.',
}

UNUSED_NET = 'Unused XIAO pad: soldered down but not connected to anything on this board.'
