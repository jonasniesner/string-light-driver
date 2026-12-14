#include "sld/protect.h"

#include <math.h>

void sld_fault_init(sld_fault_t *f) {
  f->backoff_ms = SLD_FAULT_FIRST_MS;
  f->hold_until = 0;
  f->last_fault = -1;
  f->count = 0;
}

void sld_fault_event(sld_fault_t *f, int64_t now) {
  if (f->last_fault >= 0 && now - f->last_fault >= SLD_FAULT_CLEAR_MS) f->backoff_ms = SLD_FAULT_FIRST_MS;
  f->last_fault = now;
  f->count++;
  f->hold_until = now + f->backoff_ms;
  f->backoff_ms = f->backoff_ms * 2 > SLD_FAULT_MAX_MS ? SLD_FAULT_MAX_MS : f->backoff_ms * 2;
}

uint32_t sld_fault_hold_ms(sld_fault_t *f, int64_t now) {
  if (f->last_fault >= 0 && now - f->last_fault >= SLD_FAULT_CLEAR_MS) f->backoff_ms = SLD_FAULT_FIRST_MS;
  return now < f->hold_until ? (uint32_t) (f->hold_until - now) : 0;
}

float sld_ntc_celsius(float ratio) {
  if (!(ratio > 0.01f && ratio < 0.99f)) return NAN;   // open (ratio ~1) or shorted (~0)
  const float r = SLD_NTC_R_SERIES * ratio / (1 - ratio);
  return 1.0f / (1.0f / 298.15f + logf(r / SLD_NTC_R25) / SLD_NTC_BETA) - 273.15f;
}

bool sld_charge_temp_ok_range(bool was_ok, float t, float min_c, float max_c) {
  if (isnan(t)) return false;
  if (was_ok) return t >= min_c && t <= max_c;
  return t >= min_c + SLD_CHARGE_HYST_C && t <= max_c - SLD_CHARGE_HYST_C;
}

bool sld_charge_temp_ok(bool was_ok, float t) {
  return sld_charge_temp_ok_range(was_ok, t, SLD_CHARGE_MIN_C, SLD_CHARGE_MAX_C);
}

float sld_string_battery_a(const float *duty, int n, float full_ma) {
  float a = 0;
  for (int i = 0; i < n; i++) a += (duty[i] < 0 ? 0 : (duty[i] > 1 ? 1 : duty[i])) * full_ma / 1000.0f;
  return a;
}

float sld_isense_amps(float mv, float mv_per_a) {
  if (isnan(mv) || !(mv_per_a > 0)) return NAN;
  return mv <= 0 ? 0 : mv / mv_per_a;
}

float sld_string_current_a(float measured_a, const float *duty, int n, float full_ma) {
  return isnan(measured_a) ? sld_string_battery_a(duty, n, full_ma) : measured_a;
}

float sld_gauge_battery_a(float pmic_discharge_a, float string_a) {
  return (isnan(pmic_discharge_a) ? 0 : pmic_discharge_a) + (isnan(string_a) ? 0 : string_a);
}
