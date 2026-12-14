// Power and sensing: the nPM1300 (battery voltage, state of charge from the nRF Fuel Gauge, charger status, VBUS
// from USB or a USB-C solar panel), the board's power switch and nFAULT. Runs every CONFIG_SLD_SENSE_PERIOD_S on the system
// workqueue (and at once on a switch / fault edge), applies the low-battery and dusk-mode logic and reports to Zigbee.
#pragma once
#include <stdbool.h>

#include "sld/battery.h"

typedef struct {
  bool pmic;           // nPM1300 readings valid
  float vbat;          // V
  float soc;           // %, NaN = unknown
  float temp;          // battery (NTC) temperature, C
  bool vbus;           // USB-C power present (USB or a USB-C solar panel)
  bool charging;
  bool fault;          // DRV8833 nFAULT
  float string_a;      // string current from the cell (A): measured, or estimated from the duties
  float temp_ntc;      // carrier NTC (C), NaN without one; hardware-fresh: the nRF54 die (charging gate)
  bool charge_ok;      // charging allowed by the NTC window
  uint8_t charger_err; // nPM1300 charger error reason (latched until charging is enabled again), 0 = none
} power_status_t;

void power_init(void);
void power_kick(void);               // read now (ISR safe)
void power_get(power_status_t *s);
void power_lights_off_by_user(void); // tells dusk mode the lights went off
void power_apply_vbus_limit(void);   // after g.vbus_limit_ma changed
uint32_t power_fault_hold_ms(void);  // DRV8833 fault back-off: outputs must stay off this long (0 = free)
void power_fault_event(const char *why);   // record a fault (back-off), report "Driver fault" (hardware-fresh supply)
void power_ship_mode(void);
// nPM1300 RSTCAUSE from this boot (read once, then the nPM1300 error log is cleared), NPM_RST_* bits
#define NPM_RST_SHIPMODE_EXIT BIT(0)
#define NPM_RST_BOOT_MONITOR  BIT(1)
#define NPM_RST_WATCHDOG      BIT(2)
#define NPM_RST_LONG_PRESS    BIT(3)
#define NPM_RST_THERMAL       BIT(4)
#define NPM_RST_VSYS_LOW      BIT(5)
#define NPM_RST_SOFT          BIT(6)
uint8_t power_pmic_reset_cause(void);          // lights off, then the nPM1300's ship mode (the POWER button wakes it)
