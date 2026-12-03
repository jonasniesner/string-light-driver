#include "sld/autooff.h"

void sld_autooff_restart(sld_autooff_t *t, bool any_on, float hours, int64_t now_ms) {
  t->armed = any_on && hours > 0;
  t->deadline_ms = t->armed ? now_ms + (int64_t) (hours * 3600.0f * 1000.0f + 0.5f) : 0;
}

int64_t sld_autooff_remaining_ms(const sld_autooff_t *t, int64_t now_ms) {
  if (!t->armed) return -1;
  return t->deadline_ms > now_ms ? t->deadline_ms - now_ms : 0;
}

bool sld_autooff_expired(sld_autooff_t *t, int64_t now_ms) {
  if (!t->armed || now_ms < t->deadline_ms) return false;
  t->armed = false;
  return true;
}
