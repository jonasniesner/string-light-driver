// Battery logic (lib/src/battery.c): LiPo curve, low-battery cap / cut-off / recovery, ZCL encodings.
#include <math.h>
#include <zephyr/ztest.h>

#include "sld/battery.h"

ZTEST(battery, test_lipo_curve) {
  zassert_within(sld_lipo_percent(3.0f), 0.0f, 1e-6f);
  zassert_within(sld_lipo_percent(3.30f), 0.0f, 1e-6f);
  zassert_within(sld_lipo_percent(3.84f), 50.0f, 1e-3f);
  zassert_within(sld_lipo_percent(3.845f), 52.5f, 0.01f);   // linear between points
  zassert_within(sld_lipo_percent(4.20f), 100.0f, 1e-6f);
  zassert_within(sld_lipo_percent(4.35f), 100.0f, 1e-6f);
  zassert_true(isnan(sld_lipo_percent(NAN)));
  float last = -1;
  for (float v = 3.2f; v < 4.3f; v += 0.005f) {   // monotonic
    const float p = sld_lipo_percent(v);
    zassert_true(p >= last, "not monotonic at %.3f V", (double) v);
    last = p;
  }
}

ZTEST(battery, test_cutoff_needs_two_low_readings) {
  sld_bat_t b;
  sld_bat_init(&b);
  zassert_equal(sld_bat_update(&b, 3.25f, false), SLD_BAT_NONE);
  zassert_false(b.cutoff);
  zassert_within(b.cap, SLD_LOWBAT_CAP, 1e-6f);
  zassert_equal(sld_bat_update(&b, 3.25f, false), SLD_BAT_CUTOFF);
  zassert_true(b.cutoff);
  // a dip and a good reading in between resets the count
  sld_bat_init(&b);
  sld_bat_update(&b, 3.25f, false);
  sld_bat_update(&b, 3.35f, false);
  zassert_equal(sld_bat_update(&b, 3.25f, false), SLD_BAT_NONE);
  zassert_false(b.cutoff);
}

ZTEST(battery, test_recovery_hysteresis) {
  sld_bat_t b;
  sld_bat_init(&b);
  sld_bat_update(&b, 3.2f, false);
  sld_bat_update(&b, 3.2f, false);
  zassert_true(b.cutoff);
  zassert_equal(sld_bat_update(&b, 3.45f, false), SLD_BAT_NONE);   // rested a bit: still cut off
  zassert_true(b.cutoff);
  zassert_equal(sld_bat_update(&b, 3.55f, false), SLD_BAT_RECOVERED);
  zassert_false(b.cutoff);
  zassert_within(b.cap, 1.0f, 1e-6f);
}

ZTEST(battery, test_usb_clears_everything) {
  sld_bat_t b;
  sld_bat_init(&b);
  sld_bat_update(&b, 3.2f, false);
  sld_bat_update(&b, 3.2f, false);
  zassert_equal(sld_bat_update(&b, 3.2f, true), SLD_BAT_RECOVERED);
  zassert_false(b.cutoff);
  zassert_within(b.cap, 1.0f, 1e-6f);
  zassert_equal(b.low_count, 0);
  zassert_equal(sld_bat_update(&b, NAN, false), SLD_BAT_NONE);   // no reading: no change
}

ZTEST(battery, test_ship_mode_below_3v) {
  sld_bat_t b;
  sld_bat_init(&b);
  zassert_equal(sld_bat_update(&b, 2.95f, false), SLD_BAT_NONE);
  zassert_equal(sld_bat_update(&b, 2.95f, false), SLD_BAT_SHIP, "two readings below 3.0 V: ship mode");
  sld_bat_init(&b);
  sld_bat_update(&b, 2.95f, false);
  zassert_equal(sld_bat_update(&b, 2.95f, true), SLD_BAT_NONE, "never on USB");
  zassert_equal(b.ship_count, 0);
}

ZTEST(battery, test_brightness_cap) {
  sld_bat_t b;
  sld_bat_init(&b);
  sld_bat_update(&b, 3.39f, false);
  zassert_within(b.cap, SLD_LOWBAT_CAP, 1e-6f);
  sld_bat_update(&b, 3.41f, false);
  zassert_within(b.cap, 1.0f, 1e-6f);
}

ZTEST(battery, test_zcl_encodings) {
  zassert_equal(sld_zcl_battery_voltage(3.74f), 37);
  zassert_equal(sld_zcl_battery_voltage(4.2f), 42);
  zassert_equal(sld_zcl_battery_voltage(30.0f), 255);
  zassert_equal(sld_zcl_battery_voltage(NAN), 0);
  zassert_equal(sld_zcl_battery_percent(50), 100);
  zassert_equal(sld_zcl_battery_percent(100), 200);
  zassert_equal(sld_zcl_battery_percent(150), 200);
  zassert_equal(sld_zcl_battery_percent(-3), 0);
  zassert_equal(sld_zcl_battery_percent(12.3f), 25);
  zassert_equal(sld_zcl_battery_percent(NAN), 0xFF);
}

ZTEST(battery, test_vbus_limit_settings) {
  zassert_equal(sld_vbus_limit_ma(100), 100);
  zassert_equal(sld_vbus_limit_ma(299), 100);
  zassert_equal(sld_vbus_limit_ma(300), 500);
  zassert_equal(sld_vbus_limit_ma(500), 500);
  zassert_equal(sld_vbus_limit_ma(649), 600);
  zassert_equal(sld_vbus_limit_ma(1500), 1500);
  zassert_equal(sld_vbus_limit_ma(5000), 1500);
  zassert_equal(sld_vbus_limit_ma(-1), 100);
  zassert_equal(sld_vbus_limit_ma(NAN), 100);
}

ZTEST_SUITE(battery, NULL, NULL, NULL, NULL, NULL);
