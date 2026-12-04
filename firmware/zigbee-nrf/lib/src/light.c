#include "sld/light.h"

#include <math.h>

static inline float clamp01(float v) { return v < 0 ? 0 : (v > 1 ? 1 : v); }

float sld_rail_volts(sld_rail_t rail) { return rail == SLD_RAIL_6V3 ? SLD_RAIL_6V3_V : SLD_RAIL_4V7_V; }

sld_rail_t sld_type_rail(uint8_t cells) { return cells >= 4 ? SLD_RAIL_6V3 : SLD_RAIL_4V7; }

sld_match_t sld_type_match(uint8_t cells, sld_rail_t rail) {
  const sld_rail_t design = sld_type_rail(cells);
  if (rail == design) return SLD_MATCH_OK;
  return rail == SLD_RAIL_6V3 ? SLD_MATCH_OVER : SLD_MATCH_UNDER;
}

float sld_type_cap(uint8_t cells, sld_rail_t rail) {
  const float base = cells == SLD_CELLS_COIN ? SLD_CAP_COIN : (cells == 2 ? SLD_CAP_2XAA : 1.0f);
  if (sld_type_match(cells, rail) != SLD_MATCH_OVER) return base;
  const float design = sld_rail_volts(sld_type_rail(cells)), vm = sld_rail_volts(rail);
  return base * (design - SLD_LED_VF) / (vm - SLD_LED_VF);
}

float sld_out_cap_rail(uint8_t cells, sld_rail_t rail, bool has_string_types, int max_pct) {
  if (max_pct < 10) max_pct = 10;
  if (max_pct > 100) max_pct = 100;
  const float board = max_pct / 100.0f;
  return (has_string_types ? sld_type_cap(cells, rail) : 1.0f) * board;
}

uint8_t sld_cells_from_ao(float in) {
  if (in < 1.5f) return SLD_CELLS_COIN;
  if (in < 2.5f) return 2;
  return in < 3.5f ? 3 : 4;
}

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
