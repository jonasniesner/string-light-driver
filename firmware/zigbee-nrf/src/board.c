// Board layer (board.h). Pin maps: variants/<variant>.overlay.
#include "board.h"

#include "sld/drive.h"
#include "sld/protect.h"
#include "sld/supply.h"
#if BOARD_HAS_SUPPLY
#include "supply.h"
#endif

#include <math.h>
#include <zephyr/drivers/adc.h>
#include <zephyr/drivers/gpio.h>
#include <zephyr/drivers/pwm.h>
#include <zephyr/kernel.h>
#include <zephyr/logging/log.h>

LOG_MODULE_DECLARE(sld, CONFIG_SLD_LOG_LEVEL);


#define PWM_SPEC(node, prop, idx) PWM_DT_SPEC_GET_BY_IDX(node, idx)
static const struct pwm_dt_spec s_pwm[] = {DT_FOREACH_PROP_ELEM_SEP(SLD_NODE, pwms, PWM_SPEC, (,))};
#define NPWM ARRAY_SIZE(s_pwm)

static const struct gpio_dt_spec s_sleep = GPIO_DT_SPEC_GET_OR(SLD_NODE, sleep_gpios, {0});   // fresh: = PWR_EN
static const struct gpio_dt_spec s_ain2 = GPIO_DT_SPEC_GET_OR(SLD_NODE, ain2_gpios, {0});
static const struct gpio_dt_spec s_boost = GPIO_DT_SPEC_GET_OR(SLD_NODE, boost_gpios, {0});    // BOOST_EN
static const struct gpio_dt_spec s_bst_on = GPIO_DT_SPEC_GET_OR(SLD_NODE, bst_on_gpios, {0});  // TPS61089 EN
static const struct gpio_dt_spec s_status = GPIO_DT_SPEC_GET_OR(SLD_NODE, status_gpios, {0});
static const struct gpio_dt_spec s_fault = GPIO_DT_SPEC_GET_OR(SLD_NODE, fault_gpios, {0});
static const struct gpio_dt_spec s_switch = GPIO_DT_SPEC_GET_OR(SLD_NODE, switch_gpios, {0});
static const struct gpio_dt_spec s_led = GPIO_DT_SPEC_GET_OR(DT_ALIAS(led0), gpios, {0});
#if DT_NODE_HAS_PROP(SLD_NODE, pair_gpios)
static const struct gpio_dt_spec s_button = GPIO_DT_SPEC_GET(SLD_NODE, pair_gpios);
#else
static const struct gpio_dt_spec s_button = GPIO_DT_SPEC_GET_OR(DT_ALIAS(sw0), gpios, {0});
#endif
static const struct gpio_dt_spec s_power = GPIO_DT_SPEC_GET_OR(SLD_NODE, power_gpios, {0});
static const struct gpio_dt_spec s_rail = GPIO_DT_SPEC_GET_OR(SLD_NODE, rail_gpios, {0});
static const struct gpio_dt_spec s_ntc_en = GPIO_DT_SPEC_GET_OR(SLD_NODE, ntc_en_gpios, {0});
#if BOARD_HAS_NTC
static const struct adc_dt_spec s_ntc = ADC_DT_SPEC_GET_BY_NAME(SLD_NODE, ntc);
#endif
#if BOARD_HAS_ISENSE
static const struct adc_dt_spec s_isense = ADC_DT_SPEC_GET_BY_NAME(SLD_NODE, isense);
#endif
#if BOARD_HAS_SUPPLY
static const struct gpio_dt_spec s_pwr_en = GPIO_DT_SPEC_GET(SLD_NODE, pwr_en_gpios);    // D2: mux on + nSLEEP
static const struct gpio_dt_spec s_src_bat = GPIO_DT_SPEC_GET(SLD_NODE, src_bat_gpios);  // D8: cell instead of 3V3_OUT
static const struct gpio_dt_spec s_vsel = GPIO_DT_SPEC_GET(SLD_NODE, vsel_gpios);        // D1: high range
static const struct pwm_dt_spec s_trim = {
    .dev = DEVICE_DT_GET(DT_PHANDLE_BY_IDX(SLD_NODE, trim_pwms, 0)),
    .channel = DT_PHA_BY_IDX(SLD_NODE, trim_pwms, 0, channel),
    .period = DT_PHA_BY_IDX(SLD_NODE, trim_pwms, 0, period),
    .flags = DT_PHA_BY_IDX(SLD_NODE, trim_pwms, 0, flags),
};
static const struct adc_dt_spec s_vm = ADC_DT_SPEC_GET_BY_NAME(SLD_NODE, vm);
static const struct adc_dt_spec s_imon[2] = {ADC_DT_SPEC_GET_BY_NAME(SLD_NODE, imon_a),
                                             ADC_DT_SPEC_GET_BY_NAME(SLD_NODE, imon_b)};
BUILD_ASSERT(DT_PHA_BY_IDX(SLD_NODE, trim_pwms, 0, flags) & PWM_POLARITY_INVERTED,
             "trim PWM must be inverted (idle high = lowest VM, PR #1 review M1)");
static atomic_t s_fault_armed, s_fault_tripped;
#define TRIM_D_MIN 0.03f
static struct gpio_callback s_fault_cb;
#endif

static struct gpio_callback s_sense_cb, s_button_cb, s_power_cb, s_rail_cb;
static void (*s_sense_changed)(void);
static void (*s_button_fn)(void);
static void (*s_power_fn)(void);
static bool s_awake;

static void sense_isr(const struct device *d, struct gpio_callback *cb, uint32_t pins) {
  if (s_sense_changed) s_sense_changed();
}
#if BOARD_HAS_SUPPLY
// nFAULT (fresh): switch the mux off at once (D2 low also puts the DRV8833 to sleep), the supply thread does the rest
static void fault_isr(const struct device *d, struct gpio_callback *cb, uint32_t pins) {
  if (!atomic_get(&s_fault_armed) || gpio_pin_get_dt(&s_fault) != 1) return;
  gpio_pin_set_dt(&s_pwr_en, 0);
  gpio_pin_set_dt(&s_src_bat, 0);
  atomic_set(&s_fault_tripped, 1);
  atomic_set(&s_fault_armed, 0);
  if (s_sense_changed) s_sense_changed();
}
#endif
static void button_isr(const struct device *d, struct gpio_callback *cb, uint32_t pins) {
  if (s_button_fn) s_button_fn();
}
static void power_isr(const struct device *d, struct gpio_callback *cb, uint32_t pins) {
  if (s_power_fn) s_power_fn();
}

static void out(const struct gpio_dt_spec *g, int v) {
  if (g->port) gpio_pin_set_dt(g, v);
}

static int in_irq(const struct gpio_dt_spec *g, struct gpio_callback *cb, gpio_callback_handler_t h) {
  if (!g->port) return 0;
  if (!gpio_is_ready_dt(g)) return -ENODEV;
  gpio_pin_configure_dt(g, GPIO_INPUT);
  gpio_init_callback(cb, h, BIT(g->pin));
  gpio_add_callback_dt(g, cb);
  return gpio_pin_interrupt_configure_dt(g, GPIO_INT_EDGE_BOTH);
}

int board_init(void (*sense_changed)(void), void (*button)(void), void (*power)(void)) {
  s_sense_changed = sense_changed;
  s_button_fn = button;
  s_power_fn = power;
  for (size_t i = 0; i < NPWM; i++) {
    if (!pwm_is_ready_dt(&s_pwm[i])) {
      LOG_ERR("PWM %u not ready", i);
      return -ENODEV;
    }
  }
  const struct gpio_dt_spec *outs[] = {&s_sleep, &s_ain2, &s_boost, &s_bst_on, &s_status, &s_led, &s_ntc_en};
  for (size_t i = 0; i < ARRAY_SIZE(outs); i++)
    if (outs[i]->port) gpio_pin_configure_dt(outs[i], GPIO_OUTPUT_INACTIVE);
#if BOARD_HAS_SUPPLY
  // D2, D8, D1 low (R3 / R24 / R18 already hold them there in reset), D7 low (VM off), nFAULT input without its
  // pull-up until the supply arms it
  const struct gpio_dt_spec *sup[] = {&s_pwr_en, &s_src_bat, &s_vsel};
  for (size_t i = 0; i < ARRAY_SIZE(sup); i++) {
    if (!gpio_is_ready_dt(sup[i])) return -ENODEV;
    gpio_pin_configure_dt(sup[i], GPIO_OUTPUT_INACTIVE);
  }
  if (!pwm_is_ready_dt(&s_trim)) {
    LOG_ERR("trim PWM not ready");
    return -ENODEV;
  }
  board_trim(-1);
  if (!adc_is_ready_dt(&s_vm) || adc_channel_setup_dt(&s_vm) || adc_channel_setup_dt(&s_imon[0]) ||
      adc_channel_setup_dt(&s_imon[1])) {
    LOG_ERR("VM / IMON ADC not ready");
    return -ENODEV;
  }
  gpio_pin_configure_dt(&s_fault, GPIO_INPUT);
  gpio_init_callback(&s_fault_cb, fault_isr, BIT(s_fault.pin));
  gpio_add_callback_dt(&s_fault, &s_fault_cb);
  gpio_pin_interrupt_configure_dt(&s_fault, GPIO_INT_DISABLE);
#else
  // sense lines: one callback struct per line (they may be on different ports)
  static struct gpio_callback fault_cb;
  in_irq(&s_fault, &fault_cb, sense_isr);
#endif
  in_irq(&s_switch, &s_sense_cb, sense_isr);
  in_irq(&s_button, &s_button_cb, button_isr);
  in_irq(&s_power, &s_power_cb, power_isr);
  in_irq(&s_rail, &s_rail_cb, sense_isr);
#if BOARD_HAS_NTC
  if (!adc_is_ready_dt(&s_ntc) || adc_channel_setup_dt(&s_ntc)) LOG_ERR("NTC ADC not ready");
#endif
#if BOARD_HAS_ISENSE
  if (!adc_is_ready_dt(&s_isense) || adc_channel_setup_dt(&s_isense)) LOG_ERR("current-sense ADC not ready");
#endif
  board_wake(false);
  LOG_INF("board %s: %d output(s), %u PWM, %d Hz", CONFIG_SLD_VARIANT_NAME, BOARD_OUTPUTS, NPWM, CONFIG_SLD_PWM_HZ);
  return 0;
}

static void pwm_out(size_t ch, float duty, bool at_end) {
  if (ch >= NPWM) return;
  const uint32_t period = PWM_HZ(CONFIG_SLD_PWM_HZ);
  duty = duty < 0 ? 0 : (duty > 1 ? 1 : duty);
  if (!at_end) {
    pwm_set_dt(&s_pwm[ch], period, (uint32_t) lroundf(duty * period));
  } else {
    // pulse at the end of the period: inverted polarity, low for the first (1 - duty)
    pwm_set(s_pwm[ch].dev, s_pwm[ch].channel, period, (uint32_t) lroundf((1 - duty) * period),
            s_pwm[ch].flags ^ PWM_POLARITY_INVERTED);
  }
}

void board_inputs_off(void) {
  for (size_t c = 0; c < NPWM; c++) pwm_out(c, 0, false);
}

#if BOARD_HAS_SUPPLY
bool board_wake(bool awake) {
  if (awake == s_awake && awake) return true;
  if (!awake) {
    board_inputs_off();
    supply_stop();
    s_awake = false;
    return true;
  }
  s_awake = supply_start();
  return s_awake;
}

void board_supply_lines(bool pwr_en, bool src_bat) {
  // on: D8 before D2 (the source is chosen before the mux turns on); off: D2 before D8
  if (pwr_en) {
    gpio_pin_set_dt(&s_src_bat, src_bat);
    gpio_pin_set_dt(&s_pwr_en, 1);
  } else {
    gpio_pin_set_dt(&s_pwr_en, 0);
    gpio_pin_set_dt(&s_src_bat, src_bat);
  }
}

void board_src_bat_off(void) { gpio_pin_set_dt(&s_src_bat, 0); }

void board_vsel(bool high) { gpio_pin_set_dt(&s_vsel, high); }

void board_trim(float d) {
  // Inverted channel: the pulse is the LOW time; pulse 0 = constant high = lowest VM. A constant level is written to
  // the pin's GPIO latch, which is also what the pin shows whenever the PWM peripheral stops. So the latch must read
  // high whenever VM may be up: re-latch high (pulse 0) before running again after the constant-low off state, and
  // never ask for 100 % low (pulse = period) while running (d >= TRIM_D_MIN: at most ~0.1 V under the ceiling).
  static bool latched_low;
  const uint32_t period = s_trim.period;
  if (d < 0) {
    pwm_set_dt(&s_trim, period, period);   // constant low: only with PWR_EN low
    latched_low = true;
    return;
  }
  if (latched_low) {
    pwm_set_dt(&s_trim, period, 0);
    latched_low = false;
  }
  d = d > 1 ? 1 : (d < TRIM_D_MIN ? TRIM_D_MIN : d);
  uint32_t pulse = (uint32_t) lroundf((1 - d) * period);
  if (pulse >= period) pulse = period - 1;
  pwm_set_dt(&s_trim, period, pulse);
}

void board_fault_arm(bool arm) {
  if (arm) {
    atomic_set(&s_fault_tripped, 0);
    gpio_pin_configure_dt(&s_fault, GPIO_INPUT | GPIO_PULL_UP);
    atomic_set(&s_fault_armed, 1);
    gpio_pin_interrupt_configure_dt(&s_fault, GPIO_INT_EDGE_TO_ACTIVE);
    if (gpio_pin_get_dt(&s_fault) == 1) fault_isr(NULL, NULL, 0);   // already low when armed
  } else {
    atomic_set(&s_fault_armed, 0);
    gpio_pin_interrupt_configure_dt(&s_fault, GPIO_INT_DISABLE);
    gpio_pin_configure_dt(&s_fault, GPIO_INPUT);   // pull-up off while VM is off (firmware rules: sleep)
  }
}

bool board_fault_tripped(void) { return atomic_clear(&s_fault_tripped) != 0; }
#endif

#if !BOARD_HAS_SUPPLY
bool board_wake(bool awake) {
  if (awake == s_awake && awake) return true;
  s_awake = awake;
  // lib/src/drive.c: BOOST_EN -> 10 ms -> BST_ON -> 8 ms -> nSLEEP -> 1 ms -> PWM; off in reverse, PWM first
  sld_seq_step_t steps[4];
  const int n = sld_drive_sequence(awake, s_boost.port != NULL, s_bst_on.port != NULL, steps);
  for (int i = 0; i < n; i++) {
    switch (steps[i].line) {
      case SLD_LINE_BOOST_EN: out(&s_boost, steps[i].level); break;
      case SLD_LINE_BST_ON: out(&s_bst_on, steps[i].level); break;
      case SLD_LINE_NSLEEP: out(&s_sleep, steps[i].level); break;
      case SLD_LINE_PWM:
        // off: all inputs low (coast), the nRF PWM stops (no clock); on: the light thread drives it next
        if (!steps[i].level)
          for (size_t c = 0; c < NPWM; c++) pwm_out(c, 0, false);
        break;
    }
    if (steps[i].wait_ms) k_msleep(steps[i].wait_ms);
  }
  return true;
}
#endif

void board_drive(const float duty[2], sld_wiring_t wiring) {
  if (NPWM < SLD_CH_COUNT) {   // one output: AIN1 PWM, AIN2 held low
    pwm_out(0, duty[0], false);
    return;
  }
  sld_pwm_ch_t ch[SLD_CH_COUNT];
  sld_route(duty, wiring, ch);
  for (int i = 0; i < SLD_CH_COUNT; i++) pwm_out(i, ch[i].duty, ch[i].at_end);
}

void board_led_pairing(bool on) {
  out(&s_led, on);
  board_status_led(on);
}

void board_status_led(bool on) { out(&s_status, on); }

bool board_button_pressed(void) { return s_button.port && gpio_pin_get_dt(&s_button) == 1; }

bool board_power_pressed(void) { return s_power.port && gpio_pin_get_dt(&s_power) == 1; }

sld_rail_t board_rail(void) { return s_rail.port && gpio_pin_get_dt(&s_rail) == 1 ? SLD_RAIL_6V3 : SLD_RAIL_4V7; }

#if BOARD_HAS_NTC || BOARD_HAS_ISENSE || BOARD_HAS_SUPPLY
static int32_t read_mv(const struct adc_dt_spec *ch) {
  int16_t raw = 0;
  struct adc_sequence seq = {.buffer = &raw, .buffer_size = sizeof raw};
  if (adc_sequence_init_dt(ch, &seq) || adc_read_dt(ch, &seq)) return INT32_MIN;
  int32_t mv = raw;
  return adc_raw_to_millivolts_dt(ch, &mv) ? INT32_MIN : mv;
}
#endif

float board_ntc_ratio(void) {
#if BOARD_HAS_NTC
  out(&s_ntc_en, 1);   // divider powered only for the reading (165 uA for a few ms)
  k_msleep(2);
  const int32_t mv = read_mv(&s_ntc);
  out(&s_ntc_en, 0);
  return mv == INT32_MIN ? NAN : (float) mv / CONFIG_SLD_NTC_VEN_MV;
#else
  return NAN;
#endif
}

float board_isense_amps(void) {
#if BOARD_HAS_ISENSE
  const int32_t mv = read_mv(&s_isense);
  return mv == INT32_MIN ? NAN : sld_isense_amps((float) mv, DT_PROP(SLD_NODE, isense_mv_per_a));
#else
  return NAN;
#endif
}

bool board_switch_on(void) { return !s_switch.port || gpio_pin_get_dt(&s_switch) == 1; }

bool board_fault(void) {
#if BOARD_HAS_SUPPLY
  return atomic_get(&s_fault_armed) && gpio_pin_get_dt(&s_fault) == 1;
#else
  return s_awake && s_fault.port && gpio_pin_get_dt(&s_fault) == 1;
#endif
}

#if BOARD_HAS_SUPPLY
float board_vm_volts(void) {
  const int32_t mv = read_mv(&s_vm);
  return mv == INT32_MIN ? NAN : sld_vm_from_sense_mv((float) mv);
}

float board_imon_amps(int bridge) {
  const int32_t mv = read_mv(&s_imon[bridge ? 1 : 0]);
  return mv == INT32_MIN ? NAN : sld_imon_amps_mv((float) mv);
}
#endif

