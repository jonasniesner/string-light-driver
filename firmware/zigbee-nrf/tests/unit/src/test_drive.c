// Driver sequencing and the boost input current budget (lib/src/drive.c).
#include <math.h>
#include <zephyr/ztest.h>

#include "sld/drive.h"
#include "sld/light.h"

ZTEST(drive, test_on_sequence_v04) {
  sld_seq_step_t s[4];
  zassert_equal(sld_drive_sequence(true, true, true, s), 4);
  // BOOST_EN -> 10 ms -> BST_ON -> 8 ms -> nSLEEP -> 1 ms -> PWM
  zassert_equal(s[0].line, SLD_LINE_BOOST_EN);
  zassert_true(s[0].level);
  zassert_equal(s[0].wait_ms, 10);
  zassert_equal(s[1].line, SLD_LINE_BST_ON);
  zassert_true(s[1].wait_ms >= 8, "boost soft start");
  zassert_equal(s[2].line, SLD_LINE_NSLEEP);
  zassert_equal(s[2].wait_ms, 1);
  zassert_equal(s[3].line, SLD_LINE_PWM);
  zassert_true(s[3].level);
}

ZTEST(drive, test_off_sequence_is_the_reverse) {
  sld_seq_step_t s[4];
  zassert_equal(sld_drive_sequence(false, true, true, s), 4);
  const sld_line_t order[] = {SLD_LINE_PWM, SLD_LINE_NSLEEP, SLD_LINE_BST_ON, SLD_LINE_BOOST_EN};
  for (int i = 0; i < 4; i++) {
    zassert_equal(s[i].line, order[i], "step %d", i);
    zassert_false(s[i].level);
  }
}

// Never PWM with nSLEEP low, never nSLEEP without VM: in every on-sequence PWM is last and nSLEEP comes after the
// boost lines; in every off-sequence PWM stops first.
ZTEST(drive, test_ordering_on_every_board) {
  for (int be = 0; be <= 1; be++)
    for (int bo = 0; bo <= 1; bo++) {
      sld_seq_step_t s[4];
      const int n = sld_drive_sequence(true, be, bo, s);
      zassert_equal(n, 2 + be + bo);
      zassert_equal(s[n - 1].line, SLD_LINE_PWM);
      zassert_equal(s[n - 2].line, SLD_LINE_NSLEEP);
      const int m = sld_drive_sequence(false, be, bo, s);
      zassert_equal(m, n);
      zassert_equal(s[0].line, SLD_LINE_PWM);
      zassert_equal(s[1].line, SLD_LINE_NSLEEP);
    }
  sld_seq_step_t d[4];
  zassert_equal(sld_drive_sequence(true, false, false, d), 2, "diy: nSLEEP + PWM only");
}

ZTEST(drive, test_budget_two_strings_at_6v3) {
  const float full[2] = {1, 1};
  // worst case: both at 100 %, 6.27 V, cell at 3.3 V: 0.588 x 6.27 / (3.3 x 0.88) = 1.27 A -> scaled to 1.0 A
  const float vm = SLD_RAIL_6V3_V;
  zassert_true(sld_budget_input_a(full, 2, vm, 3.3f) > 1.0f);
  const float k = sld_budget_static_scale(full, 2, vm, 3.3f, SLD_BUDGET_A);
  zassert_true(k < 1.0f);
  const float scaled[2] = {full[0] * k, full[1] * k};
  zassert_true(sld_budget_input_a(scaled, 2, vm, 3.3f) <= SLD_BUDGET_A + 1e-4f);
  // flatter cell (3.0 V) needs more scaling
  zassert_true(sld_budget_static_scale(full, 2, vm, 3.0f, SLD_BUDGET_A) < k);
  zassert_true(sld_budget_static_scale(full, 2, vm, NAN, SLD_BUDGET_A) ==
               sld_budget_static_scale(full, 2, vm, 3.0f, SLD_BUDGET_A), "unknown cell: 3.0 V assumed");
}

ZTEST(drive, test_budget_every_case_fits) {
  for (int r = 0; r <= 1; r++)
    for (float vbat = 3.0f; vbat <= 4.21f; vbat += 0.1f)
      for (float a = 0; a <= 1.0f; a += 0.1f)
        for (float b = 0; b <= 1.0f; b += 0.1f) {
          const float vm = sld_rail_volts((sld_rail_t) r);
          const float d[2] = {a, b};
          const float k = sld_budget_static_scale(d, 2, vm, vbat, SLD_BUDGET_A);
          const float s[2] = {a * k, b * k};
          zassert_true(sld_budget_input_a(s, 2, vm, vbat) <= SLD_BUDGET_A + 1e-4f);
          zassert_true(k <= 1.0f && k > 0);
        }
}

ZTEST(drive, test_budget_no_scaling_at_4v7_one_string) {
  const float d[2] = {1, 0};
  zassert_within(sld_budget_static_scale(d, 2, SLD_RAIL_4V7_V, 3.3f, SLD_BUDGET_A), 1.0f, 1e-6f);
}

ZTEST(drive, test_budget_closed_loop) {
  sld_budget_t b;
  sld_budget_init(&b);
  zassert_within(sld_budget_update(&b, 0.5f, 1.0f), 1.0f, 1e-6f);
  const float k = sld_budget_update(&b, 1.25f, 1.0f);   // over: straight down to fit with margin
  zassert_within(k, 0.76f, 1e-3f);
  zassert_within(sld_budget_update(&b, 0.95f, 1.0f), k, 1e-6f, "between 90 and 100 %: hold");
  for (int i = 0; i < 100; i++) sld_budget_update(&b, 0.5f, 1.0f);
  zassert_within(b.scale, 1.0f, 1e-6f, "recovers to 1");
  zassert_within(sld_budget_update(&b, NAN, 1.0f), 1.0f, 1e-6f, "no reading: unchanged");
  for (int i = 0; i < 50; i++) sld_budget_update(&b, 50, 1.0f);
  zassert_true(b.scale >= 0.05f, "floor");
}

ZTEST_SUITE(drive, NULL, NULL, NULL, NULL, NULL);
