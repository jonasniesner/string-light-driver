// Wiring routing (lib/src/route.c): which DRV8833 input carries which duty for each string wiring.
#include <zephyr/ztest.h>

#include "sld/route.h"

static sld_pwm_ch_t ch[SLD_CH_COUNT];

ZTEST(route, test_two_2wire) {
  sld_route((float[]) {0.3f, 0.6f}, SLD_WIRING_TWO_2WIRE, ch);
  zassert_within(ch[SLD_CH_AIN1].duty, 0.3f, 1e-6f);
  zassert_within(ch[SLD_CH_AIN2].duty, 0.0f, 1e-6f);
  zassert_within(ch[SLD_CH_BIN1].duty, 0.6f, 1e-6f);
  zassert_within(ch[SLD_CH_BIN2].duty, 0.0f, 1e-6f);
  for (int i = 0; i < SLD_CH_COUNT; i++) zassert_false(ch[i].at_end);
}

ZTEST(route, test_3wire_common_anode) {
  sld_route((float[]) {0.3f, 0.6f}, SLD_WIRING_3WIRE_CA, ch);
  zassert_within(ch[SLD_CH_AIN1].duty, 1.0f, 1e-6f);   // COM held high
  zassert_within(ch[SLD_CH_AIN2].duty, 0.0f, 1e-6f);
  zassert_within(ch[SLD_CH_BIN2].duty, 0.3f, 1e-6f);   // set 1 lights while BIN2 is high
  zassert_within(ch[SLD_CH_BIN1].duty, 0.6f, 1e-6f);   // set 2 while BIN1 is high
  sld_route((float[]) {0, 0}, SLD_WIRING_3WIRE_CA, ch);
  zassert_within(ch[SLD_CH_AIN1].duty, 0.0f, 1e-6f);   // all off: COM released too
}

ZTEST(route, test_3wire_common_cathode_time_sliced) {
  sld_route((float[]) {1, 1}, SLD_WIRING_3WIRE_CC, ch);
  zassert_within(ch[SLD_CH_AIN1].duty, 0.0f, 1e-6f);
  zassert_within(ch[SLD_CH_AIN2].duty, 1.0f, 1e-6f);   // COM held low
  zassert_within(ch[SLD_CH_BIN1].duty, 0.5f, 1e-6f);
  zassert_false(ch[SLD_CH_BIN1].at_end);
  zassert_within(ch[SLD_CH_BIN2].duty, 0.5f, 1e-6f);
  zassert_true(ch[SLD_CH_BIN2].at_end);
  // the two pulses never overlap: BIN1 is high in [0, a/2), BIN2 in [1 - b/2, 1)
  for (float a = 0; a <= 1; a += 0.1f)
    for (float b = 0; b <= 1; b += 0.1f) {
      sld_route((float[]) {a, b}, SLD_WIRING_3WIRE_CC, ch);
      zassert_true(ch[SLD_CH_BIN1].duty <= 1 - ch[SLD_CH_BIN2].duty + 1e-6f);
    }
}

ZTEST(route, test_clamps_and_bad_wiring) {
  sld_route((float[]) {2, -1}, (sld_wiring_t) 7, ch);   // unknown wiring = two 2-wire strings
  zassert_within(ch[SLD_CH_AIN1].duty, 1.0f, 1e-6f);
  zassert_within(ch[SLD_CH_BIN1].duty, 0.0f, 1e-6f);
}

ZTEST_SUITE(route, NULL, NULL, NULL, NULL, NULL);
