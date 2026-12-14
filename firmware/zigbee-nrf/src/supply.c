// hardware-fresh light supply (supply.h). Sequences from reference/fresh-design-schematics/index.html "Firmware
// rules" and hardware-fresh/README.md, with the PR #1 review changes: the trim PWM idles high (M1), the start goes
// through the cell when it can (M3), the high-power cap follows the cell voltage (M2).
#include "supply.h"

#include <math.h>
#include <zephyr/drivers/hwinfo.h>
#include <zephyr/kernel.h>
#include <zephyr/logging/log.h>
#include <zephyr/task_wdt/task_wdt.h>

#include "app.h"
#include "board.h"
#include "power.h"
#include "settings.h"
#include "sld/supply.h"

LOG_MODULE_DECLARE(sld, CONFIG_SLD_LOG_LEVEL);

#define TRIM_SETTLE_MS  50    // R10 x C10 = 10 ms filter on D7
#define VM_UP_MS        40    // VM must reach its start set point this soon after D2 (firmware rules: ~20 ms)
#define FAULT_ARM_US    1000  // nFAULT is ignored until VM > SLD_VM_ARM + 1 ms (DRV8833 UVLO)
#define HANDOVER_MS     10    // cell start: VM up for this long before switching to 3V3_OUT
#define WDT_MS          500   // the control thread must run at least this often while VM is up
#define STALE_RETRY_MS  200   // VM still above the start set point: look again this often
#define IMON_OFF_MAX_A  0.015f   // IMON offset (bridge idle at start) larger than this: not an offset, ignore it

static K_MUTEX_DEFINE(s_lock);
static K_MUTEX_DEFINE(s_wdt_lock);
static K_SEM_DEFINE(s_run_sem, 0, 1);
static sld_supply_t s_sup;
static atomic_t s_running;
static atomic_t s_fault_flag;
static atomic_t s_off_at;            // uptime (ms, 32 bit) when VM was last switched off; boot counts as "just off":
                                     // a reset may have left VIN_BB charged (review: never trust a reset as cold)
static atomic_t s_uv_derate_pct = ATOMIC_INIT(100);   // lowered after an under-voltage trip (this boot)
static atomic_t s_clean_ms;          // lit time without a trip (clears the back-off)
static atomic_t s_shutdown;          // rebooting (OTA): no more starts
static int s_backoff;                // brown-out / watchdog back-off level
static uint32_t s_retry_ms;
static int s_wait_logged = -1;
static bool s_vsel_high;             // D1 as driven (light thread / cold work, with the cold work cancelled first)
static float s_cc_hint[3] = {NAN, NAN, NAN};   // CC types 1, 2: last regulated VM this boot
static float s_imon_off[2];
static int s_wdt = -1;
static float s_scale[2] = {1, 1};
static float s_vm_meas = NAN;
static struct k_spinlock s_charge_lock;
static float s_charge_as;
static int64_t s_charge_t0 = -1;

static uint32_t now32(void) { return (uint32_t) k_uptime_get(); }
static void mark_off(void) { atomic_set(&s_off_at, (atomic_val_t) now32()); }

static void set_lit(bool lit) {
  if (g.lit_flag == lit) return;
  g.lit_flag = lit;
  sld_settings_save_u32("lit", lit);
}

void supply_init(void) {
  uint32_t cause = 0;
  (void) hwinfo_get_reset_cause(&cause);
  (void) hwinfo_clear_reset_cause();
  // a run that ended with VM up: brown-out (a POR on this module: VSYS sags), watchdog, lock-up or a crash (fatal
  // errors reset the chip, CONFIG_RESET_ON_FATAL_ERROR); an OTA reboot clears the flag first (supply_shutdown)
  // the nRF54 sees a VSYS collapse only as a power-on reset: the nPM1300 tells VSYS-low and its own watchdog apart
  const uint8_t pmic = power_pmic_reset_cause();
  const bool ended_lit = g.lit_flag || (cause & (RESET_WATCHDOG | RESET_CPU_LOCKUP | RESET_BROWNOUT)) ||
                         (pmic & (NPM_RST_VSYS_LOW | NPM_RST_WATCHDOG));
  s_backoff = sld_backoff_boot(g.backoff, ended_lit);
  if (s_backoff != g.backoff) {
    g.backoff = (uint8_t) s_backoff;
    sld_settings_save_u32("backoff", g.backoff);
  }
  set_lit(false);
  atomic_set(&s_off_at, 0);
  if (s_backoff) LOG_WRN("previous run ended with the lights on (reset cause 0x%x, nPM1300 0x%02x): back-off level %d",
                         cause, pmic, s_backoff);
#if CONFIG_SLD_WATCHDOG
  const struct device *wdt = DEVICE_DT_GET_OR_NULL(DT_ALIAS(watchdog0));
  if (task_wdt_init(wdt && device_is_ready(wdt) ? wdt : NULL)) LOG_ERR("task watchdog init failed");
#endif
}

static void wdt_channel(bool on) {
#if CONFIG_SLD_WATCHDOG
  k_mutex_lock(&s_wdt_lock, K_FOREVER);
  if (on && s_wdt < 0) s_wdt = task_wdt_add(WDT_MS, NULL, NULL);   // NULL callback: reset
  else if (!on && s_wdt >= 0) {
    task_wdt_delete(s_wdt);
    s_wdt = -1;
  }
  k_mutex_unlock(&s_wdt_lock);
#endif
}

static void wdt_feed(void) {
#if CONFIG_SLD_WATCHDOG
  k_mutex_lock(&s_wdt_lock, K_FOREVER);
  if (s_wdt >= 0) task_wdt_feed(s_wdt);
  k_mutex_unlock(&s_wdt_lock);
#endif
}

uint32_t supply_hold_ms(void) { return sld_backoff_hold_ms(s_backoff, k_uptime_get()); }

uint32_t supply_retry_ms(void) { return s_retry_ms; }

// SLD_COLD_MS after a stop U1 can no longer run from VIN_BB: D7 low (saves the FB network current) and VSEL low
static void cold_work(struct k_work *w) {
  k_mutex_lock(&s_lock, K_FOREVER);
  if (!atomic_get(&s_running)) {
    board_trim(-1);
    board_vsel(false);
    s_vsel_high = false;
  }
  k_mutex_unlock(&s_lock);
}
static K_WORK_DELAYABLE_DEFINE(s_cold_work, cold_work);

// VM off, D7 at the bottom of the range (U1 may still run from VIN_BB: it then pulls VM down to the bottom, not up)
static void lines_off(void) {
  board_fault_arm(false);
  board_supply_lines(false, false);   // D2 low (mux off, DRV8833 asleep), then D8
  board_trim(1);
  k_work_reschedule(&s_cold_work, K_MSEC(SLD_COLD_MS));
}

static bool fail(const char *why) {
  lines_off();
  mark_off();
  atomic_set(&s_clean_ms, 0);
  atomic_set(&s_fault_flag, 1);
  wdt_channel(false);
  power_fault_event(why);
  set_lit(false);
  s_retry_ms = 0;
  return false;
}

static bool wait_for(int reason, uint32_t ms, const char *what, float v) {
  if (s_wait_logged != reason) LOG_INF("supply start deferred: %s (%.2f)", what, (double) v);
  s_wait_logged = reason;
  s_retry_ms = MAX(ms, 1);
  return false;
}

bool supply_start(void) {
  if (atomic_get(&s_running)) return true;
  s_retry_ms = 0;
  const uint32_t hold = supply_hold_ms();
  if (atomic_get(&s_shutdown)) return wait_for(9, 60000, "rebooting", 0);
  if (hold) return wait_for(10, hold, "back-off hold after resets with the lights on, s left", hold / 1000.0f);
  const float vbat = g.vbat > 0 ? g.vbat : NAN;
  const uint32_t off_ms = now32() - (uint32_t) atomic_get(&s_off_at);
  const sld_start_plan_t plan = sld_supply_plan(g.cells, g.vbus, vbat, off_ms, sld_backoff_no_high_power(s_backoff));
  if (plan.status == SLD_START_LOW_CELL) return wait_for(11, plan.wait_ms, "cell too low to start, V", vbat);
  if (plan.status == SLD_START_WAIT_COLD) {
    return wait_for(12, plan.wait_ms, "VIN_BB still bleeding, s to wait", plan.wait_ms / 1000.0f);
  }

  k_mutex_lock(&s_lock, K_FOREVER);
  const uint8_t cells = g.cells;
  const float hint = cells <= 2 ? s_cc_hint[cells] : NAN;
  sld_supply_init(&s_sup, cells, plan.high_power,
                  sld_backoff_derate(s_backoff) * atomic_get(&s_uv_derate_pct) / 100.0f, hint);
  k_mutex_unlock(&s_lock);
  const float v_start = sld_supply_start_vm(&s_sup.t);

  // 0. stale charge (review): never connect the bridge to more than the start set point, and change VSEL only with
  //    VM near 0 (U1 may still run from VIN_BB). D7 stays high (bottom of the range) meanwhile.
  struct k_work_sync sync;
  k_work_cancel_delayable_sync(&s_cold_work, &sync);
  const bool vsel_change = s_vsel_high != s_sup.t.vsel_high;
  const float vm0 = board_vm_volts();
  if (isnan(vm0)) return fail("VM_SENSE unreadable");
  if (vm0 > (vsel_change ? SLD_VM_OFF_V : v_start)) {
    board_trim(1);
    k_work_reschedule(&s_cold_work, K_MSEC(SLD_COLD_MS));
    return wait_for(13, STALE_RETRY_MS, "VM above the start set point, V", vm0);
  }
  s_wait_logged = -1;
  LOG_INF("supply start: type %u, %s%s, VM %.2f V (VSEL %s), cap %.2f W", cells,
          plan.cell_start ? "from the cell" : "from 3V3_OUT (USB)", plan.high_power ? ", high power" : "",
          (double) s_sup.t.vm, s_sup.t.vsel_high ? "high" : "low",
          (double) sld_supply_cap_w(plan.high_power, vbat, s_sup.derate));
  set_lit(true);   // cleared on a clean stop: still set at the next boot = the run ended in a reset

  // 1. trim first, VM still off: D7 at the start set point, settled through R10 / C10
  board_trim(sld_supply_start_trim(&s_sup, 0));
  k_msleep(TRIM_SETTLE_MS);
  // 2. range: VSEL only changes while VM is off
  board_vsel(s_sup.t.vsel_high);
  s_vsel_high = s_sup.t.vsel_high;
  // 3. source and mux: the cell start avoids U1's ~1 A soft start on the XIAO's 3V3_OUT (review M3)
  wdt_channel(true);
  board_supply_lines(true, plan.cell_start);
  // 4. VM must come up quickly: past SLD_VM_ARM (above the DRV8833 UVLO, below every start set point with the
  //    tolerance stack), then a little more time to get near the set point before nFAULT is armed
  const int64_t t0 = k_uptime_get();
  float vm;
  do {   // at least one reading, even if this thread was preempted for VM_UP_MS
    k_msleep(1);
    vm = board_vm_volts();
  } while (!(vm >= SLD_VM_ARM) && k_uptime_get() - t0 < VM_UP_MS);
  if (!(vm >= SLD_VM_ARM)) {
    LOG_ERR("supply start: VM %.2f V after %lld ms", (double) vm, k_uptime_get() - t0);
    return fail("VM did not come up");
  }
  for (int i = 0; i < 20 && !(vm >= 0.97f * v_start); i++) {
    k_msleep(1);
    vm = board_vm_volts();
  }
  k_busy_wait(FAULT_ARM_US);
  board_fault_arm(true);
  // 5. IMON offsets with the bridge idle (the light thread starts the PWM after we return)
  for (int k = 0; k < 2; k++) {
    float sum = 0;
    int n = 0;
    for (int i = 0; i < 4; i++) {
      const float a = board_imon_amps(k);
      if (!isnan(a)) {
        sum += a;
        n++;
      }
    }
    s_imon_off[k] = n && sum / n < IMON_OFF_MAX_A ? sum / n : 0;
  }
  if (plan.cell_start && !plan.high_power) {   // hand over to 3V3_OUT now that VM is up (cell -> 3V3_OUT is safe)
    k_msleep(HANDOVER_MS);
    board_src_bat_off();   // D8 only: never re-raises D2 after an nFAULT trip
  }
  if (board_fault_tripped()) return fail("DRV8833 nFAULT at start");   // the ISR already switched D2 / D8 off
  k_mutex_lock(&s_lock, K_FOREVER);
  s_scale[0] = s_scale[1] = 0;   // the control thread ramps them up (SLD_START_RAMP_MS)
  s_vm_meas = vm;
  k_mutex_unlock(&s_lock);
  atomic_set(&s_fault_flag, 0);
  atomic_set(&s_running, 1);
  k_sem_give(&s_run_sem);
  LOG_INF("supply up: VM %.2f V after %lld ms", (double) vm, k_uptime_get() - t0);
  return true;
}

void supply_stop(void) {
  k_mutex_lock(&s_lock, K_FOREVER);
  const bool was = atomic_set(&s_running, 0);
  if (s_sup.t.cc && s_sup.cells <= 2) s_cc_hint[s_sup.cells] = s_sup.cc_good;
  lines_off();          // D2 low, then D8; D7 high; D7 low and VSEL low after SLD_COLD_MS
  s_scale[0] = s_scale[1] = 1;
  s_vm_meas = NAN;
  k_mutex_unlock(&s_lock);
  wdt_channel(false);
  if (was) mark_off();
  set_lit(false);   // a clean stop (or a handled trip): not a brown-out
}

void supply_shutdown(void) {
  atomic_set(&s_shutdown, 1);
  k_mutex_lock(&s_lock, K_FOREVER);
  atomic_set(&s_running, 0);
  board_fault_arm(false);
  board_supply_lines(false, false);
  board_trim(1);
  k_mutex_unlock(&s_lock);
  wdt_channel(false);
  mark_off();
  set_lit(false);
}

bool supply_running(void) { return atomic_get(&s_running) != 0; }

uint8_t supply_cells(void) { return s_sup.cells; }

void supply_scales(float scale[2]) {
  k_mutex_lock(&s_lock, K_FOREVER);
  scale[0] = s_scale[0];
  scale[1] = s_scale[1];
  k_mutex_unlock(&s_lock);
}

bool supply_fault(void) { return atomic_get(&s_fault_flag) != 0; }

float supply_vm(void) {
  k_mutex_lock(&s_lock, K_FOREVER);
  const float meas = supply_running() ? s_vm_meas : NAN;
  k_mutex_unlock(&s_lock);
  if (!isnan(meas)) return meas;
  const sld_type_supply_t t = sld_type_supply(g.cells);
  return t.cc ? SLD_VM_FLOOR : t.vm;   // not running: what this string type starts at
}

float supply_cell_avg_a(void) {
  k_spinlock_key_t key = k_spin_lock(&s_charge_lock);
  const int64_t now = k_uptime_get();
  float avg = 0;
  if (s_charge_t0 >= 0 && now > s_charge_t0) avg = s_charge_as / ((now - s_charge_t0) / 1000.0f);
  s_charge_as = 0;
  s_charge_t0 = now;
  k_spin_unlock(&s_charge_lock, key);
  return avg;
}

// A trip in the control thread: everything off at once (the light thread then calls supply_stop and backs off)
static void trip(const char *why, bool undervolt) {
  board_supply_lines(false, false);
  board_fault_arm(false);
  atomic_set(&s_running, 0);
  atomic_set(&s_fault_flag, 1);
  atomic_set(&s_clean_ms, 0);
  wdt_channel(false);
  mark_off();
  if (undervolt) {   // U1 dropped out: lower the power cap for the rest of this boot (M2)
    atomic_set(&s_uv_derate_pct, MAX(40, atomic_get(&s_uv_derate_pct) * 3 / 4));
  }
  LOG_ERR("supply trip: %s", why);
  power_fault_event(why);
  light_kick();
}

static float imon(int k) {
  const float a = board_imon_amps(k);
  return isnan(a) ? a : fmaxf(0, a - s_imon_off[k]);
}

static void supply_thread(void *a, void *b, void *c) {
  int64_t last = k_uptime_get();
  for (;;) {
    if (!atomic_get(&s_running)) {
      k_sem_take(&s_run_sem, K_FOREVER);
      last = k_uptime_get();
      continue;
    }
    const int64_t t0 = k_uptime_get();
    sld_supply_in_t in = {
        .vm = board_vm_volts(),
        .i = {imon(0), imon(1)},
        .duty = {g.duty[0], g.duty[1]},
        .wiring = g.wiring,
        .vbat = g.vbat > 0 ? g.vbat : NAN,
        .vbus = g.vbus,
        .vdd = 0,
        .dt_ms = (uint32_t) CLAMP(t0 - last, 1, 1000),
    };
    last = t0;
    sld_supply_out_t out;
    bool changed = false;
    k_mutex_lock(&s_lock, K_FOREVER);
    if (!atomic_get(&s_running)) {   // stopped while we were reading
      k_mutex_unlock(&s_lock);
      continue;
    }
    if (board_fault_tripped()) {
      // the DRV8833 also pulls nFAULT at its UVLO: with VM low that was U1 dropping out, not a bridge fault
      const bool uv = !(in.vm >= SLD_VM_ARM) && !(s_vm_meas >= SLD_VM_ARM);
      k_mutex_unlock(&s_lock);
      trip(uv ? "DRV8833 nFAULT with VM low (supply dropped out)" : "DRV8833 nFAULT", uv);
      continue;
    }
    sld_supply_step(&s_sup, &in, &out);
    if (out.ev != SLD_SUP_RUN) {
      k_mutex_unlock(&s_lock);
      trip(out.ev == SLD_SUP_UNDERVOLT ? "VM under the DRV8833 UVLO (supply dropped out)"
           : out.ev == SLD_SUP_SENSE   ? "VM_SENSE unreadable"
                                       : "VM over-voltage",
           out.ev == SLD_SUP_UNDERVOLT);
      continue;
    }
    board_trim(out.trim_d);
    if (out.handover) {
      board_src_bat_off();   // D8 only: never re-raises D2 after an nFAULT trip
      LOG_INF("USB power: light supply moved to 3V3_OUT");
    }
    for (int o = 0; o < 2; o++) {
      if (fabsf(out.scale[o] - s_scale[o]) > 0.02f || (out.scale[o] == 1 && s_scale[o] != 1)) changed = true;
      s_scale[o] = out.scale[o];
    }
    s_vm_meas = in.vm;
    k_mutex_unlock(&s_lock);
    if (changed) light_kick();
    k_spinlock_key_t key = k_spin_lock(&s_charge_lock);
    s_charge_as += out.cell_a * in.dt_ms / 1000.0f;
    k_spin_unlock(&s_charge_lock, key);
    if (in.duty[0] > 0 || in.duty[1] > 0) atomic_add(&s_clean_ms, (atomic_val_t) in.dt_ms);
    if (s_backoff && atomic_get(&s_clean_ms) >= SLD_BACKOFF_CLEAR_MS) {
      s_backoff = 0;
      g.backoff = 0;
      sld_settings_save_u32("backoff", 0);
      LOG_INF("back-off cleared");
    }
    wdt_feed();
    const int64_t used = k_uptime_get() - t0;
    k_msleep(used >= SLD_SUPPLY_PERIOD_MS ? 1 : SLD_SUPPLY_PERIOD_MS - used);
  }
}
// above the light thread (5) and the ZBOSS thread (3): the trim, the trips and the watchdog feed must not wait for
// effect frames or the Zigbee stack (one step is a few ADC reads and some float maths every 20 ms)
K_THREAD_DEFINE(s_supply_tid, 1536, supply_thread, NULL, NULL, NULL, 2, 0, 0);
