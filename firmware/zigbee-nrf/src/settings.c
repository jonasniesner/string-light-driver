#include "settings.h"

#include <math.h>
#include <string.h>
#include <zephyr/logging/log.h>
#include <zephyr/settings/settings.h>

#include "app.h"
#include "sld/battery.h"
#include "sld/zattr.h"

LOG_MODULE_DECLARE(sld, CONFIG_SLD_LOG_LEVEL);

static int set(const char *name, size_t len, settings_read_cb read_cb, void *cb_arg) {
  uint32_t u;
  if (len != sizeof u || read_cb(cb_arg, &u, sizeof u) != sizeof u) return -EINVAL;
  float f;
  memcpy(&f, &u, sizeof f);
  for (int o = 0; o < BOARD_MAX_OUTPUTS; o++) {
    char k[16];
    snprintk(k, sizeof k, "level%d", o);
    if (!strcmp(name, k) && u >= 1 && u <= 254) g.out[o].level = u;
    snprintk(k, sizeof k, "effect%d", o);
    if (!strcmp(name, k) && u <= FX_COUNT) g.out[o].effect = u;
  }
  if (!strcmp(name, "speed") && isfinite(f)) g.speed = sld_ao_apply(SLD_EP_SPEED, BOARD_OUTPUTS, f);
  if (!strcmp(name, "autooff") && isfinite(f)) g.autooff_h = sld_ao_apply(SLD_EP_AUTOOFF, BOARD_OUTPUTS, f);
  if (!strcmp(name, "vbuslim")) g.vbus_limit_ma = sld_vbus_limit_ma((float) u);
  if (!strcmp(name, "wiring") && u < SLD_WIRING_COUNT) g.wiring = u;
  if (!strcmp(name, "cells") && u >= 1 && u <= SLD_CELLS_MAX) g.cells = u;
  if (!strcmp(name, "dusk")) g.dusk = u != 0;
  if (!strcmp(name, "lit")) g.lit_flag = u != 0;
  if (!strcmp(name, "backoff") && u <= 255) g.backoff = (uint8_t) u;
  if (!strcmp(name, "ldo1") && u <= 2) g.ldo1_off = (uint8_t) u;
  return 0;
}

SETTINGS_STATIC_HANDLER_DEFINE(sld, "sld", NULL, set, NULL, NULL);

void sld_settings_load(void) {
  int err = settings_subsys_init();
  if (err) LOG_ERR("settings init: %d", err);
  // the whole tree: ours, the fuel gauge state and the FOTA resume state
  err = settings_load();
  if (err) LOG_ERR("settings load: %d", err);
}

void sld_settings_save_u32(const char *key, uint32_t v) {
  char k[24];
  snprintk(k, sizeof k, "sld/%s", key);
  settings_save_one(k, &v, sizeof v);
}

void sld_settings_save_float(const char *key, float f) {
  uint32_t u;
  memcpy(&u, &f, sizeof u);
  sld_settings_save_u32(key, u);
}
