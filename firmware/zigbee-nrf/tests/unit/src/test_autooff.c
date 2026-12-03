// Auto-off timer logic (lib/src/autooff.c).
#include <zephyr/ztest.h>

#include "sld/autooff.h"

#define H(h) ((int64_t) ((h) * 3600000.0))

ZTEST(autooff, test_arms_while_on) {
  sld_autooff_t t;
  sld_autooff_restart(&t, true, 6, 1000);
  zassert_true(t.armed);
  zassert_equal(sld_autooff_remaining_ms(&t, 1000), H(6));
  zassert_false(sld_autooff_expired(&t, 1000 + H(6) - 1));
  zassert_true(sld_autooff_expired(&t, 1000 + H(6)));
  zassert_false(t.armed, "fires once");
  zassert_false(sld_autooff_expired(&t, 1000 + H(7)));
  zassert_equal(sld_autooff_remaining_ms(&t, 0), -1);
}

ZTEST(autooff, test_never_and_off) {
  sld_autooff_t t;
  sld_autooff_restart(&t, true, 0, 0);   // 0 h = never
  zassert_false(t.armed);
  zassert_false(sld_autooff_expired(&t, H(100)));
  sld_autooff_restart(&t, false, 6, 0);   // all outputs off: disarmed
  zassert_false(t.armed);
}

ZTEST(autooff, test_restart_on_every_on_or_change) {
  sld_autooff_t t;
  sld_autooff_restart(&t, true, 1, 0);
  sld_autooff_restart(&t, true, 1, H(0.75));   // another On 45 min later: a fresh hour
  zassert_false(sld_autooff_expired(&t, H(1.5)));
  zassert_true(sld_autooff_expired(&t, H(1.75)));
  sld_autooff_restart(&t, true, 0.5f, H(2));   // setting changed: restarts with the new value
  zassert_equal(sld_autooff_remaining_ms(&t, H(2)), H(0.5));
  zassert_equal(sld_autooff_remaining_ms(&t, H(3)), 0);
}

ZTEST_SUITE(autooff, NULL, NULL, NULL, NULL, NULL);
