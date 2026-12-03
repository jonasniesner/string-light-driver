// Dusk mode state machine (lib/src/dusk.c).
#include <math.h>
#include <zephyr/ztest.h>

#include "sld/dusk.h"

#define MINS(m) ((int64_t) (m) * 60000)
#define HOUR(h) ((int64_t) ((h) * 3600000.0))

static const sld_dusk_cfg_t CFG = {.confirm_ms = 10 * 60000, .on_hours = 6};
static sld_dusk_t d;
static int64_t now;

// Feed a constant power state (VBUS from a USB-C solar panel) for `ms`, one reading a minute; returns the first action seen
static sld_dusk_action_t feed(const sld_dusk_cfg_t *c, bool en, sld_daylight_t v, int64_t ms) {
  sld_dusk_action_t first = SLD_DUSK_NONE;
  for (int64_t end = now + ms; now < end; now += 60000) {
    const sld_dusk_action_t a = sld_dusk_update(&d, c, en, v, now);
    if (a && !first) first = a;
  }
  return first;
}

static void before(void *f) { ARG_UNUSED(f); sld_dusk_init(&d); now = 0; }

ZTEST(dusk, test_boot_in_the_dark_does_nothing) {
  zassert_equal(feed(&CFG, true, SLD_DARK, HOUR(12)), SLD_DUSK_NONE);
  zassert_equal(d.state, SLD_DUSK_WAIT_DAY);
}

ZTEST(dusk, test_dusk_turns_on_after_confirm_time) {
  zassert_equal(feed(&CFG, true, SLD_DAYLIGHT, HOUR(2)), SLD_DUSK_NONE);   // daylight
  zassert_equal(d.state, SLD_DUSK_DAY);
  zassert_equal(feed(&CFG, true, SLD_DARK, MINS(9)), SLD_DUSK_NONE, "not before N minutes");
  zassert_equal(feed(&CFG, true, SLD_DARK, MINS(2)), SLD_DUSK_TURN_ON);
  zassert_equal(d.state, SLD_DUSK_ON);
}

ZTEST(dusk, test_cloud_does_not_trigger) {
  feed(&CFG, true, SLD_DAYLIGHT, HOUR(1));
  zassert_equal(feed(&CFG, true, SLD_DARK, MINS(5)), SLD_DUSK_NONE);   // panel shaded / cable wiggle, 5 min
  zassert_equal(feed(&CFG, true, SLD_DAYLIGHT, MINS(1)), SLD_DUSK_NONE);
  zassert_equal(feed(&CFG, true, SLD_DARK, MINS(9)), SLD_DUSK_NONE, "the dark run restarted");
}

ZTEST(dusk, test_off_after_on_hours) {
  feed(&CFG, true, SLD_DAYLIGHT, HOUR(1));
  zassert_equal(feed(&CFG, true, SLD_DARK, MINS(11)), SLD_DUSK_TURN_ON);
  zassert_equal(feed(&CFG, true, SLD_DARK, HOUR(5.5)), SLD_DUSK_NONE);
  zassert_equal(feed(&CFG, true, SLD_DARK, HOUR(1)), SLD_DUSK_TURN_OFF);
  zassert_equal(feed(&CFG, true, SLD_DARK, HOUR(6)), SLD_DUSK_NONE, "once per night");
  zassert_equal(feed(&CFG, true, SLD_DAYLIGHT, HOUR(1)), SLD_DUSK_NONE);   // next morning
  zassert_equal(feed(&CFG, true, SLD_DARK, MINS(11)), SLD_DUSK_TURN_ON, "and again the next evening");
}

ZTEST(dusk, test_until_dawn) {
  sld_dusk_cfg_t c = CFG;
  c.on_hours = 0;
  feed(&c, true, SLD_DAYLIGHT, HOUR(1));
  zassert_equal(feed(&c, true, SLD_DARK, MINS(11)), SLD_DUSK_TURN_ON);
  zassert_equal(feed(&c, true, SLD_DARK, HOUR(14)), SLD_DUSK_NONE);
  zassert_equal(feed(&c, true, SLD_DAYLIGHT, MINS(9)), SLD_DUSK_NONE, "dawn needs N minutes of daylight");
  zassert_equal(feed(&c, true, SLD_DAYLIGHT, MINS(2)), SLD_DUSK_TURN_OFF);
  zassert_equal(d.state, SLD_DUSK_DAY, "daylight already confirmed: ready for tonight");
}

ZTEST(dusk, test_dawn_before_the_hours_are_up) {
  sld_dusk_cfg_t c = CFG;
  c.on_hours = 20;
  feed(&c, true, SLD_DAYLIGHT, HOUR(1));
  feed(&c, true, SLD_DARK, MINS(11));
  zassert_equal(d.state, SLD_DUSK_ON);
  zassert_equal(feed(&c, true, SLD_DAYLIGHT, MINS(11)), SLD_DUSK_TURN_OFF);
}

ZTEST(dusk, test_manual_off_ends_the_night) {
  feed(&CFG, true, SLD_DAYLIGHT, HOUR(1));
  zassert_equal(feed(&CFG, true, SLD_DARK, MINS(11)), SLD_DUSK_TURN_ON);
  sld_dusk_lights_off(&d);
  zassert_equal(feed(&CFG, true, SLD_DARK, HOUR(10)), SLD_DUSK_NONE, "stays off until the next day");
  sld_dusk_lights_off(&d);   // harmless when not on
  zassert_equal(d.state, SLD_DUSK_WAIT_DAY);
}

ZTEST(dusk, test_disabled_and_missing_readings) {
  zassert_equal(feed(&CFG, false, SLD_DAYLIGHT, HOUR(1)), SLD_DUSK_NONE);
  zassert_equal(feed(&CFG, false, SLD_DARK, HOUR(1)), SLD_DUSK_NONE);
  zassert_equal(d.state, SLD_DUSK_WAIT_DAY);
  feed(&CFG, true, SLD_DAYLIGHT, HOUR(1));
  zassert_equal(feed(&CFG, true, SLD_LIGHT_UNKNOWN, HOUR(2)), SLD_DUSK_NONE);   // no reading: no change
  zassert_equal(d.state, SLD_DUSK_DAY);
  feed(&CFG, true, SLD_DARK, MINS(11));
  zassert_equal(feed(&CFG, false, SLD_DARK, MINS(1)), SLD_DUSK_NONE, "disabling leaves the lights alone");
  zassert_equal(d.state, SLD_DUSK_WAIT_DAY);
}

ZTEST_SUITE(dusk, NULL, NULL, before, NULL, NULL);
