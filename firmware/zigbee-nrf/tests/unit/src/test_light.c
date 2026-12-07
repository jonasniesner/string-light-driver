// Light maths (lib/src/light.c): string-type duty caps, fades, gamma, identify flash timing.
#include <math.h>
#include <zephyr/ztest.h>

#include "sld/light.h"

ZTEST(light, test_string_type_caps) {
  zassert_within(sld_out_cap(3, true, 100), 1.0f, 1e-6f);
  zassert_within(sld_out_cap(2, true, 100), SLD_CAP_2XAA, 1e-6f);
  zassert_within(sld_out_cap(2, true, 50), SLD_CAP_2XAA * 0.5f, 1e-6f);
  zassert_within(sld_out_cap(SLD_CELLS_COIN, true, 100), SLD_CAP_COIN, 1e-6f);
  zassert_within(sld_out_cap(SLD_CELLS_COIN, false, 100), 1.0f, 1e-6f);   // no string types: board cap only
  zassert_within(sld_out_cap(2, false, 88), 0.88f, 1e-6f);   // DIY: no string types, board cap only
  zassert_within(sld_out_cap(3, false, 200), 1.0f, 1e-6f);   // clamped to 100 %
  zassert_within(sld_out_cap(3, false, 0), 0.1f, 1e-6f);     // and to >= 10 %
}

ZTEST(light, test_coin_cell_cap_matches_stock_current) {
  // 20-LED CR2032 micro string: ~65 mA stock; the 4.71 V rail drives it to the ~294 mA chopper limit (v0.3's)
  const float stock_ma = 65, limit_ma = 294;
  zassert_within(SLD_CAP_COIN, stock_ma / limit_ma, 0.01f);
  zassert_true(SLD_CAP_COIN >= 0.20f && SLD_CAP_COIN <= 0.25f);
  zassert_true(SLD_CAP_COIN < SLD_CAP_2XAA && SLD_CAP_2XAA < 1.0f, "profiles ordered coin < 2xAA < 3xAA");
  // the full-brightness duty of a coin-cell string never exceeds its cap
  zassert_within(sld_duty(1, 1, 1, sld_out_cap(SLD_CELLS_COIN, true, 100), 1, true), SLD_CAP_COIN, 1e-6f);
}

// The cap matrix: every string type x both rails (DIP switch). Expected values worked out by hand from the
// headroom rule (design - Vf) / (rail - Vf), Vf = 2.9 V: 4.69 -> 6.27 V = 1.79 / 3.37 = 0.5312.
ZTEST(light, test_cap_matrix) {
  static const struct { uint8_t cells; sld_rail_t rail; float cap; sld_match_t match; } M[] = {
      {1, SLD_RAIL_4V7, 0.22f, SLD_MATCH_OK},      {1, SLD_RAIL_6V3, 0.22f * 0.5312f, SLD_MATCH_OVER},
      {2, SLD_RAIL_4V7, 0.72f, SLD_MATCH_OK},      {2, SLD_RAIL_6V3, 0.72f * 0.5312f, SLD_MATCH_OVER},
      {3, SLD_RAIL_4V7, 1.00f, SLD_MATCH_OK},      {3, SLD_RAIL_6V3, 0.5312f, SLD_MATCH_OVER},
      {4, SLD_RAIL_4V7, 1.00f, SLD_MATCH_UNDER},   {4, SLD_RAIL_6V3, 1.00f, SLD_MATCH_OK},
  };
  for (size_t i = 0; i < ARRAY_SIZE(M); i++) {
    zassert_within(sld_type_cap(M[i].cells, M[i].rail), M[i].cap, 0.001f, "type %u rail %d", M[i].cells, M[i].rail);
    zassert_equal(sld_type_match(M[i].cells, M[i].rail), M[i].match, "type %u rail %d", M[i].cells, M[i].rail);
    zassert_within(sld_out_cap_rail(M[i].cells, M[i].rail, true, 50), M[i].cap * 0.5f, 0.001f);
    zassert_within(sld_out_cap_rail(M[i].cells, M[i].rail, false, 100), 1.0f, 1e-6f, "no string types: no cap");
  }
  zassert_equal(sld_type_rail(4), SLD_RAIL_6V3);
  zassert_equal(sld_type_rail(3), SLD_RAIL_4V7);
  zassert_within(sld_rail_volts(SLD_RAIL_6V3), 6.27f, 1e-6f);
}

// A mismatch never drives a string harder than on its own rail: average current through the string's resistance,
// proportional to duty x (VM - Vf), stays at or below its design value.
ZTEST(light, test_cap_never_exceeds_stock_current) {
  for (uint8_t c = 1; c <= SLD_CELLS_MAX; c++) {
    const float design = sld_type_cap(c, sld_type_rail(c)) * (sld_rail_volts(sld_type_rail(c)) - SLD_LED_VF);
    for (int r = 0; r <= 1; r++) {
      const float drive = sld_type_cap(c, (sld_rail_t) r) * (sld_rail_volts((sld_rail_t) r) - SLD_LED_VF);
      zassert_true(drive <= design + 1e-4f, "type %u rail %d: %f > %f", c, r, (double) drive, (double) design);
    }
  }
}

ZTEST(light, test_cells_from_ao) {
  zassert_equal(sld_cells_from_ao(4), 4);
  zassert_equal(sld_cells_from_ao(3.5f), 4);
  zassert_equal(sld_cells_from_ao(9), 4);
  zassert_equal(sld_cells_from_ao(1), SLD_CELLS_COIN);
  zassert_equal(sld_cells_from_ao(1.49f), SLD_CELLS_COIN);
  zassert_equal(sld_cells_from_ao(1.5f), 2);
  zassert_equal(sld_cells_from_ao(2), 2);
  zassert_equal(sld_cells_from_ao(2.49f), 2);
  zassert_equal(sld_cells_from_ao(2.5f), 3);
  zassert_equal(sld_cells_from_ao(3), 3);
  zassert_equal(sld_cells_from_ao(-7), SLD_CELLS_COIN);
}

ZTEST(light, test_fade) {
  float g = 0;
  for (int i = 0; i < 100; i++) g = sld_fade_step(g, true, 10, 2000);   // 1 s of a 2 s fade
  zassert_within(g, 0.5f, 1e-4f);
  for (int i = 0; i < 200; i++) g = sld_fade_step(g, true, 10, 2000);
  zassert_within(g, 1.0f, 1e-6f);   // saturates
  for (int i = 0; i < 300; i++) g = sld_fade_step(g, false, 10, 2000);
  zassert_within(g, 0.0f, 1e-6f);
  zassert_within(sld_fade_step(0, true, 10, 0), 1.0f, 1e-6f);    // no fade: instant
  zassert_within(sld_fade_step(1, false, 10, -5), 0.0f, 1e-6f);
}

ZTEST(light, test_level) {
  zassert_within(sld_level01(254), 1.0f, 1e-6f);
  zassert_within(sld_level01(127), 0.5f, 1e-6f);
  zassert_within(sld_level01(0), 1.0f / 254, 1e-6f);    // 0 behaves like the minimum level
  zassert_within(sld_level01(255), 1.0f, 1e-6f);        // 0xFF (invalid) clamps
}

ZTEST(light, test_duty_gamma_and_caps) {
  zassert_within(sld_duty(1, 1, 1, 1, 1, true), 1.0f, 1e-6f);
  zassert_within(sld_duty(1, 0.5f, 1, 1, 1, true), powf(0.5f, SLD_GAMMA), 1e-6f);
  zassert_within(sld_duty(0.5f, 1, 0.5f, 1, 1, true), powf(0.25f, SLD_GAMMA), 1e-6f);
  zassert_within(sld_duty(1, 1, 1, SLD_CAP_2XAA, 0.5f, true), SLD_CAP_2XAA * 0.5f, 1e-6f);
  zassert_within(sld_duty(1, 1, 1, 1, 1, false), 0.0f, 1e-6f);   // power switch off
  zassert_within(sld_duty(0, 1, 1, 1, 1, true), 0.0f, 1e-6f);
  zassert_within(sld_duty(2, 2, 2, 1, 1, true), 1.0f, 1e-6f);    // inputs clamp
}

ZTEST(light, test_flash_timing) {
  // 3 x (250 ms on, 250 ms off), then done
  zassert_true(sld_flash_lit(0));
  zassert_true(sld_flash_lit(249));
  zassert_false(sld_flash_lit(250));
  zassert_true(sld_flash_lit(500));
  zassert_true(sld_flash_lit(1000));
  zassert_false(sld_flash_lit(1250));
  zassert_false(sld_flash_done(1499));
  zassert_true(sld_flash_done(1500));
  zassert_false(sld_flash_lit(1500));
  int edges = 0;
  bool last = false;
  for (uint32_t t = 0; t < 2000; t++) {
    const bool l = sld_flash_lit(t);
    if (l && !last) edges++;
    last = l;
  }
  zassert_equal(edges, SLD_FLASH_COUNT);
}

ZTEST_SUITE(light, NULL, NULL, NULL, NULL, NULL);
