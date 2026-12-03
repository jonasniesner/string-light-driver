#include "sld/light.h"

#include <math.h>

static inline float clamp01(float v) { return v < 0 ? 0 : (v > 1 ? 1 : v); }

float sld_out_cap(uint8_t cells, bool has_string_types, int max_pct) {
  if (max_pct < 10) max_pct = 10;
  if (max_pct > 100) max_pct = 100;
  const float board = max_pct / 100.0f;
  float type = 1.0f;
  if (has_string_types) type = cells == SLD_CELLS_COIN ? SLD_CAP_COIN : (cells == 2 ? SLD_CAP_2XAA : 1.0f);
  return type * board;
}

uint8_t sld_cells_from_ao(float in) { return in < 1.5f ? SLD_CELLS_COIN : (in < 2.5f ? 2 : 3); }

float sld_fade_step(float gain, bool on, uint32_t dt_ms, int32_t fade_ms) {
  if (fade_ms <= 0) return on ? 1.0f : 0.0f;
  const float step = (float) dt_ms / (float) fade_ms;
  return on ? fminf(1, gain + step) : fmaxf(0, gain - step);
}

float sld_level01(uint8_t zcl_level) {
  if (zcl_level == 0) zcl_level = 1;
  if (zcl_level > 254) zcl_level = 254;
  return zcl_level / 254.0f;
}

float sld_duty(float gain, float level01, float fx, float cap, float bat_cap, bool switch_on) {
  if (!switch_on) return 0;
  const float b = clamp01(gain) * clamp01(level01) * clamp01(fx);
  return clamp01(powf(b, SLD_GAMMA) * cap * bat_cap);
}

bool sld_flash_lit(uint32_t elapsed_ms) {
  return !sld_flash_done(elapsed_ms) && (elapsed_ms / SLD_FLASH_HALF_MS) % 2 == 0;
}

bool sld_flash_done(uint32_t elapsed_ms) { return elapsed_ms >= 2u * SLD_FLASH_COUNT * SLD_FLASH_HALF_MS; }
