// Board layer: pins, the DRV8833 (+ boost on the PCB), sensing. Two boards (Kconfig "Board", README "Boards"):
//   diy  hand-wired XIAO ESP32-C6 + DRV8833 module: one 2-wire string on A (D0/D1), EEP on D2. 1 output.
//   pcb  the v0.3 carrier (hardware/v0.3/DESIGN.md "Pin map"): A on D0/D1, B on D4/D5, nSLEEP D3, VBAT_SENSE D2 (ADC, /2),
//        STATUS LED D6, BOOST_CTL D7, nFAULT D8, SW_SENSE D9, USB_SENSE D10 (charger PGOOD). 2 outputs.
#pragma once
#include <stdbool.h>
#include <stdint.h>
#include "sdkconfig.h"

#if CONFIG_SLD_BOARD_PCB
#define BOARD_OUTPUTS 2
#define BOARD_NAME "pcb"
#else
#define BOARD_OUTPUTS 1
#define BOARD_NAME "diy"
#endif

// String wiring (PCB): how the 4 terminals A1 A2 B1 B2 are used.
typedef enum {
  WIRING_TWO_2WIRE = 0,   // string 1 on A1/A2, string 2 on B1/B2 (one-direction strings, + on A1 / B1)
  WIRING_3WIRE_CA = 1,    // one 3-wire string, common + : COM = A1, set 1 = B1, set 2 = B2 (fully independent)
  WIRING_3WIRE_CC = 2,    // one 3-wire string, common - : COM = A1, set 1 = B1, set 2 = B2 (each set <= 50 %)
  WIRING_COUNT
} board_wiring_t;

// "AA cells" string profile (PCB, VM = 4.71 V): the duty cap per output. 3 = a 3xAA string (built-in resistor):
// 100 % = stock new-battery brightness. 2 = a resistorless 2xAA string: capped so it runs near its stock current
// (hardware/v0.3/sim/SIM.md sections 4-5: ~103 mA at 3.0 V stock; 143 mA average at 100 % on the board's 294 mA limit).
#define BOARD_CAP_2XAA 0.72f
// 1 = a resistorless CR2032 micro string (20 LEDs): ~65 mA stock on its coin cell, 294 mA chopper limit here -> 0.22
#define BOARD_CAP_COIN 0.22f

void board_init(void);
// Driver awake (PCB: boost on, >= 5 ms, then nSLEEP; DIY: EEP) or asleep (all inputs low, pins latched for light sleep).
void board_wake(bool awake);
// Output duties 0..1 per logical output (post-gamma, post-cap). The wiring decides which DRV8833 inputs carry them.
void board_drive(const float *duty, board_wiring_t wiring);
void board_led_pairing(bool on);   // onboard LED (+ PCB status LED)
void board_status_led(bool on);    // PCB status LED only (no-op on the DIY board)

// Sensing (PCB; on the DIY board these report "unknown"/false). Safe to call from a task (not an ISR).
typedef struct {
  bool valid;          // false on the DIY board
  float vbat;          // cell voltage (V), divider x2
  bool usb;            // USB power present (charger PGOOD low)
  bool switch_on;      // the board's power switch is ON (SW_SENSE high)
  bool fault;          // DRV8833 nFAULT low (overcurrent / thermal / undervoltage)
} board_sense_t;
void board_sense(board_sense_t *s, bool read_battery);
// Called (from an ISR) when USB / switch / nFAULT change. Set before board_init().
extern void (*board_sense_changed_isr)(void);

// LiPo voltage -> 0..100 % (resting curve, 3.30 V = 0 %).
float board_lipo_percent(float v);
