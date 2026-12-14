// Protection logic for the v0.4 PCB (no Zephyr; hardware/SPEC.md section 9): DRV8833 fault back-off, the carrier
// NTC (charging only between 0 and 45 C) and the fuel-gauge correction for the string current, which bypasses the
// nPM1300's current sense.
#pragma once
#include <stdbool.h>
#include <stdint.h>

// ---- DRV8833 nFAULT: lights off, retry with back-off --------------------------------------------------------------
#define SLD_FAULT_FIRST_MS 1000     // first hold-off
#define SLD_FAULT_MAX_MS   60000    // back-off doubles up to this
#define SLD_FAULT_CLEAR_MS 120000   // this long without a fault resets the back-off

typedef struct {
  uint32_t backoff_ms;   // the next hold-off
  int64_t hold_until;    // outputs held off until this uptime (ms)
  int64_t last_fault;    // uptime of the last fault, -1 = none
  uint32_t count;        // faults seen
} sld_fault_t;

void sld_fault_init(sld_fault_t *f);
// nFAULT seen at now: hold the outputs off for the current back-off, then double it.
void sld_fault_event(sld_fault_t *f, int64_t now);
// Outputs must stay off (time left in ms, 0 = free to drive).
uint32_t sld_fault_hold_ms(sld_fault_t *f, int64_t now);

// ---- carrier NTC (TH1 10 k B3380 to GND, R2 10 k from NTC_EN; the ADC reads the middle) ---------------------------
#define SLD_NTC_R_SERIES 10000.0f
#define SLD_NTC_R25      10000.0f
#define SLD_NTC_BETA     3380.0f
#define SLD_CHARGE_MIN_C 0.0f       // no charging below (outdoor Christmas lights) ...
#define SLD_CHARGE_MAX_C 45.0f      // ... or above
#define SLD_CHARGE_HYST_C 2.0f      // resume 2 C inside the window

// Temperature (C) from the divider ratio Vsense / Ven (0..1); NaN when open / shorted.
float sld_ntc_celsius(float ratio);
// Charging allowed at temp_c, given whether it was allowed before (hysteresis). NaN = unknown = not allowed.
bool sld_charge_temp_ok(bool was_ok, float temp_c);
// The same for a window min_c..max_c (hardware-fresh: no cell NTC, so the window is applied to the nPM1300 die and
// nRF54 temperatures with some margin, 5..45 C).
bool sld_charge_temp_ok_range(bool was_ok, float temp_c, float min_c, float max_c);

// ---- fuel gauge: battery current of the strings ---------------------------------------------------------------------
// The strings draw from the cell through the boost, past the nPM1300's current sense. Estimated battery current (A)
// for the output duties (post cap): each output at 100 % takes about full_ma from the cell (hardware/SPEC.md
// section 8: ~150 mA per string at 100 %).
float sld_string_battery_a(const float *duty, int n, float full_ma);
// A boost-input current-sense reading (mV at the ADC) in A: mv / mv_per_a (the sense resistor x amplifier gain).
// NaN in, or a negative reading, gives NaN / 0.
float sld_isense_amps(float mv, float mv_per_a);
// The string current to add for the fuel gauge: the measured one when the board has a sense ADC (not NaN), else the
// duty estimate.
float sld_string_current_a(float measured_a, const float *duty, int n, float full_ma);
// Battery current for the nRF Fuel Gauge (A, discharge positive): what the nPM1300 measured (the XIAO) plus the
// strings, which bypass its sense resistor.
float sld_gauge_battery_a(float pmic_discharge_a, float string_a);
