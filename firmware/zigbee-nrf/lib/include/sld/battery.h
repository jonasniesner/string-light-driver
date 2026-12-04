// Battery logic (no Zephyr): LiPo voltage -> %, the low-battery brightness cap / cut-off state machine, and the Zigbee
// Power Configuration encodings. Same thresholds as firmware/zigbee (README "What ZHA shows").
#pragma once
#include <stdbool.h>
#include <stdint.h>

#define SLD_LOWBAT_CAP_V 3.40f   // below: brightness capped at SLD_LOWBAT_CAP
#define SLD_LOWBAT_CAP   0.5f
#define SLD_CUTOFF_V     3.30f   // below, two readings in a row: lights off, On refused
#define SLD_RECOVER_V    3.50f   // cut-off ends above this (or on USB)
#define SLD_SHIP_V       3.00f   // below, two readings in a row on battery: ship mode (hardware/SPEC.md section 9)

// Resting LiPo curve, 3.30 V = 0 %, 4.20 V = 100 %. NaN -> NaN.
float sld_lipo_percent(float v);

typedef struct {
  int low_count;   // readings below SLD_CUTOFF_V in a row
  int ship_count;  // readings below SLD_SHIP_V in a row
  bool cutoff;     // lights forced off
  float cap;       // brightness cap 0..1
} sld_bat_t;

typedef enum { SLD_BAT_NONE = 0, SLD_BAT_CUTOFF, SLD_BAT_RECOVERED, SLD_BAT_SHIP } sld_bat_event_t;

void sld_bat_init(sld_bat_t *b);
// One reading (vbat in V, NaN = no reading; usb = VBUS present). Returns the transition, if any (SLD_BAT_SHIP: the
// cell is nearly flat, enter ship mode; it wins over SLD_BAT_CUTOFF).
sld_bat_event_t sld_bat_update(sld_bat_t *b, float vbat, bool usb);

// nPM1300 VBUS input current limit: the nearest setting the PMIC has (100, 500, 600 .. 1500 mA in 100 mA steps).
// A USB-C solar panel collapses if pulled past its current: 100 / 500 suit a small / 5 W-class panel.
int sld_vbus_limit_ma(float requested_ma);

// Power Configuration attributes: BatteryVoltage (0x0020, units of 100 mV, 0..255) and BatteryPercentageRemaining
// (0x0021, units of 0.5 %, 0..200, 0xFF = unknown).
uint8_t sld_zcl_battery_voltage(float v);
uint8_t sld_zcl_battery_percent(float pct);
