#include "sld/route.h"

static inline float c01(float v) { return v < 0 ? 0 : (v > 1 ? 1 : v); }

void sld_route(const float duty[2], sld_wiring_t wiring, sld_pwm_ch_t out[SLD_CH_COUNT]) {
  const float a = c01(duty[0]), b = c01(duty[1]);
  const bool any = a > 0 || b > 0;
  for (int i = 0; i < SLD_CH_COUNT; i++) out[i] = (sld_pwm_ch_t) {0, false};
  switch (wiring) {
    default:
    case SLD_WIRING_TWO_2WIRE:   // forward = IN1 PWM, IN2 low (coast between pulses)
      out[SLD_CH_AIN1].duty = a;
      out[SLD_CH_BIN1].duty = b;
      break;
    case SLD_WIRING_3WIRE_CA:
      // COM (A1) held high: AIN 1/0. Set 1 (B1) conducts while BIN2 is high, set 2 (B2) while BIN1 is high.
      out[SLD_CH_AIN1].duty = any ? 1 : 0;
      out[SLD_CH_BIN1].duty = b;
      out[SLD_CH_BIN2].duty = a;
      break;
    case SLD_WIRING_3WIRE_CC:
      // COM (A1) held low: AIN 0/1. Set 1 lights in BIN 1/0, set 2 in 0/1: BIN1 pulses in the first half of each
      // period, BIN2 in the second half, so each set gets at most 50 %.
      out[SLD_CH_AIN2].duty = any ? 1 : 0;
      out[SLD_CH_BIN1].duty = a * 0.5f;
      out[SLD_CH_BIN2] = (sld_pwm_ch_t) {b * 0.5f, true};
      break;
  }
}
