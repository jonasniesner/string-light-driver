// Auto-off timer logic (no Zephyr): the "Auto-off hours" setting (0..24 h, 0.5 h steps, 0 = never) arms a deadline
// that restarts on every On and on every change of the setting; it is cleared when every output is off.
#pragma once
#include <stdbool.h>
#include <stdint.h>

typedef struct {
  bool armed;
  int64_t deadline_ms;   // uptime (ms) at which the lights turn off
} sld_autooff_t;

// Restart from now: armed while any output is on and hours > 0, otherwise disarmed.
void sld_autooff_restart(sld_autooff_t *t, bool any_on, float hours, int64_t now_ms);
// Time left (ms, >= 0), or -1 when not armed.
int64_t sld_autooff_remaining_ms(const sld_autooff_t *t, int64_t now_ms);
// True once (disarms) when the deadline has passed.
bool sld_autooff_expired(sld_autooff_t *t, int64_t now_ms);
