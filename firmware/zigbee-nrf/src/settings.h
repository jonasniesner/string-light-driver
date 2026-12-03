// Persistent light settings (Zephyr settings, subtree "sld"): levels, effects, string types, speed, auto-off,
// wiring, dusk mode. Loaded once at boot into g.
#pragma once
#include <stdint.h>

void sld_settings_load(void);
void sld_settings_save_u32(const char *key, uint32_t v);
void sld_settings_save_float(const char *key, float v);
