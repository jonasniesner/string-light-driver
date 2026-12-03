// Board layer: the DRV8833 (+ boost), LEDs, button and sense lines, all from the devicetree node `sld`
// (variants/<variant>.overlay, binding dts/bindings/sld,string-light-driver.yaml).
#pragma once
#include <stdbool.h>
#include <zephyr/devicetree.h>

#include "sld/route.h"

#define SLD_NODE DT_NODELABEL(sld)
#define BOARD_OUTPUTS (DT_PROP_LEN(SLD_NODE, pwms) >= 4 ? 2 : 1)
#define BOARD_MAX_OUTPUTS 2
#define BOARD_HAS_SWITCH DT_NODE_HAS_PROP(SLD_NODE, switch_gpios)
#define BOARD_HAS_FAULT DT_NODE_HAS_PROP(SLD_NODE, fault_gpios)
#define BOARD_HAS_STRING_TYPES (BOARD_OUTPUTS > 1)

// sense_changed: called (from an ISR) when the switch / nFAULT line changes. button: called (ISR) on a BOOT edge.
int board_init(void (*sense_changed)(void), void (*button)(void));
// Driver awake (boost first, then nSLEEP) or asleep (inputs low, nSLEEP low, boost off).
void board_wake(bool awake);
// Output duties 0..1 (post gamma and caps); the wiring decides which DRV8833 inputs carry them.
void board_drive(const float duty[2], sld_wiring_t wiring);
void board_led_pairing(bool on);   // XIAO blue LED (+ status LED)
void board_status_led(bool on);    // status LED only (no-op without one)
bool board_button_pressed(void);
bool board_switch_on(void);        // true on boards without a switch
bool board_fault(void);            // DRV8833 nFAULT while awake
