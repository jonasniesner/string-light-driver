#include "power.h"

#include <math.h>
#include <zephyr/device.h>
#include <zephyr/drivers/sensor.h>
#include <zephyr/drivers/sensor/npm13xx_charger.h>
#include <zephyr/drivers/mfd/npm13xx.h>
#include <zephyr/kernel.h>
#include <zephyr/logging/log.h>

#if CONFIG_SLD_FUEL_GAUGE
#include <nrf_fuel_gauge.h>
#endif

#include "app.h"
#include "board.h"
#include "sld/dusk.h"
#include "sld/protect.h"
#include "zigbee.h"
#if BOARD_HAS_SUPPLY
#include "supply.h"
#endif


LOG_MODULE_DECLARE(sld, CONFIG_SLD_LOG_LEVEL);

#define CHG_STATUS_COMPLETE BIT(1)
#define CHG_STATUS_TRICKLE  BIT(2)
#define CHG_STATUS_CC       BIT(3)
#define CHG_STATUS_CV       BIT(4)

static const struct device *s_charger = DEVICE_DT_GET_OR_NULL(DT_NODELABEL(pmic_charger));
static const struct device *s_pmic = DEVICE_DT_GET_OR_NULL(DT_NODELABEL(pmic));
static sld_fault_t s_fault;
static K_MUTEX_DEFINE(s_fault_lock);
static bool s_charge_ok = true;
static power_status_t s_status = {.soc = NAN};
static K_MUTEX_DEFINE(s_lock);
static sld_bat_t s_bat;
static sld_dusk_t s_dusk;
static bool s_gauge_ok;
static atomic_t s_user_off;   // lights turned off by hand: ends dusk mode's night (applied in sense_work)
static int64_t s_gauge_ref;
static atomic_t s_fault_latch;   // a fault recorded by power_fault_event (hardware-fresh: the supply), for the report
#if BOARD_HAS_SUPPLY
static const struct device *s_temp = DEVICE_DT_GET_OR_NULL(DT_NODELABEL(temp));   // nRF54 TEMP
#endif
static void sense_work(struct k_work *w);
static K_WORK_DELAYABLE_DEFINE(s_work, sense_work);

#if CONFIG_SLD_FUEL_GAUGE
static const struct battery_model s_model = {
#include SLD_BATTERY_MODEL_INC
};
#endif

static float sv(const struct sensor_value *v) { return (float) v->val1 + (float) v->val2 / 1000000.0f; }

static int read_pmic(float *v, float *i, float *t, int32_t *chg, bool *vbus, float *die) {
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
  *die = sensor_channel_get(s_charger, SENSOR_CHAN_DIE_TEMP, &val) == 0 ? sv(&val) : NAN;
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
  float v, i, t, die;
  int32_t chg;
  bool vbus;
  struct sensor_value val;
  if (read_pmic(&v, &i, &t, &chg, &vbus, &die)) return;
#if BOARD_HAS_SUPPLY
  if (!isnan(die)) t = die;   // the module's NTC input is a fixed 10 k (always 25 C)
#endif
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
  float i = 0, t = NAN, die = NAN;
  int32_t chg = 0;
  const bool was_vbus = s.vbus;
  s.pmic = read_pmic(&s.vbat, &i, &t, &chg, &s.vbus, &die) == 0;
  g.vbus = s.vbus;
#if BOARD_HAS_SUPPLY
  // no cell NTC on this board: the nPM1300 die and the nRF54 stand in for the cell temperature (firmware rules)
  float soc_temp = NAN;
  if (s_temp && device_is_ready(s_temp) && sensor_sample_fetch(s_temp) == 0) {
    struct sensor_value tv;
    if (sensor_channel_get(s_temp, SENSOR_CHAN_DIE_TEMP, &tv) == 0) soc_temp = sv(&tv);
  }
  if (s.pmic) t = !isnan(soc_temp) ? soc_temp : die;   // for the fuel gauge (the nPM1300 warms itself charging)
#endif
  // the strings draw from the cell through the boost, past the nPM1300's current sense: measured when the board has a
  // boost-input current sense, else estimated from the output duties
  const float duty[2] = {g.duty[0], g.duty[1]};
  s.string_a = sld_string_current_a(light_string_avg_a(), duty, BOARD_OUTPUTS, CONFIG_SLD_STRING_FULL_MA);
  if (s.pmic) {
    g.vbat = s.vbat;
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
      // nrf_fuel_gauge wants discharge positive (the sensor API reports it negative)
      const float ibat = sld_gauge_battery_a(-i, s.string_a);
      if (nrf_fuel_gauge_process(s.vbat, ibat, t, dt, &soc, NULL) == 0) s.soc = soc;
    } else {
      s.soc = sld_lipo_percent(s.vbat);
    }
#else
    s.soc = sld_lipo_percent(s.vbat);
#endif
  }
  // DRV8833 nFAULT (over-current, over-temperature, under-voltage): lights off, retry with back-off (light thread).
  // hardware-fresh: the supply records its own trips (nFAULT included) with power_fault_event.
  const bool fault = board_fault() || atomic_clear(&s_fault_latch);
  if (!BOARD_HAS_SUPPLY && fault && !s.fault) {
    k_mutex_lock(&s_fault_lock, K_FOREVER);
    sld_fault_event(&s_fault, k_uptime_get());
    LOG_WRN("DRV8833 fault #%u: outputs off for %u ms", s_fault.count, sld_fault_hold_ms(&s_fault, k_uptime_get()));
    k_mutex_unlock(&s_fault_lock);
  }
  s.fault = fault;
  g.switch_on = board_switch_on();

  // light voltage (DIP switch): read at boot and on every change (the sense line interrupts)
  const sld_rail_t rail = board_rail();
  if (rail != g.rail) {
    g.rail = rail;
    LOG_INF("light voltage %.2f V%s", (double) sld_rail_volts(rail),
            BOARD_HAS_STRING_TYPES && sld_type_match(g.cells, rail) ? ": does not match the string type" : "");
    zigbee_report_rail();
  }

  // carrier NTC: no charging below 0 C or above 45 C (read while USB is present, hardware/SPEC.md section 9)
  s.temp_ntc = NAN;
  if (BOARD_HAS_NTC && s.pmic && s.vbus) {
    s.temp_ntc = sld_ntc_celsius(board_ntc_ratio());
    const bool ok = sld_charge_temp_ok(s_charge_ok, s.temp_ntc);
    if (ok != s_charge_ok || !was_vbus) {
      struct sensor_value v = {.val1 = ok ? 1 : 0};
      sensor_attr_set(s_charger, SENSOR_CHAN_GAUGE_DESIRED_CHARGING_CURRENT, SENSOR_ATTR_CONFIGURATION, &v);
      if (ok != s_charge_ok) LOG_WRN("cell %.1f C: charging %s", (double) s.temp_ntc, ok ? "on" : "OFF");
      s_charge_ok = ok;
    }
  }
#if BOARD_HAS_SUPPLY
  // charging only between ~5 and 45 C: cold on the colder of the two dies, hot on the nRF54 (the nPM1300 heats up
  // while it charges; its own die limit stays on). Unknown = no charging.
  if (s.pmic && s.vbus) {
    const float cold = fminf(isnan(die) ? INFINITY : die, isnan(soc_temp) ? INFINITY : soc_temp);
    const float hot = !isnan(soc_temp) ? soc_temp : die;
    const bool ok = sld_charge_temp_ok_range(s_charge_ok, isinf(cold) ? NAN : cold, CONFIG_SLD_CHARGE_MIN_C,
                                             CONFIG_SLD_CHARGE_MAX_C) &&
                    sld_charge_temp_ok_range(s_charge_ok, hot, CONFIG_SLD_CHARGE_MIN_C, CONFIG_SLD_CHARGE_MAX_C);
    s.temp_ntc = hot;
    if (ok != s_charge_ok || !was_vbus) {
      struct sensor_value v = {.val1 = ok ? 1 : 0};
      sensor_attr_set(s_charger, SENSOR_CHAN_GAUGE_DESIRED_CHARGING_CURRENT, SENSOR_ATTR_CONFIGURATION, &v);
      if (ok != s_charge_ok) LOG_WRN("board %.1f / %.1f C: charging %s", (double) cold, (double) hot, ok ? "on" : "OFF");
      s_charge_ok = ok;
    }
  }
#endif
  s.charge_ok = s_charge_ok;

  // low battery (only on battery: on VBUS the charger feeds the system)
  const sld_bat_event_t ev = sld_bat_update(&s_bat, s.pmic ? s.vbat : NAN, s.vbus);
  g.bat_cap = s_bat.cap;
  g.cutoff = s_bat.cutoff;
  if (ev == SLD_BAT_SHIP) {
    LOG_WRN("battery %.2f V: ship mode", (double) s.vbat);
    power_ship_mode();
  }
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
  if (BOARD_HAS_SUPPLY) zigbee_report_rail();   // VM and the supply fault flag
  light_kick();
  k_work_reschedule(&s_work, K_SECONDS(CONFIG_SLD_SENSE_PERIOD_S));
}

#if BOARD_HAS_SUPPLY
// ---- SW2 on SHPHLD (nPM1300 interrupt on P1.25): short press = lights on / off, hold 3 s = ship mode --------------
#define SW2_IGNORE_MS 2000   // the press that woke the board from ship mode may still be held at boot
static int64_t s_sw2_down = -1;
static void sw2_ship_work(struct k_work *w) {
  ARG_UNUSED(w);
  if (s_sw2_down < 0) return;
  LOG_WRN("SW2 held 3 s: ship mode");
  s_sw2_down = -1;
  power_ship_mode();
}
static K_WORK_DELAYABLE_DEFINE(s_sw2_ship, sw2_ship_work);
static void sw2_toggle_work(struct k_work *w) {
  ARG_UNUSED(w);
  app_set_on(-1, !app_any_on());
}
static K_WORK_DEFINE(s_sw2_toggle, sw2_toggle_work);
static struct gpio_callback s_pmic_cb;
static void pmic_event(const struct device *dev, struct gpio_callback *cb, uint32_t events) {
  const int64_t now = k_uptime_get();
  // USB in / out at once (the light supply hands a high-power run over to 3V3_OUT when USB comes back), not after
  // the next 30 s sense period
  if (events & BIT(NPM13XX_EVENT_VBUS_DETECTED)) g.vbus = true;
  if (events & BIT(NPM13XX_EVENT_VBUS_REMOVED)) g.vbus = false;
  if (events & (BIT(NPM13XX_EVENT_VBUS_DETECTED) | BIT(NPM13XX_EVENT_VBUS_REMOVED))) power_kick();
  if (events & BIT(NPM13XX_EVENT_SHIPHOLD_PRESS)) {
    if (now < SW2_IGNORE_MS) return;
    s_sw2_down = now;
    k_work_reschedule(&s_sw2_ship, K_SECONDS(3));
  }
  if (events & BIT(NPM13XX_EVENT_SHIPHOLD_RELEASE)) {
    k_work_cancel_delayable(&s_sw2_ship);
    if (s_sw2_down >= 0 && now - s_sw2_down < 1500) k_work_submit(&s_sw2_toggle);
    s_sw2_down = -1;
  }
}
#endif

void power_fault_event(const char *why) {
  k_mutex_lock(&s_fault_lock, K_FOREVER);
  sld_fault_event(&s_fault, k_uptime_get());
  LOG_WRN("fault #%u (%s): outputs off for %u ms", s_fault.count, why, sld_fault_hold_ms(&s_fault, k_uptime_get()));
  k_mutex_unlock(&s_fault_lock);
  atomic_set(&s_fault_latch, 1);
  power_kick();
}

void power_init(void) {
  sld_bat_init(&s_bat);
  sld_fault_init(&s_fault);
  sld_dusk_init(&s_dusk);
  g.bat_cap = 1;
  if (!s_charger || !device_is_ready(s_charger)) LOG_ERR("nPM1300 charger not ready");
#if CONFIG_SLD_FUEL_GAUGE
  gauge_init();
#endif
#if BOARD_HAS_SUPPLY
  if (s_pmic && device_is_ready(s_pmic)) {
    gpio_init_callback(&s_pmic_cb, pmic_event,
                       BIT(NPM13XX_EVENT_SHIPHOLD_PRESS) | BIT(NPM13XX_EVENT_SHIPHOLD_RELEASE) |
                           BIT(NPM13XX_EVENT_VBUS_DETECTED) | BIT(NPM13XX_EVENT_VBUS_REMOVED));
    if (mfd_npm13xx_add_callback(s_pmic, &s_pmic_cb)) LOG_ERR("nPM1300 events (SW2, VBUS) not available");
  }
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

uint32_t power_fault_hold_ms(void) {
  k_mutex_lock(&s_fault_lock, K_FOREVER);
  const uint32_t ms = sld_fault_hold_ms(&s_fault, k_uptime_get());
  k_mutex_unlock(&s_fault_lock);
  return ms;
}

#define NPM13XX_SHIP_BASE 0x0BU
#define NPM13XX_SHIP_TASK_ENTER 0x02U   // TASKENTERSHIPMODE

void power_ship_mode(void) {
  app_set_on(-1, false);
  k_msleep(CONFIG_SLD_ONOFF_FADE_MS + 100);   // let the fade finish and the bridge sleep
  status_blink(2);
  if (!s_pmic || !device_is_ready(s_pmic)) return;
  // nPM1300 ship mode: everything off, ~0.3 uA; the POWER button (SHPHLD) or USB power wakes it (a cold boot)
  const int ret = mfd_npm13xx_reg_write(s_pmic, NPM13XX_SHIP_BASE, NPM13XX_SHIP_TASK_ENTER, 1U);
  LOG_ERR("ship mode request returned %d (still running: USB present?)", ret);
}
