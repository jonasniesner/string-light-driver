// Board layer: the DRV8833 (+ boost), LEDs, button and sense lines, all from the devicetree node `sld`
// (variants/<variant>.overlay, binding dts/bindings/sld,string-light-driver.yaml).
#pragma once
#include <stdbool.h>
#include <zephyr/devicetree.h>

#include "sld/light.h"
#include "sld/route.h"

#define SLD_NODE DT_NODELABEL(sld)
#define BOARD_OUTPUTS (DT_PROP_LEN(SLD_NODE, pwms) >= 4 ? 2 : 1)
#define BOARD_MAX_OUTPUTS 2
#define BOARD_HAS_SWITCH DT_NODE_HAS_PROP(SLD_NODE, switch_gpios)
#define BOARD_HAS_FAULT DT_NODE_HAS_PROP(SLD_NODE, fault_gpios)
#define BOARD_HAS_STRING_TYPES (BOARD_OUTPUTS > 1)
#define BOARD_HAS_RAIL DT_NODE_HAS_PROP(SLD_NODE, rail_gpios)
#define BOARD_HAS_NTC DT_PROP_HAS_NAME(SLD_NODE, io_channels, ntc)
#define BOARD_HAS_ISENSE DT_PROP_HAS_NAME(SLD_NODE, io_channels, isense)
#define BOARD_HAS_POWER_BUTTON DT_NODE_HAS_PROP(SLD_NODE, power_gpios)
// hardware-fresh: firmware-set light supply (TPS2116 + TPS63070 with a trim PWM, VM and per-bridge current readback),
// src/supply.c. No boost lines, no light-voltage switch: the string type sets VM.
#define BOARD_HAS_SUPPLY DT_NODE_HAS_PROP(SLD_NODE, trim_pwms)

// sense_changed: called (from an ISR) when the switch / nFAULT / light-voltage line changes. button / power: called
// (ISR) on a PAIR (or the XIAO's user button) / POWER button edge.
int board_init(void (*sense_changed)(void), void (*button)(void), void (*power)(void));
// Driver awake (boost first, then nSLEEP) or asleep (inputs low, nSLEEP low, boost off). hardware-fresh: the light
// supply start / stop (src/supply.c). Returns false when the driver could not be woken (supply start failed: a fault
// with back-off has been recorded).
bool board_wake(bool awake);
// All DRV8833 inputs low (coast).
void board_inputs_off(void);
// Output duties 0..1 (post gamma and caps); the wiring decides which DRV8833 inputs carry them.
void board_drive(const float duty[2], sld_wiring_t wiring);
void board_led_pairing(bool on);   // XIAO blue LED (+ status LED)
void board_status_led(bool on);    // status LED only (no-op without one)
bool board_button_pressed(void);
bool board_power_pressed(void);    // POWER button (false without one)
sld_rail_t board_rail(void);       // light voltage from the DIP switch (4.71 V without one)
float board_ntc_ratio(void);       // cell NTC divider Vsense / Ven, NaN without an NTC
float board_isense_amps(void);     // boost-input current (A), NaN without a current sense
bool board_switch_on(void);        // true on boards without a switch
bool board_fault(void);            // DRV8833 nFAULT while awake

#if BOARD_HAS_SUPPLY
// ---- hardware-fresh light supply lines (used by src/supply.c only) ------------------------------------------------
void board_supply_lines(bool pwr_en, bool src_bat);   // D2 / D8 as given (the caller orders them)
void board_src_bat_off(void);                         // D8 low only (handover to 3V3_OUT; never re-raises D2)
void board_vsel(bool high);                           // D1
// D7 trim: average high fraction 0..1 (inverted PWM, idle high: a stopped PWM gives the lowest VM). d < 0: D7 low,
// only while PWR_EN is low (saves the FB network's ~6 uA).
void board_trim(float d);
void board_fault_arm(bool arm);    // nFAULT pull-up + interrupt: a trip pulls D2 and D8 low in the ISR
bool board_fault_tripped(void);    // nFAULT tripped since arming (clears the flag)
float board_vm_volts(void);        // VM from VM_SENSE, NaN on an ADC error
float board_imon_amps(int bridge); // bridge 0 = A, 1 = B: average current (A), NaN on an ADC error
#endif
