// Shared state and entry points between the light thread, the Zigbee glue and the power / sensing code.
#pragma once
#include <stdbool.h>
#include <stdint.h>
#include <zephyr/kernel.h>

#include "board.h"
#include "sld/fx.h"
#include "sld/light.h"
#include "sld/route.h"

typedef struct {
  volatile bool on;
  volatile uint8_t level;      // ZCL CurrentLevel 1..254
  volatile int effect;         // 0..FX_COUNT
  volatile bool fx_restart;
  fx_state_t fx;               // light thread only
} sld_out_t;

typedef struct {
  sld_out_t out[BOARD_MAX_OUTPUTS];
  volatile float speed;        // 0.25..4
  volatile float autooff_h;    // 0..24, 0 = never
  volatile sld_wiring_t wiring;
  volatile uint8_t cells;      // string type, one for the board (strings are never mixed): 1 = CR2032 micro string,
                               // 2 = 2xAA, 3 = 3xAA, 4 = 4xAA
  volatile sld_rail_t rail;    // light voltage from the DIP switch (4.71 / 6.3 V)
  volatile float duty[BOARD_MAX_OUTPUTS];   // current output duties (light thread), for the fuel gauge
  volatile float vbat;         // last cell voltage (power.c), for the current budget; 0 = unknown
  volatile bool dusk;          // dusk mode enabled (USB-C solar panel)
  volatile int vbus_limit_ma;  // nPM1300 VBUS input current limit
  // power / sensing (written by power.c)
  volatile bool cutoff;        // battery cut-off: lights forced off
  volatile float bat_cap;      // brightness cap from the battery level
  volatile bool switch_on;     // board power switch (true on boards without one)
  volatile bool joined;
  volatile bool vbus;          // USB-C power present (power.c)
  // hardware-fresh light supply (supply.c), persisted
  volatile bool lit_flag;      // VM was up when this was last written: still set at boot = the run ended in a reset
  volatile uint8_t backoff;    // brown-out / watchdog back-off level
  uint8_t ldo1_off;            // LDO1 switch-off: 0 never tried, 1 tried (and not confirmed), 2 confirmed safe
} sld_state_t;

extern sld_state_t g;

// light.c-in-main.c: wake the light thread after any change
void light_kick(void);
// Average boost-input current (A) measured by ISNS since the last call (light thread integrates it while lit); NaN on
// boards without a current sense.
float light_string_avg_a(void);
// Turn output o on / off (o < 0 = all) as if a Zigbee command did it: updates the ZCL attribute too. Thread safe.
void app_set_on(int o, bool on);
bool app_any_on(void);
// The ZBOSS side changed output o's on/off state (called in the ZBOSS thread)
void app_on_changed(int o, bool on);
void app_level_changed(int o, uint8_t level);
// Analog Output written (ZBOSS thread): returns the value actually applied
float app_ao_written(uint8_t ep, float v);
// Identify / joined flash (3 x)
void app_flash(const char *why);
void app_identify_stop(void);
void app_pairing_led(bool pairing);
