#include "sld/drive.h"

#include <math.h>

int sld_drive_sequence(bool on, bool has_boost_en, bool has_bst_on, sld_seq_step_t out[4]) {
  int n = 0;
  if (on) {
    if (has_boost_en) out[n++] = (sld_seq_step_t) {SLD_LINE_BOOST_EN, true, has_bst_on ? SLD_SEQ_LOADSW_MS : 5};
    if (has_bst_on) out[n++] = (sld_seq_step_t) {SLD_LINE_BST_ON, true, SLD_SEQ_BOOST_MS};
    out[n++] = (sld_seq_step_t) {SLD_LINE_NSLEEP, true, SLD_SEQ_DRV_MS};
    out[n++] = (sld_seq_step_t) {SLD_LINE_PWM, true, 0};
  } else {
    out[n++] = (sld_seq_step_t) {SLD_LINE_PWM, false, 0};
    out[n++] = (sld_seq_step_t) {SLD_LINE_NSLEEP, false, 0};
    if (has_bst_on) out[n++] = (sld_seq_step_t) {SLD_LINE_BST_ON, false, 0};
    if (has_boost_en) out[n++] = (sld_seq_step_t) {SLD_LINE_BOOST_EN, false, 0};
  }
  return n;
}

static float raw_sum(const float *duty, int n) {
  float s = 0;
  for (int i = 0; i < n; i++) s += duty[i] < 0 ? 0 : (duty[i] > 1 ? 1 : duty[i]);
  return s;
}

// Input current (A) per unit of (clamped) summed duty
static float amps_per_duty(float vm, float vbat) {
  if (!(vbat > 0)) vbat = 3.0f;
  return SLD_CHOP_A * vm / (vbat * SLD_BOOST_EFF);
}

float sld_budget_input_a(const float *duty, int n, float vm, float vbat) {
  const float s = raw_sum(duty, n);
  return (s > 1 ? 1 : s) * amps_per_duty(vm, vbat);
}

float sld_budget_static_scale(const float *duty, int n, float vm, float vbat, float limit_a) {
  const float max_sum = limit_a / amps_per_duty(vm, vbat);   // the summed duty that fits
  const float s = raw_sum(duty, n);
  return (max_sum >= 1 || s <= max_sum) ? 1.0f : max_sum / s;
}

void sld_budget_init(sld_budget_t *b) { b->scale = 1; }

float sld_budget_update(sld_budget_t *b, float measured_a, float limit_a) {
  if (isnan(measured_a)) return b->scale;
  if (measured_a > limit_a) {
    const float fit = b->scale * limit_a * 0.95f / measured_a;
    b->scale = fit < b->scale ? fit : b->scale;
  } else if (measured_a < 0.9f * limit_a) {
    b->scale = b->scale * 1.05f > 1 ? 1 : b->scale * 1.05f;
  }
  if (b->scale < 0.05f) b->scale = 0.05f;
  return b->scale;
}
