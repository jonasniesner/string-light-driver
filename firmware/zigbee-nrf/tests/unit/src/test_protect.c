// Protection logic (lib/src/protect.c): DRV8833 fault back-off, NTC temperature + charging window, gauge load.
#include <math.h>
#include <zephyr/ztest.h>

#include "sld/protect.h"

ZTEST(protect, test_fault_backoff_doubles_and_caps) {
  sld_fault_t f;
  sld_fault_init(&f);
  zassert_equal(sld_fault_hold_ms(&f, 0), 0);
  sld_fault_event(&f, 1000);
  zassert_equal(sld_fault_hold_ms(&f, 1000), 1000);
  zassert_equal(sld_fault_hold_ms(&f, 2000), 0, "retry after 1 s");
  sld_fault_event(&f, 2100);
  zassert_equal(sld_fault_hold_ms(&f, 2100), 2000, "then 2 s");
  sld_fault_event(&f, 4200);
  zassert_equal(sld_fault_hold_ms(&f, 4200), 4000, "then 4 s");
  for (int i = 0; i < 10; i++) sld_fault_event(&f, 5000 + i);
  zassert_equal(sld_fault_hold_ms(&f, 6000), SLD_FAULT_MAX_MS - 991, "capped at 60 s");
  zassert_equal(f.count, 13);
}

ZTEST(protect, test_fault_backoff_resets_after_quiet_time) {
  sld_fault_t f;
  sld_fault_init(&f);
  sld_fault_event(&f, 0);
  sld_fault_event(&f, 1500);
  sld_fault_event(&f, 4000);
  zassert_equal(f.backoff_ms, 8000);
  sld_fault_hold_ms(&f, 4000 + SLD_FAULT_CLEAR_MS);
  zassert_equal(f.backoff_ms, SLD_FAULT_FIRST_MS);
  sld_fault_event(&f, 200000);
  zassert_equal(sld_fault_hold_ms(&f, 200000), SLD_FAULT_FIRST_MS);
}

ZTEST(protect, test_ntc_temperature) {
  zassert_within(sld_ntc_celsius(0.5f), 25.0f, 0.01f);          // 10 k = 25 C
  // B3380: 0 C = 27.2 k, 45 C = 4.9 k (Murata NCP / TDK B57 tables, within 3 %)
  zassert_within(sld_ntc_celsius(27200.0f / 37200.0f), 0.0f, 1.0f);
  zassert_within(sld_ntc_celsius(4900.0f / 14900.0f), 45.0f, 1.0f);
  zassert_true(sld_ntc_celsius(0.2f) > sld_ntc_celsius(0.8f), "hotter = lower resistance = lower ratio");
  zassert_true(isnan(sld_ntc_celsius(0.999f)), "open");
  zassert_true(isnan(sld_ntc_celsius(0.0f)), "short");
}

ZTEST(protect, test_charge_window_with_hysteresis) {
  zassert_true(sld_charge_temp_ok(true, 20));
  zassert_false(sld_charge_temp_ok(true, -0.5f), "no charging below 0 C");
  zassert_false(sld_charge_temp_ok(true, 45.5f), "or above 45 C");
  zassert_true(sld_charge_temp_ok(true, 0.0f));
  zassert_false(sld_charge_temp_ok(false, 1.0f), "resumes only 2 C inside the window");
  zassert_true(sld_charge_temp_ok(false, 2.0f));
  zassert_false(sld_charge_temp_ok(false, 44.0f));
  zassert_true(sld_charge_temp_ok(false, 43.0f));
  zassert_false(sld_charge_temp_ok(true, NAN), "unknown temperature: no charging");
}

ZTEST(protect, test_string_battery_current) {
  zassert_within(sld_string_battery_a((float[]) {1, 0}, 2, 150), 0.150f, 1e-6f);
  zassert_within(sld_string_battery_a((float[]) {0.5f, 1}, 2, 150), 0.225f, 1e-6f);
  zassert_within(sld_string_battery_a((float[]) {2, -1}, 2, 150), 0.150f, 1e-6f);
  zassert_within(sld_string_battery_a((float[]) {0.3f}, 1, 100), 0.030f, 1e-6f);
}

ZTEST(protect, test_boost_current_sense) {
  zassert_within(sld_isense_amps(150, 1000), 0.150f, 1e-6f);    // 1 V/A
  zassert_within(sld_isense_amps(-3, 1000), 0.0f, 1e-6f);       // offset below zero
  zassert_true(isnan(sld_isense_amps(NAN, 1000)));
  zassert_true(isnan(sld_isense_amps(100, 0)), "no scale: no reading");
}

ZTEST(protect, test_gauge_uses_measured_string_current) {
  const float duty[2] = {1, 1};
  zassert_within(sld_string_current_a(0.120f, duty, 2, 150), 0.120f, 1e-6f, "measured wins");
  zassert_within(sld_string_current_a(NAN, duty, 2, 150), 0.300f, 1e-6f, "no sense ADC: estimate");
  // XIAO 5 mA discharge (nPM1300) + strings 120 mA = 125 mA from the cell
  zassert_within(sld_gauge_battery_a(0.005f, 0.120f), 0.125f, 1e-6f);
  // charging at 300 mA (negative) while the strings take 120 mA: net 180 mA into the cell
  zassert_within(sld_gauge_battery_a(-0.300f, 0.120f), -0.180f, 1e-6f);
  zassert_within(sld_gauge_battery_a(0.005f, NAN), 0.005f, 1e-6f);
}

ZTEST_SUITE(protect, NULL, NULL, NULL, NULL, NULL);
