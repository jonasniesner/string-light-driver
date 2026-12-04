#include "sld/battery.h"

#include <math.h>

float sld_lipo_percent(float v) {
  static const float C[][2] = {{3.30f, 0},  {3.50f, 3},  {3.61f, 5},  {3.69f, 10}, {3.71f, 15}, {3.73f, 20},
                               {3.75f, 25}, {3.77f, 30}, {3.79f, 35}, {3.80f, 40}, {3.82f, 45}, {3.84f, 50},
                               {3.85f, 55}, {3.87f, 60}, {3.91f, 65}, {3.95f, 70}, {3.98f, 75}, {4.02f, 80},
                               {4.08f, 85}, {4.11f, 90}, {4.15f, 95}, {4.20f, 100}};
  const int n = sizeof C / sizeof C[0];
  if (isnan(v)) return NAN;
  if (v <= C[0][0]) return 0;
  if (v >= C[n - 1][0]) return 100;
  for (int i = 1; i < n; i++)
    if (v < C[i][0]) return C[i - 1][1] + (C[i][1] - C[i - 1][1]) * (v - C[i - 1][0]) / (C[i][0] - C[i - 1][0]);
  return 100;
}

void sld_bat_init(sld_bat_t *b) {
  b->low_count = 0;
  b->ship_count = 0;
  b->cutoff = false;
  b->cap = 1;
}

sld_bat_event_t sld_bat_update(sld_bat_t *b, float vbat, bool usb) {
  const bool was_cut = b->cutoff;
  if (usb) {   // on USB the charger feeds the system: no limits
    b->low_count = 0;
    b->ship_count = 0;
    b->cutoff = false;
    b->cap = 1;
    return was_cut ? SLD_BAT_RECOVERED : SLD_BAT_NONE;
  }
  if (isnan(vbat)) return SLD_BAT_NONE;
  b->low_count = vbat < SLD_CUTOFF_V ? b->low_count + 1 : 0;
  b->ship_count = vbat < SLD_SHIP_V ? b->ship_count + 1 : 0;
  if (!b->cutoff && b->low_count >= 2) b->cutoff = true;
  else if (b->cutoff && vbat > SLD_RECOVER_V) b->cutoff = false;
  b->cap = vbat < SLD_LOWBAT_CAP_V ? SLD_LOWBAT_CAP : 1;
  if (b->ship_count >= 2) return SLD_BAT_SHIP;
  if (b->cutoff != was_cut) return b->cutoff ? SLD_BAT_CUTOFF : SLD_BAT_RECOVERED;
  return SLD_BAT_NONE;
}

uint8_t sld_zcl_battery_voltage(float v) {
  if (isnan(v) || v <= 0) return 0;
  const long d = lroundf(v * 10);
  return (uint8_t) (d > 255 ? 255 : d);
}

uint8_t sld_zcl_battery_percent(float pct) {
  if (isnan(pct)) return 0xFF;
  const long h = lroundf(pct * 2);
  return (uint8_t) (h < 0 ? 0 : (h > 200 ? 200 : h));
}

int sld_vbus_limit_ma(float ma) {
  if (isnan(ma) || ma < 300) return 100;
  long v = lroundf(ma / 100) * 100;
  return (int) (v < 500 ? 500 : (v > 1500 ? 1500 : v));
}
