#include "power.h"

#include <math.h>
#include <zephyr/device.h>
#include <zephyr/drivers/sensor.h>
#include <zephyr/drivers/sensor/npm13xx_charger.h>
#include <zephyr/kernel.h>
#include <zephyr/logging/log.h>

#if CONFIG_SLD_FUEL_GAUGE
#include <nrf_fuel_gauge.h>
#endif

#include "app.h"
#include "board.h"
#include "sld/dusk.h"
#include "zigbee.h"

LOG_MODULE_DECLARE(sld, CONFIG_SLD_LOG_LEVEL);

#define CHG_STATUS_COMPLETE BIT(1)
#define CHG_STATUS_TRICKLE  BIT(2)
#define CHG_STATUS_CC       BIT(3)
#define CHG_STATUS_CV       BIT(4)

static const struct device *s_charger = DEVICE_DT_GET_OR_NULL(DT_NODELABEL(pmic_charger));
static power_status_t s_status = {.soc = NAN};
static K_MUTEX_DEFINE(s_lock);
static sld_bat_t s_bat;
static sld_dusk_t s_dusk;
static bool s_gauge_ok;
static atomic_t s_user_off;   // lights turned off by hand: ends dusk mode's night (applied in sense_work)
static int64_t s_gauge_ref;
static void sense_work(struct k_work *w);
static K_WORK_DELAYABLE_DEFINE(s_work, sense_work);

#if CONFIG_SLD_FUEL_GAUGE
static const struct battery_model s_model = {
#include SLD_BATTERY_MODEL_INC
};
#endif

static float sv(const struct sensor_value *v) { return (float) v->val1 + (float) v->val2 / 1000000.0f; }

static int read_pmic(float *v, float *i, float *t, int32_t *chg, bool *vbus) {
  struct sensor_value val;
  if (!s_charger || !device_is_ready(s_charger)) return -ENODEV;
  int ret = sensor_sample_fetch(s_charger);
  if (ret) return ret;
  sensor_channel_get(s_charger, SENSOR_CHAN_GAUGE_VOLTAGE, &val);
  *v = sv(&val);
  sensor_channel_get(s_charger, SENSOR_CHAN_GAUGE_AVG_CURRENT, &val);
  *i = sv(&val);
  sensor_channel_get(s_charger, SENSOR_CHAN_GAUGE_TEMP, &val);
  *t = sv(&val);
  sensor_channel_get(s_charger, SENSOR_CHAN_NPM13XX_CHARGER_STATUS, &val);
  *chg = val.val1;
  ret = sensor_attr_get(s_charger, (enum sensor_channel) SENSOR_CHAN_NPM13XX_CHARGER_VBUS_STATUS,
                        (enum sensor_attribute) SENSOR_ATTR_NPM13XX_CHARGER_VBUS_PRESENT, &val);
  *vbus = ret == 0 && val.val1;
  return 0;
}

#if CONFIG_SLD_FUEL_GAUGE
static void gauge_charge_state(int32_t chg) {
  union nrf_fuel_gauge_ext_state_info_data d;
  if (chg & CHG_STATUS_COMPLETE) d.charge_state = NRF_FUEL_GAUGE_CHARGE_STATE_COMPLETE;
  else if (chg & CHG_STATUS_TRICKLE) d.charge_state = NRF_FUEL_GAUGE_CHARGE_STATE_TRICKLE;
  else if (chg & CHG_STATUS_CC) d.charge_state = NRF_FUEL_GAUGE_CHARGE_STATE_CC_LIMITED;
  else if (chg & CHG_STATUS_CV) d.charge_state = NRF_FUEL_GAUGE_CHARGE_STATE_CV;
  else d.charge_state = NRF_FUEL_GAUGE_CHARGE_STATE_IDLE;
  nrf_fuel_gauge_ext_state_update(NRF_FUEL_GAUGE_EXT_STATE_INFO_CHARGE_STATE_CHANGE, &d);
}

static void gauge_init(void) {
  float v, i, t;
  int32_t chg;
  bool vbus;
  struct sensor_value val;
  if (read_pmic(&v, &i, &t, &chg, &vbus)) return;
  struct nrf_fuel_gauge_init_parameters p = NRF_FUEL_GAUGE_DEFAULT_INIT_PARAMETERS_SECONDARY(v, -i, t, &s_model);
  if (nrf_fuel_gauge_init(&p, NULL)) {
    LOG_ERR("fuel gauge init failed: battery level from the voltage curve");
    return;
  }
  sensor_channel_get(s_charger, SENSOR_CHAN_GAUGE_DESIRED_CHARGING_CURRENT, &val);
  const float ichg = sv(&val);
  nrf_fuel_gauge_ext_state_update(NRF_FUEL_GAUGE_EXT_STATE_INFO_CHARGE_CURRENT_LIMIT,
                                  &(union nrf_fuel_gauge_ext_state_info_data) {.charge_current_limit = ichg});
  nrf_fuel_gauge_ext_state_update(NRF_FUEL_GAUGE_EXT_STATE_INFO_TERM_CURRENT,
                                  &(union nrf_fuel_gauge_ext_state_info_data) {.charge_term_current = ichg / 10});
  gauge_charge_state(chg);
  s_gauge_ref = k_uptime_get();
  s_gauge_ok = true;
}
#endif

static atomic_t s_limit_dirty = ATOMIC_INIT(1);

static void set_vbus_limit(void) {
  // the nPM1300 drops back to the board default each time VBUS comes back: set it on every rising edge
  if (!s_charger || !device_is_ready(s_charger)) return;
  const int ma = sld_vbus_limit_ma((float) g.vbus_limit_ma);
  struct sensor_value v;
  sensor_value_from_milli(&v, ma);
  const int ret = sensor_attr_set(s_charger, SENSOR_CHAN_CURRENT, SENSOR_ATTR_CONFIGURATION, &v);
  LOG_INF("VBUS input limit %d mA (%d)", ma, ret);
}

void power_apply_vbus_limit(void) {
  atomic_set(&s_limit_dirty, 1);
  power_kick();
}

static void status_blink(int n) {
  for (int i = 0; i < n; i++) {
    board_status_led(true);
    k_msleep(80);
    board_status_led(false);
    k_msleep(160);
  }
}

static void sense_work(struct k_work *w) {
  ARG_UNUSED(w);
  power_status_t s = s_status;
  float i = 0, t = NAN;
  int32_t chg = 0;
  const bool was_vbus = s.vbus;
  s.pmic = read_pmic(&s.vbat, &i, &t, &chg, &s.vbus) == 0;
  if (s.pmic) {
    s.temp = t;
    s.charging = (chg & (CHG_STATUS_TRICKLE | CHG_STATUS_CC | CHG_STATUS_CV)) != 0;
    if (s.vbus && (!was_vbus || atomic_clear(&s_limit_dirty))) set_vbus_limit();
#if CONFIG_SLD_FUEL_GAUGE
    static int32_t last_chg = -1;
    if (s_gauge_ok) {
      nrf_fuel_gauge_ext_state_update(s.vbus ? NRF_FUEL_GAUGE_EXT_STATE_INFO_VBUS_CONNECTED
                                             : NRF_FUEL_GAUGE_EXT_STATE_INFO_VBUS_DISCONNECTED, NULL);
      if (chg != last_chg) gauge_charge_state(chg);
      last_chg = chg;
      float soc;
      const float dt = (float) k_uptime_delta(&s_gauge_ref) / 1000.0f;
      if (nrf_fuel_gauge_process(s.vbat, -i, t, dt, &soc, NULL) == 0) s.soc = soc;
    } else {
      s.soc = sld_lipo_percent(s.vbat);
    }
#else
    s.soc = sld_lipo_percent(s.vbat);
#endif
  }
  s.fault = board_fault();
  g.switch_on = board_switch_on();

  // low battery (only on battery: on VBUS the charger feeds the system)
  const sld_bat_event_t ev = sld_bat_update(&s_bat, s.pmic ? s.vbat : NAN, s.vbus);
  g.bat_cap = s_bat.cap;
  g.cutoff = s_bat.cutoff;
  if (ev == SLD_BAT_CUTOFF) {
    LOG_WRN("battery %.2f V: cut-off, lights off", (double) s.vbat);
    app_set_on(-1, false);
    status_blink(3);
  }
  if (!g.switch_on && app_any_on()) app_set_on(-1, false);

  // dusk mode: a USB-C solar panel powering VBUS = daylight
  const sld_dusk_cfg_t cfg = {.confirm_ms = CONFIG_SLD_DUSK_CONFIRM_MIN * 60000u,
                              .on_hours = 0};   // the on time is the Auto-off timer (restarted by the On)
  if (atomic_clear(&s_user_off)) sld_dusk_lights_off(&s_dusk);
  const sld_daylight_t light = !s.pmic ? SLD_LIGHT_UNKNOWN : (s.vbus ? SLD_DAYLIGHT : SLD_DARK);
  switch (sld_dusk_update(&s_dusk, &cfg, g.dusk, light, k_uptime_get())) {
    case SLD_DUSK_TURN_ON:
      LOG_INF("dusk: no USB-C power for %d min, lights on", CONFIG_SLD_DUSK_CONFIRM_MIN);
      app_set_on(-1, true);
      break;
    case SLD_DUSK_TURN_OFF:
      LOG_INF("dawn: USB-C power back, lights off");
      app_set_on(-1, false);
      break;
    default:
      break;
  }

  k_mutex_lock(&s_lock, K_FOREVER);
  s_status = s;
  k_mutex_unlock(&s_lock);
  LOG_INF("bat %.2f V %.0f %% %.1f C, vbus %d chg %d, cap %.2f%s", (double) s.vbat, (double) s.soc,
          (double) s.temp, s.vbus, s.charging, (double) g.bat_cap, g.cutoff ? " CUT-OFF" : "");
  zigbee_report_power(&s);
  light_kick();
  k_work_reschedule(&s_work, K_SECONDS(CONFIG_SLD_SENSE_PERIOD_S));
}

void power_init(void) {
  sld_bat_init(&s_bat);
  sld_dusk_init(&s_dusk);
  g.bat_cap = 1;
  if (!s_charger || !device_is_ready(s_charger)) LOG_ERR("nPM1300 charger not ready");
#if CONFIG_SLD_FUEL_GAUGE
  gauge_init();
#endif
  k_work_reschedule(&s_work, K_SECONDS(2));
}

void power_kick(void) { k_work_reschedule(&s_work, K_MSEC(50)); }   // also debounces edges

void power_get(power_status_t *s) {
  k_mutex_lock(&s_lock, K_FOREVER);
  *s = s_status;
  k_mutex_unlock(&s_lock);
}

void power_lights_off_by_user(void) { atomic_set(&s_user_off, 1); }
