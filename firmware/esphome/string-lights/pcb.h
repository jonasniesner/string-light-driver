// String Light Driver PCB v0.3 (hardware/v0.3/DESIGN.md): output routing, boost + DRV8833 sequencing, string profiles,
// low-battery cap / cut-off. Used by board-pcb.yaml; the Zigbee firmware's board.c does the same in C.
#pragma once
#include <cmath>
#include "esphome/components/output/binary_output.h"
#include "esphome/components/output/float_output.h"
#include "esphome/core/hal.h"
#include "esphome/core/log.h"

namespace sld {

using esphome::output::BinaryOutput;
using esphome::output::FloatOutput;

// Wiring select index: how the four terminals A1 A2 B1 B2 are used.
enum Wiring {
  TWO_2WIRE = 0,   // string A on A1/A2, string B on B1/B2 (one-direction strings, + on A1 / B1)
  THREE_CA = 1,    // one 3-wire string, common + : COM = A1, set 1 = B1, set 2 = B2 (fully independent)
  THREE_CC = 2,    // one 3-wire string, common - : COM = A1, set 1 = B1, set 2 = B2 (each set <= 50 %, time-sliced)
};

// "2xAA" string profile: a resistorless 2xAA string on the 4.71 V boost, capped so it runs near its stock current
// (hardware/v0.3/sim/SIM.md sections 4-5: ~103 mA stock at 3.0 V; 143 mA average at 100 % on the 294 mA current limit).
static constexpr float CAP_2XAA = 0.72f;
// "CR2032" profile: a resistorless coin-cell micro string (20 LEDs in parallel). The coin cell's internal resistance
// holds it at ~65 mA; on the 4.71 V boost it runs into the 294 mA limit, so 65 / 294 = 0.22 keeps it at stock.
static constexpr float CAP_COIN = 0.22f;
// Low battery (on battery only): cap below CAP_V, lights off below CUTOFF_V (2 readings), back above RECOVER_V or on USB.
static constexpr float CAP_V = 3.40f, LOW_CAP = 0.5f, CUTOFF_V = 3.30f, RECOVER_V = 3.50f;
static constexpr uint32_t KEEP_AWAKE_MS = 2000;   // bridge + boost stay on this long after the last lit frame
static constexpr uint32_t BOOST_SETTLE_MS = 5;    // boost soft-start before the bridge wakes

struct Driver {
  FloatOutput *ain1{nullptr}, *ain2{nullptr}, *bin1{nullptr}, *bin2{nullptr};
  BinaryOutput *boost{nullptr}, *nsleep{nullptr};
  float level[2]{0, 0};    // light outputs (post-gamma) 0..1
  float cap[2]{1, 1};      // string profile per output
  float bat_cap{1};        // low-battery brightness cap
  bool switch_on{true};    // the board's power switch (SW_SENSE)
  bool cutoff{false};      // battery cut-off active
  int wiring{TWO_2WIRE};
  bool awake{false};
  uint32_t last_lit{0};
  int low_count{0};

  void set(int i, float v) { level[i] = v; apply(); }
  // 0 = 3xAA, 1 = 2xAA, 2 = CR2032 (select option order)
  void set_profile(int i, int index) { cap[i] = index == 1 ? CAP_2XAA : (index == 2 ? CAP_COIN : 1.0f); apply(); }
  void set_wiring(int w) { wiring = w; apply(); }
  void set_switch(bool on) { switch_on = on; apply(); }

  void wake() {
    boost->turn_on();                      // VM up first...
    esphome::delay(BOOST_SETTLE_MS);
    nsleep->turn_on();                     // ...then the bridge
    esphome::delay(2);                     // DRV8833 wake-up ~1 ms
    awake = true;
  }
  void sleep() {
    ain1->set_level(0); ain2->set_level(0); bin1->set_level(0); bin2->set_level(0);
    nsleep->turn_off();                    // bridge off first, then the boost
    boost->turn_off();
    awake = false;
  }
  void apply() {
    if (ain1 == nullptr) return;
    const bool enabled = switch_on && !cutoff;
    float a = enabled ? level[0] * cap[0] * bat_cap : 0, b = enabled ? level[1] * cap[1] * bat_cap : 0;
    const bool any = a > 0 || b > 0;
    if (any) {
      last_lit = esphome::millis();
      if (!awake) wake();
    }
    if (!awake) return;
    switch (wiring) {
      default:
      case TWO_2WIRE:   // forward = IN1 PWM, IN2 low
        ain1->set_level(a); ain2->set_level(0); bin1->set_level(b); bin2->set_level(0);
        break;
      case THREE_CA:
        // COM (A1) high: AIN 1/0. Set 1 (B1) conducts whenever BOUT1 is low = BIN2 high; set 2 (B2) whenever BOUT2
        // is low = BIN1 high. So BIN2 = set 1, BIN1 = set 2, each independent.
        ain1->set_level(any ? 1 : 0); ain2->set_level(0); bin1->set_level(b); bin2->set_level(a);
        break;
      case THREE_CC:
        // COM (A1) low: AIN 0/1. Set 1 lights in BIN 1/0, set 2 in 0/1: time-sliced, BIN1 in the first half of each
        // PWM period, BIN2 (phase_angle 180) in the second half.
        ain1->set_level(0); ain2->set_level(any ? 1 : 0); bin1->set_level(a * 0.5f); bin2->set_level(b * 0.5f);
        break;
    }
  }
  // every ~500 ms: driver to sleep once nothing has been lit for KEEP_AWAKE_MS
  void loop() {
    if (awake && level[0] <= 0 && level[1] <= 0 && esphome::millis() - last_lit > KEEP_AWAKE_MS) sleep();
    if (awake && !(switch_on && !cutoff) && esphome::millis() - last_lit > KEEP_AWAKE_MS) sleep();
  }
  // a battery reading; returns true when the cut-off has just started (the YAML turns the lights off)
  bool battery(float v, bool usb) {
    if (std::isnan(v)) return false;
    bool started = false;
    if (usb) {
      low_count = 0; cutoff = false; bat_cap = 1;
    } else {
      low_count = v < CUTOFF_V ? low_count + 1 : 0;
      if (!cutoff && low_count >= 2) { cutoff = true; started = true; }
      else if (cutoff && v > RECOVER_V) cutoff = false;
      bat_cap = v < CAP_V ? LOW_CAP : 1;
    }
    if (started) ESP_LOGW("sld", "Battery %.2f V: cut-off, lights off", v);
    apply();
    return started;
  }
};

inline Driver &drv() { static Driver d; return d; }

// Resting LiPo curve, 3.30 V (the cut-off) = 0 %.
inline float lipo_percent(float v) {
  static const float C[][2] = {{3.30f, 0},  {3.50f, 3},  {3.61f, 5},  {3.69f, 10}, {3.71f, 15}, {3.73f, 20},
                               {3.75f, 25}, {3.77f, 30}, {3.79f, 35}, {3.80f, 40}, {3.82f, 45}, {3.84f, 50},
                               {3.85f, 55}, {3.87f, 60}, {3.91f, 65}, {3.95f, 70}, {3.98f, 75}, {4.02f, 80},
                               {4.08f, 85}, {4.11f, 90}, {4.15f, 95}, {4.20f, 100}};
  const int n = sizeof C / sizeof C[0];
  if (std::isnan(v)) return NAN;
  if (v <= C[0][0]) return 0;
  if (v >= C[n - 1][0]) return 100;
  for (int i = 1; i < n; i++)
    if (v < C[i][0]) return C[i - 1][1] + (C[i][1] - C[i - 1][1]) * (v - C[i - 1][0]) / (C[i][0] - C[i - 1][0]);
  return 100;
}

}  // namespace sld
