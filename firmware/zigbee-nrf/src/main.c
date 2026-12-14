// String Light Driver, Zigbee build for the Seeed XIAO nRF54LM20A (README.md). Same behaviour as the ESP32-C6 build
// (firmware/zigbee): dimmable light with 2 s fades, 24 effects, effect speed, auto-off, identify / join = 3 flashes,
// Sleepy End Device, Zigbee OTA. Plus the nPM1300 (battery %, charging) and, on solar boards, dusk mode.
//
// Threads: the ZBOSS thread (zigbee.c callbacks -> app_*), the light thread below (fades, effects, PWM; sleeps
// between effect frames and indefinitely at a static brightness, so the CPU idles while the PWM keeps running), the
// system workqueue (power.c readings, auto-off, button).
#include <math.h>
#include <zephyr/kernel.h>
#include <zephyr/logging/log.h>
#include <zephyr/random/random.h>
#include <app_version.h>

#include <ram_pwrdn.h>

#include "app.h"
#include "board.h"
#include "power.h"
#include "settings.h"
#include "sld/autooff.h"
#include "sld/drive.h"
#include "sld/fx.h"
#include "sld/light.h"
#include "sld/zattr.h"
#include "zigbee.h"
#if BOARD_HAS_SUPPLY
#include "sld/supply.h"
#include "supply.h"
#endif

LOG_MODULE_REGISTER(sld, CONFIG_SLD_LOG_LEVEL);

#define NOUT BOARD_OUTPUTS
#define TICK_MS 10

sld_state_t g = {
    .out = {{.level = 254}, {.level = 254}},
    .cells = 3,
    .speed = 1,
    .autooff_h = 6,
    .bat_cap = 1,
    .switch_on = true,
    .vbus_limit_ma = CONFIG_SLD_VBUS_LIMIT_MA,
};

static K_SEM_DEFINE(s_kick, 0, 1);
void light_kick(void) { k_sem_give(&s_kick); }

bool app_any_on(void) {
  for (int o = 0; o < NOUT; o++)
    if (g.out[o].on) return true;
  return false;
}

// ---- auto-off ---------------------------------------------------------------------------------------------------------
static sld_autooff_t s_autooff;
static void autooff_work(struct k_work *w) {
  ARG_UNUSED(w);
  if (sld_autooff_expired(&s_autooff, k_uptime_get())) {
    LOG_INF("auto-off: time is up");
    app_set_on(-1, false);
  }
}
static K_WORK_DELAYABLE_DEFINE(s_autooff_work, autooff_work);
static void autooff_restart(void) {
  sld_autooff_restart(&s_autooff, app_any_on(), g.autooff_h, k_uptime_get());
  const int64_t left = sld_autooff_remaining_ms(&s_autooff, k_uptime_get());
  if (left < 0) k_work_cancel_delayable(&s_autooff_work);
  else k_work_reschedule(&s_autooff_work, K_MSEC(left));
}

// ---- light state (ZBOSS thread) ---------------------------------------------------------------------------------------
void app_on_changed(int o, bool on) {
  sld_out_t *s = &g.out[o];
#if BOARD_HAS_SUPPLY
  const bool held = supply_hold_ms() > 0;   // brown-out back-off: repeated resets with the lights on
#else
  const bool held = false;
#endif
  if (on && (g.cutoff || !g.switch_on || held)) {   // refused: battery cut-off, the power switch is OFF, back-off
    LOG_WRN("light %c: On refused (%s)", 'A' + o,
            g.cutoff ? "battery low" : (held ? "resets with the lights on: back-off" : "switch off"));
    zigbee_set_onoff(o, false);
    on = false;
  }
  if (on == s->on) return;
  const bool was_any = app_any_on();
  s->on = on;
  if (on) s->fx_restart = true;
  else sld_settings_save_u32(o ? "level1" : "level0", s->level);   // remembered for the next boot
  if (!on) power_lights_off_by_user();
  if (was_any != app_any_on()) zigbee_set_poll(app_any_on());
  autooff_restart();
  LOG_INF("light %c %s (level %u, effect %d %s)", 'A' + o, on ? "ON" : "OFF", s->level, s->effect,
          fx_name(s->effect));
  light_kick();
}

void app_level_changed(int o, uint8_t level) {
  g.out[o].level = level ? level : 1;
  light_kick();
}

void app_set_on(int o, bool on) {
  for (int i = 0; i < NOUT; i++) {
    if (o >= 0 && i != o) continue;
    zigbee_set_onoff(i, on);
    app_on_changed(i, on);
  }
}

float app_ao_written(uint8_t ep, float in) {
  const float v = sld_ao_apply(ep, NOUT, in);
  char key[12];
  switch (ep) {
    case SLD_EP_EFFECT:
#if BOARD_OUTPUTS > 1
    case SLD_EP_EFFECT_B:
#endif
    {
      const int e = (int) v;
      const int oo = ep == SLD_EP_EFFECT ? 0 : 1;
      if (e != g.out[oo].effect) {
        g.out[oo].effect = e;
        g.out[oo].fx_restart = true;
        snprintk(key, sizeof key, "effect%d", oo);
        sld_settings_save_u32(key, e);
      }
      LOG_INF("effect %c %d: %s", 'A' + oo, e, fx_name(e));
    } break;
    case SLD_EP_SPEED:
      g.speed = v;
      sld_settings_save_float("speed", v);
      break;
    case SLD_EP_AUTOOFF:
      g.autooff_h = v;
      sld_settings_save_float("autooff", v);
      autooff_restart();
      break;
#if BOARD_OUTPUTS > 1
    case SLD_EP_CELLS:   // one string type for both outputs (strings are never mixed)
      g.cells = (uint8_t) v;
      sld_settings_save_u32("cells", (uint32_t) v);
#if BOARD_HAS_SUPPLY
      // the string type sets VM (lib/src/supply.c); a running supply restarts with it (light thread)
      LOG_INF("string type %d: %s %.2f V", (int) v, sld_type_supply(g.cells).cc ? "constant current, VM up to" : "VM",
              (double) sld_type_supply(g.cells).vm);
#else
      LOG_INF("string type %d on %.2f V: cap %.2f%s", (int) v, (double) sld_rail_volts(g.rail),
              (double) sld_out_cap_rail(g.cells, g.rail, true, CONFIG_SLD_MAX_POWER_PCT),
              sld_type_match(g.cells, g.rail) ? " (light voltage mismatch)" : "");
#endif
      zigbee_report_rail();
      break;
    case SLD_EP_WIRING:
      g.wiring = (sld_wiring_t) v;
      sld_settings_save_u32("wiring", (uint32_t) v);
      break;
#endif
    case SLD_EP_DUSK:
      g.dusk = v > 0;
      sld_settings_save_u32("dusk", g.dusk);
      LOG_INF("dusk mode %s", g.dusk ? "on" : "off");
      break;
    case (BOARD_OUTPUTS > 1 ? SLD_EP_USB_LIMIT_PCB : SLD_EP_USB_LIMIT):
      g.vbus_limit_ma = (int) v;
      sld_settings_save_u32("vbuslim", (uint32_t) v);
      power_apply_vbus_limit();
      break;
    default:
      break;
  }
  light_kick();
  return v;
}

// ---- identify / join flash ----------------------------------------------------------------------------------------------
static atomic_t s_flash_start_ms = ATOMIC_INIT(-1);
static int32_t flash_elapsed(void) {
  const atomic_val_t t0 = atomic_get(&s_flash_start_ms);
  if (t0 < 0) return -1;
  const int64_t e = k_uptime_get() - t0;
  return sld_flash_done((uint32_t) e) ? -1 : (int32_t) e;
}
void app_flash(const char *why) {
  if (flash_elapsed() >= 0) return;   // one run at a time: the several ways an Identify arrives never double it
  atomic_set(&s_flash_start_ms, (atomic_val_t) k_uptime_get());
  LOG_INF("flash x%d (%s)", SLD_FLASH_COUNT, why);
  light_kick();
}
void app_identify_stop(void) { atomic_set(&s_flash_start_ms, -1); light_kick(); }

// ---- pairing LED ------------------------------------------------------------------------------------------------------
static void pairing_blink(struct k_timer *t) {
  static bool lit;
  lit = !lit;
  board_led_pairing(lit);
}
static K_TIMER_DEFINE(s_pairing_timer, pairing_blink, NULL);
void app_pairing_led(bool pairing) {
  if (pairing) {
    if (k_timer_remaining_get(&s_pairing_timer) == 0) k_timer_start(&s_pairing_timer, K_MSEC(250), K_MSEC(250));
  } else {
    k_timer_stop(&s_pairing_timer);
    board_led_pairing(false);
  }
}

// ---- button: short press = toggle, hold 5 s = factory reset ---------------------------------------------------------------
static int64_t s_press_ms = -1;
static void button_work(struct k_work *w);
static K_WORK_DELAYABLE_DEFINE(s_button_work, button_work);
static void button_work(struct k_work *w) {
  ARG_UNUSED(w);
  const int64_t now = k_uptime_get();
  if (board_button_pressed()) {
    if (s_press_ms < 0) s_press_ms = now;
    if (now - s_press_ms >= 5000) {
      LOG_WRN("button held 5 s: factory reset");
      for (int i = 0; i < 10; i++) { board_led_pairing(i & 1); k_msleep(60); }
      zigbee_factory_reset();
      s_press_ms = INT64_MAX / 2;   // ignore the rest of this press
      return;
    }
    k_work_reschedule(&s_button_work, K_MSEC(50));
    return;
  }
  if (s_press_ms >= 0) {
    const int64_t held = now - s_press_ms;
    if (held > 30 && held < 1500) app_set_on(-1, !g.out[0].on);   // all outputs follow output A
  }
  s_press_ms = -1;
}
static void button_isr(void) { k_work_reschedule(&s_button_work, K_MSEC(20)); }

// ---- POWER button (v0.4 PCB): hold 3 s = ship mode (the button wakes the nPM1300 again) ---------------------------
static int64_t s_power_ms = -1;
static void power_work(struct k_work *w);
static K_WORK_DELAYABLE_DEFINE(s_power_work, power_work);
static void power_work(struct k_work *w) {
  ARG_UNUSED(w);
  if (!board_power_pressed()) {
    s_power_ms = -1;
    return;
  }
  const int64_t now = k_uptime_get();
  if (s_power_ms < 0) s_power_ms = now;
  if (now - s_power_ms >= 3000) {
    LOG_WRN("POWER held 3 s: ship mode");
    power_ship_mode();
    return;
  }
  k_work_reschedule(&s_power_work, K_MSEC(50));
}
static void power_isr(void) { k_work_reschedule(&s_power_work, K_MSEC(20)); }
static void sense_isr(void) { power_kick(); }

// ---- boost input current: ISNS sampling, budget, charge for the fuel gauge ---------------------------------------------
#define ISNS_PERIOD_MS 100   // sample ISNS every <= 100 ms while lit (hardware/SPEC.md section 9)
static sld_budget_t s_budget;
static struct k_spinlock s_charge_lock;
static float s_charge_as;        // A*s since the last light_string_avg_a()
static __maybe_unused int64_t s_charge_t0 = -1;

float light_string_avg_a(void) {
#if BOARD_HAS_SUPPLY
  return supply_cell_avg_a();   // only the high-power (cell) path bypasses the nPM1300
#else
  if (!BOARD_HAS_ISENSE) return NAN;
  k_spinlock_key_t key = k_spin_lock(&s_charge_lock);
  const int64_t now = k_uptime_get();
  float avg = NAN;
  if (s_charge_t0 >= 0 && now > s_charge_t0) avg = s_charge_as / ((now - s_charge_t0) / 1000.0f);
  s_charge_as = 0;
  s_charge_t0 = now;
  k_spin_unlock(&s_charge_lock, key);
  return avg;
#endif
}

static void isns_sample(uint32_t dt_ms) {
  const float a = board_isense_amps();
  if (isnan(a)) return;
  sld_budget_update(&s_budget, a, SLD_BUDGET_A);
  k_spinlock_key_t key = k_spin_lock(&s_charge_lock);
  s_charge_as += a * dt_ms / 1000.0f;
  k_spin_unlock(&s_charge_lock, key);
}

// ---- light thread ---------------------------------------------------------------------------------------------------
static void light_thread(void *a, void *b, void *c) {
  float gain[2] = {0}, lv[2] = {1, 1};
  bool awake = false;
  int64_t last = k_uptime_get();
  for (;;) {
    const int32_t flash = flash_elapsed();
    if (!awake && !app_any_on() && flash < 0) {
      k_sem_take(&s_kick, K_FOREVER);   // idle: the CPU sleeps until something changes
      last = k_uptime_get();
      continue;
    }
    if (!awake) {
      const uint32_t hold = power_fault_hold_ms();
      if (hold || !board_wake(true)) {   // fault back-off, or the light supply did not come up (back-off recorded)
        board_wake(false);
        g.duty[0] = g.duty[1] = 0;
#if BOARD_HAS_SUPPLY
        // not time yet (VIN_BB / VM bleeding, low cell, back-off hold), or the fault back-off
        k_sem_take(&s_kick, K_MSEC(MAX(MAX(power_fault_hold_ms(), supply_retry_ms()), 100)));
#else
        k_sem_take(&s_kick, K_MSEC(MAX(power_fault_hold_ms(), 100)));
#endif
        last = k_uptime_get();
        continue;
      }
      awake = true;
      for (int o = 0; o < NOUT; o++) lv[o] = sld_level01(g.out[o].level);
    }
#if BOARD_HAS_SUPPLY
    // the supply tripped (it switched VM off itself), or the string type changed (VSEL / mode need a restart)
    if (!supply_running() || supply_cells() != g.cells) {
      board_wake(false);
      awake = false;
      g.duty[0] = g.duty[1] = 0;
      continue;
    }
#endif
    const int64_t now = k_uptime_get();
    uint32_t dt = (uint32_t) MIN(now - last, 1000);
    last = now;

    float duty[2] = {0, 0};
    bool all_dark = true, moving = false;
    uint32_t next_ms = UINT32_MAX;
    for (int o = 0; o < NOUT; o++) {
      sld_out_t *s = &g.out[o];
      // hardware-fresh: the string type sets VM instead of a duty cap
      const float cap = BOARD_HAS_SUPPLY ? CONFIG_SLD_MAX_POWER_PCT / 100.0f
                                         : sld_out_cap_rail(g.cells, g.rail, BOARD_HAS_STRING_TYPES,
                                                            CONFIG_SLD_MAX_POWER_PCT);
      if (s->fx_restart) {
        s->fx_restart = false;
        fx_start(&s->fx, s->effect);
      }
      gain[o] = sld_fade_step(gain[o], s->on, dt, CONFIG_SLD_ONOFF_FADE_MS);
      // the stack steps CurrentLevel during Level Control transitions: smooth the steps (tau ~60 ms)
      const float target = sld_level01(s->level);
      lv[o] += (target - lv[o]) * fminf(1, 0.015f * dt);
      if (fabsf(target - lv[o]) < 0.001f) lv[o] = target;
      else moving = true;
      if (gain[o] != (s->on ? 1.0f : 0.0f)) moving = true;
      if (s->on || gain[o] > 0) all_dark = false;
      if (flash >= 0) {   // identify / joined: full on / off, effect clock frozen so the effect resumes in place
        duty[o] = sld_flash_lit((uint32_t) flash) ? cap * g.bat_cap : 0;
        continue;
      }
      bool done = false;
      float v = 1;
      if (s->effect && (s->on || gain[o] > 0)) {
        v = fx_step(&s->fx, dt, g.speed, &done);
        next_ms = MIN(next_ms, fx_ms_to_next_frame(&s->fx));
      }
      if (done && s->on) app_set_on(o, false);   // Sunset finished (stays selected: next On runs it again)
      duty[o] = sld_duty(gain[o], lv[o], v, cap, g.bat_cap, g.switch_on);
    }
    const uint32_t hold = power_fault_hold_ms();
    if (hold) {   // DRV8833 fault: bridge off, retry after the back-off (power.c)
      const float zero[2] = {0, 0};
      board_drive(zero, g.wiring);
      board_wake(false);
      awake = false;
      g.duty[0] = g.duty[1] = 0;
      k_sem_take(&s_kick, K_MSEC(hold));
      continue;
    }
#if BOARD_HAS_SUPPLY
    {   // power cap and per-bridge current limit, measured by the supply thread (it kicks us when they change)
      float k[2];
      supply_scales(k);
      for (int o = 0; o < NOUT; o++) duty[o] *= k[o];
    }
#else
    // boost input budget <= 1.0 A: the worst-case bound for these duties on this rail and cell, and the ISNS loop
    if (BOARD_HAS_STRING_TYPES) {
      const float k = fminf(sld_budget_static_scale(duty, NOUT, sld_rail_volts(g.rail), g.vbat, SLD_BUDGET_A),
                            s_budget.scale);
      for (int o = 0; o < NOUT; o++) duty[o] *= k;
    }
#endif
    board_drive(duty, g.wiring);
    for (int o = 0; o < NOUT; o++) g.duty[o] = duty[o];
    static int64_t last_isns, last_rail;
    if (duty[0] > 0 || duty[1] > 0) {
      if (now - last_isns >= ISNS_PERIOD_MS) {
        isns_sample((uint32_t) MIN(now - last_isns, 1000));
        last_isns = now;
      }
      if (BOARD_HAS_ISENSE) next_ms = MIN(next_ms, ISNS_PERIOD_MS);
      if (BOARD_HAS_RAIL && now - last_rail >= 1000) {   // LIGHT VOLTAGE: poll ~1 Hz while lit (edges also interrupt)
        last_rail = now;
        if (board_rail() != g.rail) power_kick();
      }
      if (BOARD_HAS_RAIL) next_ms = MIN(next_ms, 1000);
    } else {
      last_isns = now;
    }

    if (flash < 0 && all_dark) {   // fade-out finished: driver to sleep
      board_wake(false);
      g.duty[0] = g.duty[1] = 0;
      awake = false;
      continue;
    }
    if (flash >= 0 || moving) next_ms = TICK_MS;
    k_sem_take(&s_kick, next_ms == UINT32_MAX ? K_FOREVER : K_MSEC(MAX(next_ms, 1)));
  }
}
K_THREAD_DEFINE(s_light_tid, 2048, light_thread, NULL, NULL, NULL, 5, 0, 0);

int main(void) {
  if (IS_ENABLED(CONFIG_RAM_POWER_DOWN_LIBRARY)) power_down_unused_ram();
  fx_seed(sys_rand32_get());
  sld_settings_load();
  LOG_INF("String Light Driver (Zigbee, nRF54LM20A) %s, %s: level %u, effect %d %s, speed %.2f, auto-off %.1f h",
          APP_VERSION_STRING, CONFIG_SLD_VARIANT_NAME, g.out[0].level, g.out[0].effect, fx_name(g.out[0].effect),
          (double) g.speed, (double) g.autooff_h);
  if (board_init(sense_isr, button_isr, power_isr)) LOG_ERR("board init failed");
#if BOARD_HAS_SUPPLY
  supply_init();   // back-off from the last run, watchdog (before the board: the lit flag is read from settings)
#endif
  g.switch_on = board_switch_on();
  g.rail = board_rail();
  sld_budget_init(&s_budget);
  power_init();
  zigbee_start();
  return 0;
}
