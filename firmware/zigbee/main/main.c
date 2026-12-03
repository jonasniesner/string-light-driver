// Fairy lights, Zigbee build: Seeed XIAO ESP32-C6 + DRV8833, one-direction 2-wire fairy string on OUT1.
// Zigbee End Device (Sleepy by default) for ZHA:
//   ep 1  Dimmable Light (Basic, Identify, Groups, Scenes, On/Off, Level Control) + Power Configuration (battery TODO)
//         + OTA Upgrade client (updates over Zigbee from ZHA, README "OTA")
//   ep 2  Analog Output "Effect"          0 = none, 1..24 = effect (list in README.md / effects.c)
//   ep 3  Analog Output "Effect speed"    0.25..4
//   ep 4  Analog Output "Auto-off hours"  0..24 (0 = never), on-device timer
// Settings + last brightness persist in NVS (namespace "fairy"). See README.md.
#include <math.h>
#include <string.h>

#include "driver/gpio.h"
#include "driver/ledc.h"
#include "esp_check.h"
#include "esp_log.h"
#include "esp_pm.h"
#include "esp_sleep.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "nvs.h"
#include "nvs_flash.h"

#include "esp_zigbee.h"
#include "ezbee/zha.h"

#include "effects.h"
#include "esp_ota_ops.h"
#include "ota_file_parser.h"
#include "version.h"

static const char *TAG = "fairy";

// bool Kconfig options are undefined when off: 0/1 versions for use in expressions
#ifdef CONFIG_FAIRY_SLEEPY
#define SLEEPY 1
#else
#define SLEEPY 0
#endif
#ifdef CONFIG_FAIRY_ANTENNA_EXTERNAL
#define ANT_EXTERNAL 1
#else
#define ANT_EXTERNAL 0
#endif

// ---- pins (XIAO ESP32-C6) ------------------------------------------------------------------------------------------
#define PIN_AIN1    GPIO_NUM_0    // D0 -> DRV8833 AIN1, LEDC PWM (forward = string lit)
#define PIN_AIN2    GPIO_NUM_1    // D1 -> DRV8833 AIN2, held LOW (one-direction string)
#define PIN_EEP     GPIO_NUM_2    // D2 -> DRV8833 EEP / nSLEEP, high only while lit
#define PIN_RF_EN   GPIO_NUM_3    // LOW = RF switch powered (Seeed wiki)
#define PIN_ANT_SEL GPIO_NUM_14   // LOW = onboard ceramic antenna, HIGH = external U.FL
#define PIN_LED     GPIO_NUM_15   // onboard user LED (yellow), active LOW
#define PIN_BOOT    GPIO_NUM_9    // BOOT button, active LOW (external pull-up on the board)

// ---- Zigbee --------------------------------------------------------------------------------------------------------
#define EP_LIGHT   1
#define EP_EFFECT  2
#define EP_SPEED   3
#define EP_AUTOOFF 4
#define ALL_CHANNELS_MASK 0x07FFF800U   // 11..26
#define MANUFACTURER "\x0f" "mrdarrengriffin"
#define MODEL        "\x0e" "FairyLights-C6"
#define SW_BUILD     "\x05" FW_VERSION_STR

// BACnet engineering units (Analog Output 0x0075): 95 = no units, 71 = hours
#define UNITS_NONE  95
#define UNITS_HOURS 71

#define GAMMA 2.8f   // same as the ESPHome build (gamma_correct: 2.8)
#define TICK_MS 10

// ---- state (written in the Zigbee task, read by the light task) -----------------------------------------------------
static volatile bool    s_on;
static volatile uint8_t s_level = 254;   // ZCL CurrentLevel 1..254
static volatile int     s_effect;        // 0..FX_COUNT
static volatile float   s_speed = 1;     // 0.25..4
static volatile float   s_autooff_h = 6; // 0..24, 0 = never
static volatile bool    s_fx_restart;
static volatile bool    s_joined;
// Identify / joined: flash the string 3 times (250 ms on / 250 ms off) until s_identify_until (esp_timer_get_time() us);
// the light state is untouched
static volatile int64_t s_identify_until, s_identify_start;
static uint16_t         s_identify_time_attr;   // last IdentifyTime seen (starts a flash only on 0 -> >0)

static TaskHandle_t       s_light_task;
static TaskHandle_t       s_button_task;
static esp_timer_handle_t s_autooff_timer, s_led_timer, s_steer_timer, s_ota_query_timer;
#if CONFIG_PM_ENABLE
static esp_pm_lock_handle_t s_pm_lock;
#endif

// ---- NVS ------------------------------------------------------------------------------------------------------------
static void nvs_put_u32(const char *key, uint32_t v) {
  nvs_handle_t h;
  if (nvs_open("fairy", NVS_READWRITE, &h) != ESP_OK) return;
  nvs_set_u32(h, key, v);
  nvs_commit(h);
  nvs_close(h);
}
static uint32_t nvs_get_u32_or(const char *key, uint32_t dflt) {
  nvs_handle_t h;
  uint32_t v = dflt;
  if (nvs_open("fairy", NVS_READONLY, &h) == ESP_OK) { nvs_get_u32(h, key, &v); nvs_close(h); }
  return v;
}
static void save_float(const char *key, float f) { uint32_t u; memcpy(&u, &f, 4); nvs_put_u32(key, u); }
static float load_float(const char *key, float dflt) {
  uint32_t u; memcpy(&u, &dflt, 4); u = nvs_get_u32_or(key, u);
  float f; memcpy(&f, &u, 4);
  return isfinite(f) ? f : dflt;
}

// ---- hardware -------------------------------------------------------------------------------------------------------
static void hw_init(void) {
  // RF switch + antenna first (before the radio starts)
  gpio_config_t out = {.pin_bit_mask = BIT64(PIN_RF_EN) | BIT64(PIN_ANT_SEL) | BIT64(PIN_AIN2) | BIT64(PIN_EEP) |
                                       BIT64(PIN_LED),
                       .mode = GPIO_MODE_OUTPUT};
  gpio_config(&out);
  gpio_set_level(PIN_RF_EN, 0);
  gpio_set_level(PIN_ANT_SEL, ANT_EXTERNAL);
  gpio_set_level(PIN_AIN2, 0);
  gpio_set_level(PIN_EEP, 0);
  gpio_set_level(PIN_LED, 1);   // off
  // keep their normal (driven) config during light sleep instead of the default sleep config
  const gpio_num_t keep[] = {PIN_ANT_SEL, PIN_AIN1, PIN_AIN2, PIN_EEP, PIN_LED};
  for (size_t i = 0; i < sizeof keep / sizeof keep[0]; i++) gpio_sleep_sel_dis(keep[i]);
  // RF-switch power in light sleep: input, floating. On the XIAO C6 (Seeed v1.0 schematic, sheet 04) GPIO3 drives the
  // gate of Q3 (LP0404 P-FET) that powers the FM8625H RF switch, with R21 10k to +3V3 (R22 10k to GND is DNP). Driven
  // LOW = switch powered but 330 uA through R21; released, R21 pulls the gate high = switch off, 0 uA. The pad's sleep
  // select is switched by hardware: the active config (output LOW) comes back as the chip wakes, before the Zigbee
  // stack re-enables the 802.15.4 radio, so every TX/RX has the switch powered. Radio is off in light sleep anyway.
  gpio_sleep_sel_en(PIN_RF_EN);
  gpio_sleep_set_direction(PIN_RF_EN, GPIO_MODE_INPUT);
  gpio_sleep_set_pull_mode(PIN_RF_EN, GPIO_FLOATING);

  ledc_timer_config_t t = {.speed_mode = LEDC_LOW_SPEED_MODE, .duty_resolution = LEDC_TIMER_13_BIT,
                           .timer_num = LEDC_TIMER_0, .freq_hz = CONFIG_FAIRY_PWM_HZ, .clk_cfg = LEDC_USE_XTAL_CLK};
  ESP_ERROR_CHECK(ledc_timer_config(&t));
  ledc_channel_config_t c = {.gpio_num = PIN_AIN1, .speed_mode = LEDC_LOW_SPEED_MODE, .channel = LEDC_CHANNEL_0,
                             .timer_sel = LEDC_TIMER_0, .duty = 0, .hpoint = 0};
  ESP_ERROR_CHECK(ledc_channel_config(&c));
}

// Pins latched low while idle (light off) so nothing floats or glitches in light sleep.
static void hw_hold(bool hold) {
  const gpio_num_t pins[] = {PIN_AIN1, PIN_AIN2, PIN_EEP};
  for (size_t i = 0; i < sizeof pins / sizeof pins[0]; i++) hold ? gpio_hold_en(pins[i]) : gpio_hold_dis(pins[i]);
}

static void pwm_write(float duty01) {
  const uint32_t max = (1u << 13) - 1;
  uint32_t d = (uint32_t) lroundf(duty01 * max);
  if (d > max) d = max;
  ledc_set_duty(LEDC_LOW_SPEED_MODE, LEDC_CHANNEL_0, d);
  ledc_update_duty(LEDC_LOW_SPEED_MODE, LEDC_CHANNEL_0);
}

// ---- Zigbee helpers (run in the Zigbee task via esp_zigbee_task_queue_post) -------------------------------------------
static void set_poll_interval(bool on) {
#if CONFIG_FAIRY_SLEEPY
  ezb_nwk_set_keepalive_interval(on ? CONFIG_FAIRY_POLL_ON_MS : CONFIG_FAIRY_POLL_OFF_MS);   // = long poll interval
#else
  (void) on;
#endif
}

static void light_set_on(bool on);
static void ota_query_schedule(void);

static void zb_turn_off(void *ctx) {
  (void) ctx;
  uint8_t off = 0;
  ezb_zcl_set_attr_value(EP_LIGHT, EZB_ZCL_CLUSTER_ID_ON_OFF, EZB_ZCL_CLUSTER_SERVER, EZB_ZCL_ATTR_ON_OFF_ON_OFF_ID,
                         EZB_ZCL_STD_MANUF_CODE, &off, false);
  light_set_on(false);
}
static void zb_toggle(void *ctx) {
  (void) ctx;
  uint8_t v = s_on ? 0 : 1;
  ezb_zcl_set_attr_value(EP_LIGHT, EZB_ZCL_CLUSTER_ID_ON_OFF, EZB_ZCL_CLUSTER_SERVER, EZB_ZCL_ATTR_ON_OFF_ON_OFF_ID,
                         EZB_ZCL_STD_MANUF_CODE, &v, false);
  light_set_on(v);
}
static void zb_set_ao(uint8_t ep, float v) {
  ezb_zcl_set_attr_value(ep, EZB_ZCL_CLUSTER_ID_ANALOG_OUTPUT, EZB_ZCL_CLUSTER_SERVER,
                         EZB_ZCL_ATTR_ANALOG_OUTPUT_PRESENT_VALUE_ID, EZB_ZCL_STD_MANUF_CODE, &v, false);
}
// write back a clamped/rounded value (ctx = endpoint)
static void zb_writeback(void *ctx) {
  const uint8_t ep = (uint8_t) (uintptr_t) ctx;
  zb_set_ao(ep, ep == EP_EFFECT ? (float) s_effect : ep == EP_SPEED ? s_speed : s_autooff_h);
}

static volatile uint8_t s_retry_mode = EZB_BDB_MODE_NETWORK_STEERING;
static void zb_retry(void *ctx) {
  (void) ctx;
  if (s_retry_mode != EZB_BDB_MODE_NETWORK_STEERING || !ezb_bdb_dev_joined())
    ezb_bdb_start_top_level_commissioning(s_retry_mode);
}
static void steer_timer_cb(void *arg) { esp_zigbee_task_queue_post(zb_retry, NULL); }

// ---- auto-off -----------------------------------------------------------------------------------------------------------
static void autooff_cb(void *arg) {
  ESP_LOGI(TAG, "Auto-off: time is up");
  esp_zigbee_task_queue_post(zb_turn_off, NULL);
}
static void autooff_restart(void) {
  esp_timer_stop(s_autooff_timer);
  if (s_on && s_autooff_h > 0) esp_timer_start_once(s_autooff_timer, (uint64_t) (s_autooff_h * 3600.0f * 1e6f));
}

// ---- light state -----------------------------------------------------------------------------------------------------------
static void light_set_on(bool on) {
  if (on == s_on) return;
  s_on = on;
  if (on) s_fx_restart = true;
  else nvs_put_u32("level", s_level);   // remembered for the next boot
  set_poll_interval(on);
  autooff_restart();
  ESP_LOGI(TAG, "Light %s (level %u, effect %d %s)", on ? "ON" : "OFF", s_level, s_effect, fx_name(s_effect));
  xTaskNotifyGive(s_light_task);
}

// ---- identify ---------------------------------------------------------------------------------------------------------
#define FLASH_COUNT 3
#define FLASH_HALF_US 250000
static bool identifying(void) { return s_identify_until && esp_timer_get_time() < s_identify_until; }
// Exactly FLASH_COUNT flashes, whatever IdentifyTime says; ignored while a flash run is going (so the several ways an
// Identify reaches us never double it), then the previous state / effect carries on.
static void identify_flash(const char *why) {
  if (identifying()) return;
  const int64_t now = esp_timer_get_time();
  s_identify_start = now;
  s_identify_until = now + (int64_t) FLASH_COUNT * 2 * FLASH_HALF_US;
  ESP_LOGI(TAG, "Flash x%d (%s)", FLASH_COUNT, why);
  xTaskNotifyGive(s_light_task);
}
static void identify_stop(void) {
  if (!identifying()) return;
  s_identify_until = esp_timer_get_time();   // ends on the light task's next tick
  ESP_LOGI(TAG, "Identify stop");
}
static void identify_effect(uint8_t effect_id) {
  switch (effect_id) {
    case 0xFF: identify_stop(); break;            // stop effect
    case 0xFE: break;                             // finish effect: let the 3 flashes finish
    default: identify_flash("trigger effect"); break;   // blink / breathe / okay / channel change
  }
}

// The light task: fades, effects, PWM, DRV sleep, PM lock. Blocks (lets the chip sleep) while off and idle.
static void light_task(void *arg) {
  float gain = 0;          // on/off fade 0..1
  float lv = s_level / 254.0f;
  bool awake = false;      // DRV awake + PM lock held + pins released
  hw_hold(true);
  for (;;) {
    if (!awake && !s_on && !identifying()) {
      ulTaskNotifyTake(pdTRUE, portMAX_DELAY);   // idle: sleep until something changes
      continue;
    }
    if (!awake) {
#if CONFIG_PM_ENABLE
      esp_pm_lock_acquire(s_pm_lock);
#endif
      hw_hold(false);
      gpio_set_level(PIN_EEP, 1);
      vTaskDelay(pdMS_TO_TICKS(2));   // DRV8833 wake-up ~1 ms
      awake = true;
      lv = s_level / 254.0f;
    }
    if (s_fx_restart) { s_fx_restart = false; fx_start(s_effect); }

    // on/off fade (linear in perceived brightness, like ESPHome's transition)
    const float step = (float) TICK_MS / (CONFIG_FAIRY_ONOFF_FADE_MS > 0 ? CONFIG_FAIRY_ONOFF_FADE_MS : 1);
    gain = s_on ? fminf(1, gain + step) : fmaxf(0, gain - step);
    // level: the stack steps CurrentLevel during Level Control transitions; smooth the steps (tau ~60 ms)
    lv += (s_level / 254.0f - lv) * 0.15f;

    // identify / joined: 3 x full on / off (full duty, ignores brightness and on/off); the effect clock is frozen meanwhile so
    // the effect resumes exactly where it was
    if (identifying()) {
      const bool lit = ((esp_timer_get_time() - s_identify_start) / FLASH_HALF_US) % 2 == 0;
      pwm_write(lit ? CONFIG_FAIRY_MAX_POWER_PCT / 100.0f : 0);
      vTaskDelay(pdMS_TO_TICKS(TICK_MS));
      continue;
    }
    bool done = false;
    const float v = s_effect ? fx_step(TICK_MS, s_speed, &done) : 1.0f;
    if (done && s_on) {   // Sunset finished -> off (the effect stays selected: next On runs the sunset again)
      esp_zigbee_task_queue_post(zb_turn_off, NULL);
    }
    const float b = gain * lv * v;
    pwm_write(powf(b, GAMMA) * (CONFIG_FAIRY_MAX_POWER_PCT / 100.0f));

    if (!s_on && gain <= 0) {   // fade-out finished: driver to sleep, pins latched, allow light sleep
      pwm_write(0);
      gpio_set_level(PIN_EEP, 0);
      hw_hold(true);
#if CONFIG_PM_ENABLE
      esp_pm_lock_release(s_pm_lock);
#endif
      awake = false;
      continue;
    }
    vTaskDelay(pdMS_TO_TICKS(TICK_MS));
  }
}

// ---- LED (blinks while not joined / pairing) ----------------------------------------------------------------------------------
static void led_timer_cb(void *arg) {
  static bool lit;
  lit = !lit;
  gpio_hold_dis(PIN_LED);
  gpio_set_level(PIN_LED, lit ? 0 : 1);
}
static void led_pairing(bool pairing) {
  if (pairing) {
    if (!esp_timer_is_active(s_led_timer)) esp_timer_start_periodic(s_led_timer, 250 * 1000);
  } else {
    esp_timer_stop(s_led_timer);
    gpio_hold_dis(PIN_LED);
    gpio_set_level(PIN_LED, 1);
    gpio_hold_en(PIN_LED);
  }
}

// ---- BOOT button: short press = toggle, hold 5 s = leave network + factory reset ---------------------------------------
static void IRAM_ATTR boot_isr(void *arg) {
  BaseType_t woken = pdFALSE;
  gpio_intr_disable(PIN_BOOT);
  vTaskNotifyGiveFromISR(s_button_task, &woken);
  portYIELD_FROM_ISR(woken);
}

static void zb_factory_reset(void *ctx) {
  (void) ctx;
  if (ezb_bdb_dev_joined()) {
    ESP_LOGW(TAG, "Factory reset: leaving the network");
    ezb_bdb_reset_via_local_action();   // -> EZB_ZDO_SIGNAL_LEAVE -> esp_zigbee_factory_reset()
  } else {
    esp_zigbee_factory_reset();
  }
}

static void button_task(void *arg) {
  gpio_config_t in = {.pin_bit_mask = BIT64(PIN_BOOT), .mode = GPIO_MODE_INPUT, .pull_up_en = GPIO_PULLUP_ENABLE};
  gpio_config(&in);
  gpio_sleep_sel_dis(PIN_BOOT);
  gpio_install_isr_service(0);
  gpio_isr_handler_add(PIN_BOOT, boot_isr, NULL);
  gpio_wakeup_enable(PIN_BOOT, GPIO_INTR_LOW_LEVEL);   // also sets the interrupt to low level
  esp_sleep_enable_gpio_wakeup();
  gpio_intr_enable(PIN_BOOT);
  for (;;) {
    ulTaskNotifyTake(pdTRUE, portMAX_DELAY);
    const int64_t t0 = esp_timer_get_time();
    bool reset = false;
    while (gpio_get_level(PIN_BOOT) == 0) {
      if (esp_timer_get_time() - t0 > 5000000) { reset = true; break; }
      vTaskDelay(pdMS_TO_TICKS(50));
    }
    const int64_t held = esp_timer_get_time() - t0;
    if (reset) {
      ESP_LOGW(TAG, "BOOT held 5 s: factory reset");
      esp_timer_stop(s_led_timer);
      gpio_hold_dis(PIN_LED);
      for (int i = 0; i < 10; i++) { gpio_set_level(PIN_LED, i & 1); vTaskDelay(pdMS_TO_TICKS(60)); }
      esp_zigbee_task_queue_post(zb_factory_reset, NULL);
      while (gpio_get_level(PIN_BOOT) == 0) vTaskDelay(pdMS_TO_TICKS(50));
    } else if (held > 30000 && held < 1500000) {
      esp_zigbee_task_queue_post(zb_toggle, NULL);
    }
    vTaskDelay(pdMS_TO_TICKS(50));
    gpio_intr_enable(PIN_BOOT);
  }
}

// ---- Zigbee signals ---------------------------------------------------------------------------------------------------------------
static void steering_failed(void) {
  static int tries;
  tries++;
  s_retry_mode = EZB_BDB_MODE_NETWORK_STEERING;
  // keep trying: quickly at first, then every 30 s (lets the chip sleep in between)
  esp_timer_start_once(s_steer_timer, (tries < 10 ? 2000 : 30000) * 1000ULL);
}

static bool app_signal_handler(const ezb_app_signal_t *sig) {
  const ezb_app_signal_type_t type = ezb_app_signal_get_type(sig);
  switch (type) {
    case EZB_ZDO_SIGNAL_SKIP_STARTUP:
      ezb_bdb_start_top_level_commissioning(EZB_BDB_MODE_INITIALIZATION);
      break;
    case EZB_BDB_SIGNAL_DEVICE_FIRST_START:
    case EZB_BDB_SIGNAL_DEVICE_REBOOT: {
      const ezb_bdb_comm_status_t st = *(ezb_bdb_comm_status_t *) ezb_app_signal_get_params(sig);
      if (st != EZB_BDB_STATUS_SUCCESS) {
        ESP_LOGW(TAG, "%s failed (0x%02x), retrying", ezb_app_signal_to_string(type), st);
        s_retry_mode = EZB_BDB_MODE_INITIALIZATION;
        esp_timer_start_once(s_steer_timer, 1000 * 1000ULL);
        break;
      }
      if (ezb_bdb_is_factory_new()) {
        ESP_LOGI(TAG, "Not joined: start pairing (network steering)");
        led_pairing(true);
        ezb_bdb_start_top_level_commissioning(EZB_BDB_MODE_NETWORK_STEERING);
      } else {
        ESP_LOGI(TAG, "Rejoined the network");
        s_joined = true;
        led_pairing(false);
        ota_query_schedule();
      }
    } break;
    case EZB_BDB_SIGNAL_STEERING: {
      const ezb_bdb_comm_status_t st = *(ezb_bdb_comm_status_t *) ezb_app_signal_get_params(sig);
      if (st == EZB_BDB_STATUS_SUCCESS) {
        ESP_LOGI(TAG, "Joined: PAN 0x%04hx, channel %d, short 0x%04hx", ezb_nwk_get_panid(),
                 ezb_nwk_get_current_channel(), ezb_nwk_get_short_address());
        s_joined = true;
        led_pairing(false);
        ota_query_schedule();
        identify_flash("joined");   // paired: 3 flashes on the string
      } else {
        ESP_LOGW(TAG, "Pairing failed (0x%02x): no open network yet, retrying", st);
        led_pairing(true);
        steering_failed();
      }
    } break;
    case EZB_ZDO_SIGNAL_LEAVE: {
      const ezb_zdo_signal_leave_params_t *p = ezb_app_signal_get_params(sig);
      ESP_LOGW(TAG, "Left the network (type %d)", p->leave_type);
      if (p->leave_type == EZB_ZDO_LEAVE_TYPE_RESET) esp_zigbee_factory_reset();   // removed / reset: back to pairing
    } break;
    default:
      ESP_LOGI(TAG, "Zigbee signal %s (0x%02x)", ezb_app_signal_to_string(type), type);
      break;
  }
  return true;
}

// ---- ZCL attribute changes -------------------------------------------------------------------------------------------------------------
static void on_set_attr(ezb_zcl_set_attr_value_message_t *m) {
  const ezb_zcl_attribute_t *a = &m->in.attribute;
  if (!a->data.value) return;
  const uint8_t ep = m->info.dst_ep;
  switch (m->info.cluster_id) {
    case EZB_ZCL_CLUSTER_ID_ON_OFF:
      if (a->id == EZB_ZCL_ATTR_ON_OFF_ON_OFF_ID) light_set_on(*(uint8_t *) a->data.value);
      break;
    case EZB_ZCL_CLUSTER_ID_LEVEL:
      if (a->id == EZB_ZCL_ATTR_LEVEL_CURRENT_LEVEL_ID) {
        uint8_t l = *(uint8_t *) a->data.value;
        s_level = l ? l : 1;
        xTaskNotifyGive(s_light_task);
      }
      break;
    case EZB_ZCL_CLUSTER_ID_IDENTIFY:
      if (a->id == EZB_ZCL_ATTR_IDENTIFY_IDENTIFY_TIME_ID) {
        const uint16_t t = *(uint16_t *) a->data.value;
        if (t && !s_identify_time_attr) identify_flash("identify time");   // only the start, not the countdown
        s_identify_time_attr = t;
      }
      break;
    case EZB_ZCL_CLUSTER_ID_ANALOG_OUTPUT: {
      if (a->id != EZB_ZCL_ATTR_ANALOG_OUTPUT_PRESENT_VALUE_ID) break;
      const float in = *(float *) a->data.value;
      float v = in;
      if (ep == EP_EFFECT) {
        int e = (int) lroundf(in);
        e = e < 0 ? 0 : (e > FX_COUNT ? FX_COUNT : e);
        v = (float) e;
        if (e != s_effect) { s_effect = e; s_fx_restart = true; nvs_put_u32("effect", e); }
        ESP_LOGI(TAG, "Effect %d: %s", e, fx_name(e));
      } else if (ep == EP_SPEED) {
        v = fminf(4, fmaxf(0.25f, roundf(in * 4) / 4));
        s_speed = v; save_float("speed", v);
        ESP_LOGI(TAG, "Effect speed %.2fx", v);
      } else if (ep == EP_AUTOOFF) {
        v = fminf(24, fmaxf(0, roundf(in * 2) / 2));
        s_autooff_h = v; save_float("autooff", v);
        autooff_restart();
        ESP_LOGI(TAG, "Auto-off %.1f h", v);
      }
      if (v != in) esp_zigbee_task_queue_post(zb_writeback, (void *) (uintptr_t) ep);
      xTaskNotifyGive(s_light_task);
    } break;
    default:
      break;
  }
}

// ---- OTA Upgrade client (esp-zigbee-sdk examples/ota_upgrade/ota_client) ------------------------------------------------------
static const esp_partition_t    *s_ota_part;
static esp_zb_ota_file_parser_t *s_ota_parser;
static esp_ota_handle_t          s_ota_handle;
static bool                      s_ota_busy;

static void ota_busy(bool busy) {   // stay awake and poll fast while downloading
  if (busy == s_ota_busy) return;
  s_ota_busy = busy;
#if CONFIG_PM_ENABLE
  busy ? esp_pm_lock_acquire(s_pm_lock) : esp_pm_lock_release(s_pm_lock);
#endif
#if CONFIG_FAIRY_SLEEPY
  ezb_nwk_set_keepalive_interval(busy ? 100 : (s_on ? CONFIG_FAIRY_POLL_ON_MS : CONFIG_FAIRY_POLL_OFF_MS));
#endif
}
static void ota_cleanup(void) {
  if (s_ota_parser) { esp_zb_free_ota_file_parser(s_ota_parser); s_ota_parser = NULL; }
  ota_busy(false);
}

static void ota_progress(ezb_zcl_ota_upgrade_client_progress_message_t *m) {
  esp_err_t ret = ESP_OK;
  switch (m->in.progress) {
    case EZB_ZCL_OTA_UPGRADE_PROGRESS_START:
      ESP_LOGW(TAG, "OTA start: file version 0x%08lx, %ld bytes", m->in.start.file_version, m->in.start.image_size);
      ota_busy(true);
      s_ota_part = esp_ota_get_next_update_partition(NULL);
      ESP_GOTO_ON_FALSE(s_ota_part, ESP_ERR_NOT_FOUND, exit, TAG, "no OTA partition");
      if (s_ota_parser) esp_zb_free_ota_file_parser(s_ota_parser);
      s_ota_parser = esp_zb_create_ota_file_parser(m->in.start.image_size);
      ESP_GOTO_ON_FALSE(s_ota_parser, ESP_ERR_NO_MEM, exit, TAG, "no OTA parser");
      ESP_GOTO_ON_ERROR(esp_ota_begin(s_ota_part, OTA_WITH_SEQUENTIAL_WRITES, &s_ota_handle), exit, TAG, "esp_ota_begin");
      break;
    case EZB_ZCL_OTA_UPGRADE_PROGRESS_RECEIVING:
      ESP_GOTO_ON_FALSE(s_ota_parser, ESP_ERR_INVALID_STATE, exit, TAG, "OTA not started");
      esp_zb_ota_file_parser_setup(s_ota_parser, m->in.receiving.block_size, m->in.receiving.block);
      do {
        ret = esp_zb_ota_file_parser_process(s_ota_parser);
        if (esp_zb_ota_file_parser_is_element_value(s_ota_parser) && s_ota_parser->element.type == UPGRADE_IMAGE) {
          ESP_GOTO_ON_FALSE(s_ota_parser->element.total <= s_ota_part->size, ESP_ERR_INVALID_SIZE, exit, TAG, "image too big");
          ESP_GOTO_ON_ERROR(esp_ota_write(s_ota_handle, s_ota_parser->element.val, s_ota_parser->element.length), exit,
                            TAG, "esp_ota_write");
        }
      } while (ret == ESP_ERR_NOT_FINISHED);
      ret = ESP_OK;
      break;
    case EZB_ZCL_OTA_UPGRADE_PROGRESS_CHECK:
      ret = esp_zb_ota_file_parser_check(s_ota_parser);
      break;
    case EZB_ZCL_OTA_UPGRADE_PROGRESS_APPLY:
      ESP_GOTO_ON_ERROR(esp_ota_end(s_ota_handle), exit, TAG, "esp_ota_end (image invalid?)");
      ESP_GOTO_ON_ERROR(esp_ota_set_boot_partition(s_ota_part), exit, TAG, "set boot partition");
      ESP_LOGW(TAG, "OTA image ok (0x%08lx), applying", m->in.apply.file_version);
      break;
    case EZB_ZCL_OTA_UPGRADE_PROGRESS_FINISH:
      ESP_LOGW(TAG, "OTA finished: restarting");
      esp_restart();
      break;
    case EZB_ZCL_OTA_UPGRADE_PROGRESS_ABORT:
      ESP_LOGW(TAG, "OTA aborted");
      if (s_ota_handle) esp_ota_abort(s_ota_handle);
      s_ota_handle = 0;
      ota_cleanup();
      break;
    default:
      break;
  }
exit:
  if (ret != ESP_OK) {
    if (s_ota_handle) esp_ota_abort(s_ota_handle);
    s_ota_handle = 0;
    ota_cleanup();
  }
  m->out.result = ret == ESP_OK ? EZB_ZCL_STATUS_SUCCESS : EZB_ZCL_STATUS_ABORT;
}

// Ask the coordinator (zigpy's OTA server, endpoint 1) for a newer image: 1 min after joining, then every 12 h.
// ZHA also announces images itself (Image Notify), but a sleepy device can miss those.
static void zb_ota_query(void *ctx) {
  (void) ctx;
  if (!ezb_bdb_dev_joined() || s_ota_busy) return;
  ezb_zcl_ota_upgrade_query_next_image_req_cmd_t req = {
      .cmd_ctrl = {.dst_addr = {.addr_mode = EZB_ADDR_MODE_SHORT, .u.short_addr = 0x0000}, .dst_ep = 1, .src_ep = EP_LIGHT},
      .payload = {.fc = 0, .manuf_code = FW_OTA_MANUF_CODE, .image_type = FW_OTA_IMAGE_TYPE,
                  .file_version = FW_OTA_FILE_VERSION},
  };
  ezb_zcl_ota_upgrade_query_next_image_cmd_req(&req);
}
static void ota_query_timer_cb(void *arg) {
  esp_zigbee_task_queue_post(zb_ota_query, NULL);
  esp_timer_stop(s_ota_query_timer);
  esp_timer_start_periodic(s_ota_query_timer, 12ULL * 3600 * 1000000);
}
static void ota_query_schedule(void) {
  esp_timer_stop(s_ota_query_timer);
  esp_timer_start_once(s_ota_query_timer, 60ULL * 1000000);
}

// Identify commands are also sniffed here (before the stack handles them; returning false lets the stack go on):
// Identify (0x00, IdentifyTime u16) and TriggerEffect (0x40, effect id + variant), cluster-specific frames only.
static bool raw_frame_handler(const ezb_zcl_raw_frame_t *f) {
  if (!f || !f->header || f->header->cluster_id != EZB_ZCL_CLUSTER_ID_IDENTIFY || (f->header->fc & 0x03) != 0x01)
    return false;
  if (f->header->cmd_id == 0x00) {
    identify_flash("identify");
  } else if (f->header->cmd_id == 0x40 && f->payload_length >= 1) {
    identify_effect(f->payload[0]);
  }
  return false;
}

static void zcl_action_handler(ezb_zcl_core_action_callback_id_t id, void *message) {
  switch (id) {
    case EZB_ZCL_CORE_SET_ATTR_VALUE_CB_ID:
      on_set_attr(message);
      break;
    case EZB_ZCL_CORE_IDENTIFY_EFFECT_CB_ID: {
      ezb_zcl_identify_effect_message_t *m = message;
      identify_effect(m->in.effect_id);
      m->out.result = EZB_ZCL_STATUS_SUCCESS;
    } break;
    case EZB_ZCL_CORE_OTA_UPGRADE_CLIENT_PROGRESS_CB_ID:
      ota_progress(message);
      break;
    case EZB_ZCL_CORE_OTA_UPGRADE_QUERY_NEXT_IMAGE_RSP_CB_ID: {
      ezb_zcl_ota_upgrade_query_next_image_rsp_message_t *m = message;
      if (m->in.image.status == EZB_ZCL_OTA_UPGRADE_STATUS_CODE_SUCCESS)
        ESP_LOGW(TAG, "OTA: image 0x%08lx available (%ld bytes)", m->in.image.file_version, m->in.image.size);
      m->out.result = EZB_ZCL_STATUS_SUCCESS;
    } break;
    default:
      break;
  }
}

// ---- device description --------------------------------------------------------------------------------------------------------------------
static ezb_af_ep_desc_t analog_output_ep(uint8_t ep_id, const char *zcl_desc, float value, float min, float max,
                                         float res, uint16_t units) {
  ezb_af_ep_config_t cfg = {.ep_id = ep_id, .app_profile_id = EZB_AF_HA_PROFILE_ID,
                            .app_device_id = EZB_ZHA_LEVEL_CONTROLLABLE_OUTPUT_DEVICE_ID, .app_device_version = 0};
  ezb_af_ep_desc_t ep = ezb_af_create_endpoint_desc(&cfg);
  ezb_zcl_analog_output_cluster_server_config_t ao = {.out_of_service = false, .present_value = value,
                                                      .status_flags = 0};
  ezb_zcl_cluster_desc_t c = ezb_zcl_analog_output_create_cluster_desc(&ao, EZB_ZCL_CLUSTER_SERVER);
  ezb_zcl_analog_output_cluster_desc_add_attr(c, EZB_ZCL_ATTR_ANALOG_OUTPUT_DESCRIPTION_ID, zcl_desc);
  ezb_zcl_analog_output_cluster_desc_add_attr(c, EZB_ZCL_ATTR_ANALOG_OUTPUT_MIN_PRESENT_VALUE_ID, &min);
  ezb_zcl_analog_output_cluster_desc_add_attr(c, EZB_ZCL_ATTR_ANALOG_OUTPUT_MAX_PRESENT_VALUE_ID, &max);
  ezb_zcl_analog_output_cluster_desc_add_attr(c, EZB_ZCL_ATTR_ANALOG_OUTPUT_RESOLUTION_ID, &res);
  ezb_zcl_analog_output_cluster_desc_add_attr(c, EZB_ZCL_ATTR_ANALOG_OUTPUT_ENGINEERING_UNITS_ID, &units);
  ESP_ERROR_CHECK(ezb_af_endpoint_add_cluster_desc(ep, c));
  return ep;
}

static void create_device(void) {
  ezb_af_device_desc_t dev = ezb_af_create_device_desc();

  ezb_zha_dimmable_light_config_t lc = EZB_ZHA_DIMMABLE_LIGHT_CONFIG();
  lc.basic_cfg.power_source = SLEEPY ? EZB_ZCL_BASIC_POWER_SOURCE_BATTERY : EZB_ZCL_BASIC_POWER_SOURCE_DC_SOURCE;
  lc.on_off_cfg.on_off = false;
  lc.level_cfg.current_level = s_level;
  ezb_af_ep_desc_t light = ezb_zha_create_dimmable_light(EP_LIGHT, &lc);

  ezb_zcl_cluster_desc_t basic = ezb_af_endpoint_get_cluster_desc(light, EZB_ZCL_CLUSTER_ID_BASIC, EZB_ZCL_CLUSTER_SERVER);
  ezb_zcl_basic_cluster_desc_add_attr(basic, EZB_ZCL_ATTR_BASIC_MANUFACTURER_NAME_ID, MANUFACTURER);
  ezb_zcl_basic_cluster_desc_add_attr(basic, EZB_ZCL_ATTR_BASIC_MODEL_IDENTIFIER_ID, MODEL);
  ezb_zcl_basic_cluster_desc_add_attr(basic, EZB_ZCL_ATTR_BASIC_SW_BUILD_ID_ID, SW_BUILD);

  // Level Control: OnOffTransitionTime = the plain on/off fade (1/10 s), for controllers that read it
  ezb_zcl_cluster_desc_t level = ezb_af_endpoint_get_cluster_desc(light, EZB_ZCL_CLUSTER_ID_LEVEL, EZB_ZCL_CLUSTER_SERVER);
  uint16_t onoff_tt = CONFIG_FAIRY_ONOFF_FADE_MS / 100;
  ezb_zcl_level_cluster_desc_add_attr(level, EZB_ZCL_ATTR_LEVEL_ON_OFF_TRANSITION_TIME_ID, &onoff_tt);

  // Power Configuration: battery placeholder. TODO(battery): no divider fitted yet, so voltage 0 and percentage 0xFF
  // (= unknown). Once a 2x200k divider is on an ADC pin (GPIO6 / MTCK pad, or move EEP to D3 and use GPIO2), read it with
  // adc_oneshot every few minutes and set BatteryVoltage (0x0020, 100 mV units) + BatteryPercentageRemaining (0x0021, 2x %).
  ezb_zcl_power_config_cluster_server_config_t pc = {0};
  ezb_zcl_cluster_desc_t power = ezb_zcl_power_config_create_cluster_desc(&pc, EZB_ZCL_CLUSTER_SERVER);
  uint8_t bv = 0, bp = 0xFF, bq = 1, bs = 0xFF /* unknown size */;
  ezb_zcl_power_config_cluster_desc_add_attr(power, EZB_ZCL_ATTR_POWER_CONFIG_BATTERY_VOLTAGE_ID, &bv);
  ezb_zcl_power_config_cluster_desc_add_attr(power, EZB_ZCL_ATTR_POWER_CONFIG_BATTERY_PERCENTAGE_REMAINING_ID, &bp);
  ezb_zcl_power_config_cluster_desc_add_attr(power, EZB_ZCL_ATTR_POWER_CONFIG_BATTERY_QUANTITY_ID, &bq);
  ezb_zcl_power_config_cluster_desc_add_attr(power, EZB_ZCL_ATTR_POWER_CONFIG_BATTERY_SIZE_ID, &bs);
  ESP_ERROR_CHECK(ezb_af_endpoint_add_cluster_desc(light, power));
  // OTA Upgrade client
  ezb_zcl_ota_upgrade_cluster_client_config_t oc = {
      .upgrade_server_id = EZB_ZCL_OTA_UPGRADE_UPGRADE_SERVER_ID_DEFAULT_VALUE, .file_offset = 0,
      .image_upgrade_status = EZB_ZCL_OTA_UPGRADE_IMAGE_UPGRADE_STATUS_DEFAULT_VALUE,
      .manufacturer_id = FW_OTA_MANUF_CODE, .image_type_id = FW_OTA_IMAGE_TYPE};
  ezb_zcl_cluster_desc_t ota = ezb_zcl_ota_upgrade_create_cluster_desc(&oc, EZB_ZCL_CLUSTER_CLIENT);
  ESP_ERROR_CHECK(ezb_zcl_ota_upgrade_cluster_desc_add_attr(ota, EZB_ZCL_ATTR_OTA_UPGRADE_CURRENT_FILE_VERSION_ID,
                                                            &(uint32_t){FW_OTA_FILE_VERSION}));
  ESP_ERROR_CHECK(ezb_af_endpoint_add_cluster_desc(light, ota));
  ESP_ERROR_CHECK(ezb_af_device_add_endpoint_desc(dev, light));

  ESP_ERROR_CHECK(ezb_af_device_add_endpoint_desc(
      dev, analog_output_ep(EP_EFFECT, "\x06" "Effect", (float) s_effect, 0, FX_COUNT, 1, UNITS_NONE)));
  ESP_ERROR_CHECK(ezb_af_device_add_endpoint_desc(
      dev, analog_output_ep(EP_SPEED, "\x0c" "Effect speed", s_speed, 0.25f, 4, 0.25f, UNITS_NONE)));
  ESP_ERROR_CHECK(ezb_af_device_add_endpoint_desc(
      dev, analog_output_ep(EP_AUTOOFF, "\x0e" "Auto-off hours", s_autooff_h, 0, 24, 0.5f, UNITS_HOURS)));

  ezb_af_node_desc_set_manuf_code(FW_OTA_MANUF_CODE);
  ESP_ERROR_CHECK(ezb_af_device_desc_register(dev));
  ezb_zcl_ota_upgrade_set_download_block_size(EP_LIGHT, 64);   // small blocks: no APS fragmentation via the parent
  ezb_zcl_core_action_handler_register(zcl_action_handler);
  ezb_zcl_raw_command_handler_register(raw_frame_handler);
}

static void zigbee_task(void *arg) {
  esp_zigbee_config_t cfg = {
      .device_config = {
          .device_type = EZB_NWK_DEVICE_TYPE_END_DEVICE,
          .install_code_policy = false,
          .zed_config = {.ed_timeout = EZB_NWK_ED_TIMEOUT_64MIN,
#if CONFIG_FAIRY_SLEEPY
                         .keep_alive = CONFIG_FAIRY_POLL_OFF_MS},
#else
                         .keep_alive = 3000},
#endif
      },
      .platform_config = {.storage_partition_name = "nvs",
                          .radio_config = {.radio_mode = ESP_ZIGBEE_RADIO_MODE_NATIVE}},
  };
  ESP_ERROR_CHECK(esp_zigbee_init(&cfg));
  ezb_aps_secur_enable_distributed_security(false);
  ESP_ERROR_CHECK(ezb_bdb_set_primary_channel_set(ALL_CHANNELS_MASK));
  ESP_ERROR_CHECK(ezb_bdb_set_secondary_channel_set(ALL_CHANNELS_MASK));
  ESP_ERROR_CHECK(ezb_app_signal_add_handler(app_signal_handler));
  ezb_nwk_set_rx_on_when_idle(!SLEEPY);
  create_device();
  ESP_ERROR_CHECK(esp_zigbee_start(false));
  esp_zigbee_launch_mainloop();
  esp_zigbee_deinit();
  vTaskDelete(NULL);
}

void app_main(void) {
  esp_err_t err = nvs_flash_init();
  if (err == ESP_ERR_NVS_NO_FREE_PAGES || err == ESP_ERR_NVS_NEW_VERSION_FOUND) {
    ESP_ERROR_CHECK(nvs_flash_erase());
    err = nvs_flash_init();
  }
  ESP_ERROR_CHECK(err);

  uint32_t lvl = nvs_get_u32_or("level", 254);
  s_level = (lvl >= 1 && lvl <= 254) ? lvl : 254;
  uint32_t e = nvs_get_u32_or("effect", 0);
  s_effect = e <= FX_COUNT ? (int) e : 0;
  s_speed = fminf(4, fmaxf(0.25f, load_float("speed", 1)));
  s_autooff_h = fminf(24, fmaxf(0, load_float("autooff", 6)));
  ESP_LOGI(TAG, "Fairy lights (Zigbee) " FW_VERSION_STR " level %u, effect %d %s, speed %.2f, auto-off %.1f h, sleepy %d", s_level,
           s_effect, fx_name(s_effect), s_speed, s_autooff_h, SLEEPY);

  hw_init();

#if CONFIG_PM_ENABLE
  ESP_ERROR_CHECK(esp_pm_lock_create(ESP_PM_NO_LIGHT_SLEEP, 0, "fairy_on", &s_pm_lock));
  esp_pm_config_t pm = {.max_freq_mhz = CONFIG_ESP_DEFAULT_CPU_FREQ_MHZ,
                        .min_freq_mhz = CONFIG_ESP_DEFAULT_CPU_FREQ_MHZ,
#if CONFIG_FAIRY_LIGHT_SLEEP && CONFIG_FREERTOS_USE_TICKLESS_IDLE
                        .light_sleep_enable = true
#else
                        .light_sleep_enable = false
#endif
  };
  ESP_ERROR_CHECK(esp_pm_configure(&pm));
#endif

  const esp_timer_create_args_t ta = {.callback = autooff_cb, .name = "autooff"};
  ESP_ERROR_CHECK(esp_timer_create(&ta, &s_autooff_timer));
  const esp_timer_create_args_t tl = {.callback = led_timer_cb, .name = "led"};
  ESP_ERROR_CHECK(esp_timer_create(&tl, &s_led_timer));
  const esp_timer_create_args_t ts = {.callback = steer_timer_cb, .name = "steer"};
  ESP_ERROR_CHECK(esp_timer_create(&ts, &s_steer_timer));
  const esp_timer_create_args_t tq = {.callback = ota_query_timer_cb, .name = "ota_query"};
  ESP_ERROR_CHECK(esp_timer_create(&tq, &s_ota_query_timer));

  xTaskCreate(light_task, "light", 4096, NULL, 6, &s_light_task);
  xTaskCreate(button_task, "button", 3072, NULL, 4, &s_button_task);
  xTaskCreate(zigbee_task, "zigbee", 8192, NULL, 5, NULL);
}
