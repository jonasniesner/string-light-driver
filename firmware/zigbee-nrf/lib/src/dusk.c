#include "sld/dusk.h"

void sld_dusk_init(sld_dusk_t *d) {
  d->state = SLD_DUSK_WAIT_DAY;
  d->run_start_ms = -1;
  d->on_at_ms = 0;
}

// True once cond has held for confirm_ms (the run restarts whenever cond is false)
static bool held(sld_dusk_t *d, bool cond, uint32_t confirm_ms, int64_t now) {
  if (!cond) {
    d->run_start_ms = -1;
    return false;
  }
  if (d->run_start_ms < 0) d->run_start_ms = now;
  if (now - d->run_start_ms < (int64_t) confirm_ms) return false;
  d->run_start_ms = -1;
  return true;
}

sld_dusk_action_t sld_dusk_update(sld_dusk_t *d, const sld_dusk_cfg_t *c, bool enabled, sld_daylight_t light,
                                  int64_t now) {
  if (!enabled) {
    sld_dusk_init(d);   // the lights stay as they are; the next run starts with daylight again
    return SLD_DUSK_NONE;
  }
  if (light == SLD_LIGHT_UNKNOWN) return SLD_DUSK_NONE;
  const bool day = light == SLD_DAYLIGHT;
  switch (d->state) {
    default:
    case SLD_DUSK_WAIT_DAY:
      if (held(d, day, c->confirm_ms, now)) d->state = SLD_DUSK_DAY;
      return SLD_DUSK_NONE;
    case SLD_DUSK_DAY:
      if (held(d, !day, c->confirm_ms, now)) {
        d->state = SLD_DUSK_ON;
        d->on_at_ms = now;
        return SLD_DUSK_TURN_ON;
      }
      return SLD_DUSK_NONE;
    case SLD_DUSK_ON:
      if (c->on_hours > 0 && now - d->on_at_ms >= (int64_t) (c->on_hours * 3600000.0f + 0.5f)) {
        d->state = SLD_DUSK_WAIT_DAY;
        d->run_start_ms = -1;
        return SLD_DUSK_TURN_OFF;
      }
      if (held(d, day, c->confirm_ms, now)) {   // dawn: daylight already confirmed
        d->state = SLD_DUSK_DAY;
        return SLD_DUSK_TURN_OFF;
      }
      return SLD_DUSK_NONE;
  }
}

void sld_dusk_lights_off(sld_dusk_t *d) {
  if (d->state != SLD_DUSK_ON) return;
  d->state = SLD_DUSK_WAIT_DAY;
  d->run_start_ms = -1;
}
