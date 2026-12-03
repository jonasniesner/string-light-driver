// Board layer (board.h). Pin maps: README.md "Boards", hardware/DESIGN.md "Pin map".
#include "board.h"

#include <math.h>
#include <stddef.h>

#include "driver/gpio.h"
#include "driver/ledc.h"
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#if CONFIG_FAIRY_BOARD_PCB
#include "esp_adc/adc_cali.h"
#include "esp_adc/adc_cali_scheme.h"
#include "esp_adc/adc_oneshot.h"
#endif

#ifdef CONFIG_FAIRY_ANTENNA_EXTERNAL
#define ANT_EXTERNAL 1
#else
#define ANT_EXTERNAL 0
#endif

static const char *TAG = "board";

// ---- pins (XIAO ESP32-C6) ------------------------------------------------------------------------------------------
#define PIN_AIN1    GPIO_NUM_0    // D0 -> DRV8833 AIN1
#define PIN_AIN2    GPIO_NUM_1    // D1 -> DRV8833 AIN2
#define PIN_RF_EN   GPIO_NUM_3    // LOW = RF switch powered (Seeed wiki)
#define PIN_ANT_SEL GPIO_NUM_14   // LOW = onboard ceramic antenna, HIGH = external U.FL
#define PIN_LED     GPIO_NUM_15   // XIAO user LED (yellow), active LOW
#if CONFIG_FAIRY_BOARD_PCB
#define PIN_VBAT    GPIO_NUM_2    // D2 VBAT_SENSE = VBAT_SW / 2 (ADC1_CH2)
#define PIN_SLEEP   GPIO_NUM_21   // D3 nSLEEP (R3 pull-down)
#define PIN_BIN1    GPIO_NUM_22   // D4
#define PIN_BIN2    GPIO_NUM_23   // D5
#define PIN_STAT    GPIO_NUM_16   // D6 STATUS LED (red), active HIGH (UART0 TX: console is on USB-Serial-JTAG)
#define PIN_BOOST   GPIO_NUM_17   // D7 BOOST_CTL, HIGH = boost on (R10 pull-down)
#define PIN_FAULT   GPIO_NUM_19   // D8 nFAULT, open drain, internal pull-up
#define PIN_SW      GPIO_NUM_20   // D9 SW_SENSE, internal pull-up, LOW = switch OFF
#define PIN_USB     GPIO_NUM_18   // D10 USB_SENSE = charger PGOOD, LOW = USB present (R15 pull-up)
#define BOOST_SETTLE_MS 5         // boost soft-start before the bridge wakes
#else
#define PIN_SLEEP   GPIO_NUM_2    // D2 -> DRV8833 EEP / nSLEEP
#endif

#define PWM_BITS 13
#define PWM_FULL (1u << PWM_BITS)   // duty == PWM_FULL: constantly high

void (*board_sense_changed_isr)(void);
static bool s_awake;

#if CONFIG_FAIRY_BOARD_PCB
static const gpio_num_t PWM_PINS[] = {PIN_AIN1, PIN_AIN2, PIN_BIN1, PIN_BIN2};
#else
static const gpio_num_t PWM_PINS[] = {PIN_AIN1};
#endif
#define NPWM (sizeof PWM_PINS / sizeof PWM_PINS[0])

static void pwm_set(int ch, float duty01, float hpoint01) {
  uint32_t d = (uint32_t) lroundf(fminf(1, fmaxf(0, duty01)) * PWM_FULL);
  uint32_t h = (uint32_t) lroundf(hpoint01 * PWM_FULL);
  if (h >= PWM_FULL) h = PWM_FULL - 1;
  ledc_set_duty_with_hpoint(LEDC_LOW_SPEED_MODE, (ledc_channel_t) ch, d, h);
  ledc_update_duty(LEDC_LOW_SPEED_MODE, (ledc_channel_t) ch);
}

#if CONFIG_FAIRY_BOARD_PCB
static void IRAM_ATTR sense_isr(void *arg) {
  if (board_sense_changed_isr) board_sense_changed_isr();
}
#endif

void board_init(void) {
  // RF switch + antenna first (before the radio starts)
  uint64_t outs = BIT64(PIN_RF_EN) | BIT64(PIN_ANT_SEL) | BIT64(PIN_SLEEP) | BIT64(PIN_LED);
#if CONFIG_FAIRY_BOARD_PCB
  outs |= BIT64(PIN_BOOST) | BIT64(PIN_STAT);
#else
  outs |= BIT64(PIN_AIN2);
#endif
  gpio_config_t out = {.pin_bit_mask = outs, .mode = GPIO_MODE_OUTPUT};
  gpio_config(&out);
  gpio_set_level(PIN_RF_EN, 0);
  gpio_set_level(PIN_ANT_SEL, ANT_EXTERNAL);
  gpio_set_level(PIN_SLEEP, 0);
  gpio_set_level(PIN_LED, 1);   // off
#if CONFIG_FAIRY_BOARD_PCB
  gpio_set_level(PIN_BOOST, 0);
  gpio_set_level(PIN_STAT, 0);
  const gpio_num_t keep[] = {PIN_ANT_SEL, PIN_AIN1, PIN_AIN2, PIN_BIN1, PIN_BIN2, PIN_SLEEP, PIN_LED, PIN_BOOST, PIN_STAT};
#else
  gpio_set_level(PIN_AIN2, 0);
  const gpio_num_t keep[] = {PIN_ANT_SEL, PIN_AIN1, PIN_AIN2, PIN_SLEEP, PIN_LED};
#endif
  // keep their normal (driven) config during light sleep instead of the default sleep config
  for (size_t i = 0; i < sizeof keep / sizeof keep[0]; i++) gpio_sleep_sel_dis(keep[i]);
  // RF-switch power in light sleep: input, floating. On the XIAO C6 (Seeed v1.0 schematic, sheet 04) GPIO3 drives the
  // gate of Q3 (LP0404 P-FET) that powers the FM8625H RF switch, with R21 10k to +3V3 (R22 10k to GND is DNP). Driven
  // LOW = switch powered but 330 uA through R21; released, R21 pulls the gate high = switch off, 0 uA. The pad's sleep
  // select is switched by hardware: the active config (output LOW) comes back as the chip wakes, before the Zigbee
  // stack re-enables the 802.15.4 radio, so every TX/RX has the switch powered. Radio is off in light sleep anyway.
  gpio_sleep_sel_en(PIN_RF_EN);
  gpio_sleep_set_direction(PIN_RF_EN, GPIO_MODE_INPUT);
  gpio_sleep_set_pull_mode(PIN_RF_EN, GPIO_FLOATING);

  ledc_timer_config_t t = {.speed_mode = LEDC_LOW_SPEED_MODE, .duty_resolution = PWM_BITS,
                           .timer_num = LEDC_TIMER_0, .freq_hz = CONFIG_FAIRY_PWM_HZ, .clk_cfg = LEDC_USE_XTAL_CLK};
  ESP_ERROR_CHECK(ledc_timer_config(&t));
  for (size_t i = 0; i < NPWM; i++) {
    ledc_channel_config_t c = {.gpio_num = PWM_PINS[i], .speed_mode = LEDC_LOW_SPEED_MODE, .channel = (ledc_channel_t) i,
                               .timer_sel = LEDC_TIMER_0, .duty = 0, .hpoint = 0};
    ESP_ERROR_CHECK(ledc_channel_config(&c));
  }

#if CONFIG_FAIRY_BOARD_PCB
  gpio_config_t in = {.pin_bit_mask = BIT64(PIN_FAULT) | BIT64(PIN_SW) | BIT64(PIN_USB), .mode = GPIO_MODE_INPUT,
                      .pull_up_en = GPIO_PULLUP_ENABLE, .intr_type = GPIO_INTR_ANYEDGE};
  gpio_config(&in);
  gpio_set_pull_mode(PIN_USB, GPIO_FLOATING);   // R15 100k on the board
  const gpio_num_t sense[] = {PIN_FAULT, PIN_SW, PIN_USB};
  for (size_t i = 0; i < 3; i++) {
    gpio_sleep_sel_dis(sense[i]);
    gpio_isr_handler_add(sense[i], sense_isr, NULL);   // needs gpio_install_isr_service() first (app_main)
  }
#endif
  ESP_LOGI(TAG, "board %s: %d output(s), PWM %d Hz", BOARD_NAME, BOARD_OUTPUTS, CONFIG_FAIRY_PWM_HZ);
}

// Pins latched low while idle (light off) so nothing floats or glitches in light sleep.
static void hold(bool on) {
  for (size_t i = 0; i < NPWM; i++) on ? gpio_hold_en(PWM_PINS[i]) : gpio_hold_dis(PWM_PINS[i]);
  on ? gpio_hold_en(PIN_SLEEP) : gpio_hold_dis(PIN_SLEEP);
#if CONFIG_FAIRY_BOARD_PCB
  on ? gpio_hold_en(PIN_BOOST) : gpio_hold_dis(PIN_BOOST);
#else
  on ? gpio_hold_en(PIN_AIN2) : gpio_hold_dis(PIN_AIN2);
#endif
}

void board_wake(bool awake) {
  s_awake = awake;
  if (awake) {
    hold(false);
#if CONFIG_FAIRY_BOARD_PCB
    gpio_set_level(PIN_BOOST, 1);                    // boost first: VM up before the bridge wakes
    vTaskDelay(pdMS_TO_TICKS(BOOST_SETTLE_MS));
#endif
    gpio_set_level(PIN_SLEEP, 1);
    vTaskDelay(pdMS_TO_TICKS(2));                    // DRV8833 wake-up ~1 ms
  } else {
    for (size_t i = 0; i < NPWM; i++) pwm_set(i, 0, 0);
    gpio_set_level(PIN_SLEEP, 0);                    // bridge off first, then the boost
#if CONFIG_FAIRY_BOARD_PCB
    gpio_set_level(PIN_BOOST, 0);
#endif
    hold(true);
  }
}

void board_drive(const float *duty, board_wiring_t wiring) {
#if CONFIG_FAIRY_BOARD_PCB
  const float a = duty[0], b = duty[1];
  const bool any = a > 0 || b > 0;
  switch (wiring) {
    default:
    case WIRING_TWO_2WIRE:   // forward = IN1 PWM, IN2 low (coast between pulses)
      pwm_set(0, a, 0); pwm_set(1, 0, 0);
      pwm_set(2, b, 0); pwm_set(3, 0, 0);
      break;
    case WIRING_3WIRE_CA:
      // COM (A1) held high: AIN 1/0. Set 1 (B1) conducts whenever BOUT1 is low = BIN2 high (BIN 0/1 or 1/1);
      // set 2 (B2) whenever BOUT2 is low = BIN1 high (1/0 or 1/1). So BIN2 = set 1 duty, BIN1 = set 2 duty, independent.
      pwm_set(0, any ? 1 : 0, 0); pwm_set(1, 0, 0);
      pwm_set(2, b, 0); pwm_set(3, a, 0);
      break;
    case WIRING_3WIRE_CC:
      // COM (A1) held low: AIN 0/1. Set 1 lights in BIN 1/0, set 2 in 0/1; both high would short nothing but light
      // neither, so the two pulses are time-sliced: BIN1 in the first half of each PWM period, BIN2 in the second.
      pwm_set(0, 0, 0); pwm_set(1, any ? 1 : 0, 0);
      pwm_set(2, a * 0.5f, 0); pwm_set(3, b * 0.5f, 0.5f);
      break;
  }
#else
  (void) wiring;
  pwm_set(0, duty[0], 0);
#endif
}

void board_led_pairing(bool on) {
  gpio_hold_dis(PIN_LED);
  gpio_set_level(PIN_LED, on ? 0 : 1);
  gpio_hold_en(PIN_LED);
  board_status_led(on);
}

void board_status_led(bool on) {
#if CONFIG_FAIRY_BOARD_PCB
  gpio_hold_dis(PIN_STAT);
  gpio_set_level(PIN_STAT, on);
  gpio_hold_en(PIN_STAT);
#else
  (void) on;
#endif
}

float board_lipo_percent(float v) {
  // resting LiPo curve (V, %), 3.30 V = 0 % (the low-battery cut-off)
  static const float C[][2] = {{3.30f, 0},  {3.50f, 3},  {3.61f, 5},  {3.69f, 10}, {3.71f, 15}, {3.73f, 20},
                               {3.75f, 25}, {3.77f, 30}, {3.79f, 35}, {3.80f, 40}, {3.82f, 45}, {3.84f, 50},
                               {3.85f, 55}, {3.87f, 60}, {3.91f, 65}, {3.95f, 70}, {3.98f, 75}, {4.02f, 80},
                               {4.08f, 85}, {4.11f, 90}, {4.15f, 95}, {4.20f, 100}};
  const int n = sizeof C / sizeof C[0];
  if (v <= C[0][0]) return 0;
  if (v >= C[n - 1][0]) return 100;
  for (int i = 1; i < n; i++)
    if (v < C[i][0]) return C[i - 1][1] + (C[i][1] - C[i - 1][1]) * (v - C[i - 1][0]) / (C[i][0] - C[i - 1][0]);
  return 100;
}

#if CONFIG_FAIRY_BOARD_PCB
static adc_oneshot_unit_handle_t s_adc;
static adc_cali_handle_t s_cali;

static float read_vbat(void) {
  if (!s_adc) {
    adc_oneshot_unit_init_cfg_t u = {.unit_id = ADC_UNIT_1};
    if (adc_oneshot_new_unit(&u, &s_adc) != ESP_OK) { s_adc = NULL; return NAN; }
    adc_oneshot_chan_cfg_t c = {.atten = ADC_ATTEN_DB_12, .bitwidth = ADC_BITWIDTH_DEFAULT};
    adc_oneshot_config_channel(s_adc, ADC_CHANNEL_2, &c);
    adc_cali_curve_fitting_config_t cc = {.unit_id = ADC_UNIT_1, .chan = ADC_CHANNEL_2, .atten = ADC_ATTEN_DB_12,
                                          .bitwidth = ADC_BITWIDTH_DEFAULT};
    if (adc_cali_create_scheme_curve_fitting(&cc, &s_cali) != ESP_OK) s_cali = NULL;
  }
  int sum = 0, n = 0;
  for (int i = 0; i < 16; i++) {
    int raw, mv;
    if (adc_oneshot_read(s_adc, ADC_CHANNEL_2, &raw) != ESP_OK) continue;
    if (s_cali && adc_cali_raw_to_voltage(s_cali, raw, &mv) == ESP_OK) sum += mv;
    else sum += raw * 3300 / 4095;   // uncalibrated fallback
    n++;
  }
  return n ? 2.0f * sum / n / 1000.0f : NAN;   // VBAT_SENSE = VBAT_SW / 2 (2 x 1 M)
}
#endif

void board_sense(board_sense_t *s, bool read_battery) {
#if CONFIG_FAIRY_BOARD_PCB
  s->valid = true;
  s->usb = gpio_get_level(PIN_USB) == 0;
  s->switch_on = gpio_get_level(PIN_SW) == 1;
  s->fault = s_awake && gpio_get_level(PIN_FAULT) == 0;   // nFAULT only means something awake
  if (read_battery) s->vbat = read_vbat();
#else
  (void) read_battery;
  s->valid = false;
  s->usb = false;
  s->switch_on = true;
  s->fault = false;
  s->vbat = NAN;
#endif
}
