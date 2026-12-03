// Effects engine (lib/src/fx.c): table, frame timing, speed scaling, deterministic shapes, ranges, Sunset end.
#include <math.h>
#include <zephyr/ztest.h>

#include "sld/fx.h"

// zassert_within() evaluates its argument more than once: step the effect exactly once per check
#define WITHIN(expr, exp, d) do { const float v_ = (expr); zassert_within(v_, (exp), (d)); } while (0)

static uint32_t s_lcg;
static uint32_t lcg(void) { return s_lcg = s_lcg * 1664525u + 1013904223u; }

// Step an effect by total_ms in steps of dt_ms; returns the last level
static float run(fx_state_t *s, uint32_t total_ms, uint32_t dt_ms, float speed, bool *done) {
  float v = 0;
  bool d = false;
  for (uint32_t t = 0; t < total_ms; t += dt_ms) {
    v = fx_step(s, dt_ms, speed, &d);
    if (d && done) *done = true;
  }
  return v;
}

static void before(void *f) { ARG_UNUSED(f); fx_set_rng(NULL); fx_seed(1); }

ZTEST(fx, test_names) {
  zassert_str_equal(fx_name(0), "None");
  zassert_str_equal(fx_name(1), "Steady");
  zassert_str_equal(fx_name(13), "Sunrise");
  zassert_str_equal(fx_name(14), "Sunset");
  zassert_str_equal(fx_name(FX_COUNT), "Morse");
  zassert_str_equal(fx_name(-1), "?");
  zassert_str_equal(fx_name(FX_COUNT + 1), "?");
  zassert_equal(FX_COUNT, 24);
}

ZTEST(fx, test_start_clamps_index) {
  fx_state_t s;
  fx_start(&s, 99);
  zassert_equal(s.idx, 0);
  fx_start(&s, -3);
  zassert_equal(s.idx, 0);
  fx_start(&s, 9);
  zassert_equal(s.idx, 9);
  zassert_true(s.initial);
}

ZTEST(fx, test_none_and_steady_are_full) {
  fx_state_t s;
  bool done = false;
  for (int idx = 0; idx <= 1; idx++) {
    fx_start(&s, idx);
    WITHIN(run(&s, 5000, 10, 1, &done), 1.0f, 1e-6f);
  }
  zassert_false(done);
}

ZTEST(fx, test_first_frame_is_immediate_then_held) {
  fx_state_t s;
  bool done;
  fx_start(&s, 9);   // Breathe, 30 ms frames: mix(0.05, 1, sine(t, 5)) = 0.05 at t = 0
  zassert_equal(fx_ms_to_next_frame(&s), 0);
  WITHIN(fx_step(&s, 0, 1, &done), 0.05f, 1e-5f);
  zassert_equal(fx_ms_to_next_frame(&s), 30);
  WITHIN(fx_step(&s, 10, 1, &done), 0.05f, 1e-5f);   // between frames: last value
  zassert_equal(fx_ms_to_next_frame(&s), 20);
  zassert_equal(fx_interval_ms(9), 30);
  zassert_equal(fx_interval_ms(22), 10);   // Strobe
  zassert_equal(fx_interval_ms(99), 1000);
}

ZTEST(fx, test_breathe_shape_and_speed) {
  fx_state_t s;
  fx_start(&s, 9);
  // peak of the 5 s breath at 2.5 s
  WITHIN(run(&s, 2500 + 30, 30, 1, NULL), 1.0f, 0.01f);
  // twice the speed: the peak comes after 1.25 s
  fx_start(&s, 9);
  WITHIN(run(&s, 1250 + 30, 30, 2, NULL), 1.0f, 0.01f);
  // speed <= 0 is treated as 1x
  fx_start(&s, 9);
  WITHIN(run(&s, 2500 + 30, 30, 0, NULL), 1.0f, 0.01f);
}

ZTEST(fx, test_strobe_and_double_flash) {
  fx_state_t s;
  bool done;
  fx_start(&s, 22);   // Strobe: on for the first 30 % of each 100 ms
  WITHIN(fx_step(&s, 0, 1, &done), 1.0f, 1e-6f);
  WITHIN(run(&s, 50, 10, 1, NULL), 0.0f, 1e-6f);
  fx_start(&s, 23);   // Double flash: pulses at 0 and 0.15 s of each second
  WITHIN(fx_step(&s, 0, 1, &done), 1.0f, 1e-6f);
  WITHIN(run(&s, 100, 10, 1, NULL), 0.0f, 1e-6f);   // t = 0.1
  WITHIN(run(&s, 60, 10, 1, NULL), 1.0f, 1e-6f);    // t = 0.16
}

ZTEST(fx, test_morse_starts_with_M) {
  fx_state_t s;
  bool done;
  fx_start(&s, 24);   // "MERRY XMAS": M = dash dash, 1 unit = 0.2 s, a dash = 3 units on
  WITHIN(fx_step(&s, 0, 1, &done), 1.0f, 1e-6f);
  WITHIN(run(&s, 500, 20, 1, NULL), 1.0f, 1e-6f);   // t = 0.5: still the first dash
  WITHIN(run(&s, 200, 20, 1, NULL), 0.0f, 1e-6f);   // t = 0.7: the gap
  WITHIN(run(&s, 200, 20, 1, NULL), 1.0f, 1e-6f);   // t = 0.9: second dash
}

ZTEST(fx, test_sunrise_and_sunset) {
  fx_state_t s;
  bool done = false;
  fx_start(&s, 13);
  WITHIN(run(&s, 900000 + 500, 500, 1, &done), 0.5f, 0.01f);   // smoothstep(0.5) = 0.5
  WITHIN(run(&s, 900000, 500, 1, &done), 1.0f, 0.001f);
  zassert_false(done);

  fx_start(&s, 14);
  done = false;
  WITHIN(run(&s, 900000 + 500, 500, 1, &done), 0.5f, 0.01f);
  zassert_false(done);
  run(&s, 900000, 500, 1, &done);
  zassert_true(done, "Sunset must ask for Off after 30 min at 1x");
  // 4x: done after 7.5 min
  fx_start(&s, 14);
  done = false;
  run(&s, 450000 + 1000, 500, 4, &done);
  zassert_true(done);
}

ZTEST(fx, test_every_effect_stays_in_range) {
  fx_state_t s;
  const float speeds[] = {0.25f, 1, 4};
  for (int idx = 0; idx <= FX_COUNT; idx++) {
    for (size_t k = 0; k < ARRAY_SIZE(speeds); k++) {
      fx_start(&s, idx);
      for (int i = 0; i < 6000; i++) {   // 60 s in 10 ms ticks
        bool done;
        const float v = fx_step(&s, 10, speeds[k], &done);
        zassert_true(v >= 0 && v <= 1 && !isnan(v), "fx %d (%s) speed %.2f: %f", idx, fx_name(idx),
                     (double) speeds[k], (double) v);
      }
    }
  }
}

ZTEST(fx, test_random_effects_use_injected_rng) {
  fx_state_t a, b;
  float va[200], vb[200];
  for (int idx = 15; idx <= 21; idx++) {   // Candle .. Disco: random
    fx_set_rng(lcg);
    s_lcg = 42;
    fx_start(&a, idx);
    for (int i = 0; i < 200; i++) { bool d; va[i] = fx_step(&a, 50, 1, &d); }
    s_lcg = 42;
    fx_start(&b, idx);
    for (int i = 0; i < 200; i++) { bool d; vb[i] = fx_step(&b, 50, 1, &d); }
    zassert_mem_equal(va, vb, sizeof va, "fx %d not deterministic for a given random source", idx);
    // and it does vary over 10 s
    float lo = 1, hi = 0;
    for (int i = 0; i < 200; i++) { lo = fminf(lo, va[i]); hi = fmaxf(hi, va[i]); }
    zassert_true(hi - lo > 0.05f, "fx %d (%s) is flat", idx, fx_name(idx));
  }
  fx_set_rng(NULL);
}

ZTEST(fx, test_combination_cycles_patterns) {
  fx_state_t s;
  bool done;
  fx_start(&s, 2);   // Combination: classic1 mode 1 + (t / 8) % 6, 8 s each; t = 16..24 s = mode 3 (Slo-Glo)
  run(&s, 20000, 30, 1, NULL);
  // Slo-Glo at t ~ 20 s: phase(20, 8) = 0.5 -> 0.03 (dark half)
  WITHIN(fx_step(&s, 30, 1, &done), 0.03f, 0.02f);
}

ZTEST_SUITE(fx, NULL, NULL, before, NULL, NULL);
