// String-light effect helpers (string-lights.yaml + string-lights-single.yaml / string-lights-dual.yaml).
// string_type single (one-direction string, units 1-4): one level v 0..1, written with fx::level().
// string_type dual (2-wire anti-parallel string = two LED groups):
//   A = current one way (DRV8833 AOUT1 -> AOUT2, the light's "cold white" channel)
//   B = current the other way (the "warm white" channel)
//   effects compute a level 0..1 for A and B and call fx::ab().
// Either way the light's own brightness slider still scales everything and gamma is applied after, so levels are
// "perceived" brightness.
#pragma once
#include <cmath>
#include <string>
#include <utility>
#include <vector>
#include "esphome/components/light/light_state.h"
#include "esphome/components/output/float_output.h"
#include "esphome/core/hal.h"
#include "esphome/core/helpers.h"

namespace fx {

using esphome::light::LightState;

// set by fx::ab while an effect runs; the light's on_state puts A/B back to 1/1 when the effect is switched to None
inline bool &dirty() { static bool d = false; return d; }

// Gamma the light applies (keep equal to gamma_correct in the YAML).
static constexpr float GAMMA = 2.8f;

// ---- time ------------------------------------------------------------------------------------------------------
// Effect clock in seconds, 0 when the effect starts, running at "Effect speed" (0.25x..4x). Call once per frame:
//   const float t = fx::time(initial_run, id(fx_speed).state);
struct Clock { uint32_t last = 0; float t = 0; };
inline Clock &clk() { static Clock c; return c; }
inline float time(bool initial, float speed) {
  Clock &c = clk();
  const uint32_t now = esphome::millis();
  if (initial) { c.t = 0; c.last = now; }
  if (!(speed > 0)) speed = 1;
  c.t += (now - c.last) / 1000.0f * speed;
  c.last = now;
  return c.t;
}

// Per-light clock, for configs with more than one light running effects at once (the PCB's strings A and B):
//   const float t = fx::time(id(string_a), initial_run, id(fx_speed).state);
inline float time(LightState *l, bool initial, float speed) {
  static std::vector<std::pair<LightState *, Clock>> clocks;
  Clock *c = nullptr;
  for (auto &p : clocks) if (p.first == l) c = &p.second;
  if (c == nullptr) { clocks.push_back({l, Clock{}}); c = &clocks.back().second; initial = true; }
  const uint32_t now = esphome::millis();
  if (initial) { c->t = 0; c->last = now; }
  if (!(speed > 0)) speed = 1;
  c->t += (now - c->last) / 1000.0f * speed;
  c->last = now;
  return c->t;
}

// ---- shapes (all return 0..1) --------------------------------------------------------------------------------------
inline float clamp(float v) { return v < 0 ? 0 : (v > 1 ? 1 : v); }
inline float phase(float t, float period) { float p = fmodf(t / period, 1.0f); return p < 0 ? p + 1 : p; }   // 0..1 sawtooth
inline float sine(float t, float period, float ph = 0) { return 0.5f - 0.5f * cosf(6.2831853f * (t / period + ph)); }  // starts at 0
inline float tri(float t, float period, float ph = 0) { float p = phase(t + ph * period, period); return p < 0.5f ? p * 2 : 2 - p * 2; }
inline float square(float t, float period, float duty = 0.5f, float ph = 0) { return phase(t + ph * period, period) < duty ? 1.0f : 0.0f; }
inline float pulse(float p, float start, float len) { return (p >= start && p < start + len) ? 1.0f : 0.0f; }  // window on a phase
inline float smooth(float x) { x = clamp(x); return x * x * (3 - 2 * x); }                                     // smoothstep
inline float rnd() { return esphome::random_float(); }                                                          // 0..1
inline float rnd(float lo, float hi) { return lo + (hi - lo) * rnd(); }
inline float approach(float cur, float target, float k) { return cur + (target - cur) * k; }               // 1-pole smoothing
inline float mix(float a, float b, float x) { return a + (b - a) * x; }

// ---- output ----------------------------------------------------------------------------------------------------------
// The H-bridge can only light one group at a time: with both A and B above 0 it flips direction every few ms, so
// each group gets half the time. ab() keeps that consistent: when one group is 0 the other is halved too (in output
// terms), so a crossfade never jumps in brightness where one side reaches 0. Use solo() for full-power single-group
// looks (A only / B only).
inline void raw(LightState *l, float a, float b) {
  auto call = l->make_call();
  call.set_cold_white(clamp(a));
  call.set_warm_white(clamp(b));
  call.set_transition_length(0);
  call.set_publish(false);
  call.set_save(false);
  call.perform();
  dirty() = true;
}
inline void ab(LightState *l, float a, float b) {
  static const float HALF = powf(0.5f, 1.0f / GAMMA);   // pre-gamma factor that halves the output
  a = clamp(a); b = clamp(b);
  if (a <= 0.0f) b *= HALF;
  else if (b <= 0.0f) a *= HALF;
  raw(l, a, b);
}
inline void solo(LightState *l, float a, float b) { raw(l, a, b); }

// ---- output, single (one-direction) strings ---------------------------------------------------------------------------
// fx::level(id(string_light), v) writes v (0..1) x the light's brightness, gamma-corrected, straight to the light's bound output
// (bound once at boot: fx::bind(id(string_light), id(out_a))). The light's own state is untouched, so the HA brightness
// slider keeps scaling the effect, and switching the effect to "None" (or any light call) rewrites the plain level.
struct Binding { LightState *light; esphome::output::FloatOutput *out; };
inline std::vector<Binding> &bindings() { static std::vector<Binding> b; return b; }
// Every light of this device (for auto-off). bind() registers its light; a light without a bound output (dual) calls
// fx::add_light(id(string_light)) at boot.
inline std::vector<LightState *> &lights() { static std::vector<LightState *> l; return l; }
inline void add_light(LightState *l) {
  for (auto *x : lights()) if (x == l) return;
  lights().push_back(l);
}
inline bool any_on() {
  for (auto *l : lights()) if (l->remote_values.is_on()) return true;
  return false;
}
inline void all_off() {
  for (auto *l : lights()) l->turn_off().perform();
}
inline void bind(LightState *l, esphome::output::FloatOutput *o) {
  bindings().push_back({l, o});
  if (l != nullptr) add_light(l);
}
inline void bind(esphome::output::FloatOutput *o) { bind(nullptr, o); }   // v1.x form: one light, any LightState
inline esphome::output::FloatOutput *output_of(LightState *l) {
  for (auto &b : bindings()) if (b.light == l || b.light == nullptr) return b.out;
  return nullptr;
}
inline void level(LightState *l, float v) {
  auto *o = output_of(l);
  if (o == nullptr) return;
  const auto &c = l->current_values;
  const float b = c.is_on() ? c.get_brightness() * clamp(v) : 0.0f;
  o->set_level(l->gamma_correct_lut(b));
}

// Sunset: an effect asks for its light to be turned off; done from an interval (fx::process_off()), outside the effect,
// so the effect isn't stopped mid-frame.
inline std::vector<LightState *> &off_requests() { static std::vector<LightState *> r; return r; }
inline void request_off(LightState *l) {
  for (auto *x : off_requests()) if (x == l) return;
  off_requests().push_back(l);
}
inline void process_off() {
  for (auto *l : off_requests()) l->turn_off().perform();
  off_requests().clear();
}

// ---- the classic 8-mode controller patterns (also used by Combination and Disco) -----------------------------------------
// 0 Steady, 1 In waves, 2 Sequential, 3 Slo-glo, 4 Chasing flash, 5 Slow fade, 6 Twinkle flash
inline void classic(int mode, float t, float &a, float &b) {
  switch (mode) {
    default:
    case 0: a = b = 1; break;                                                    // steady
    case 1: a = sine(t, 3); b = sine(t, 3, 0.25f); break;                        // in waves: both swell, B a quarter behind
    case 2: a = square(t, 2); b = 1 - a; break;                                  // sequential: A, B, A, B (1 s steps)
    case 3: {                                                                    // slo-glo: A glows up+down, then B
      const float p = phase(t, 8);
      a = p < 0.5f ? sinf(6.2831853f * p) : 0; b = p >= 0.5f ? sinf(6.2831853f * (p - 0.5f)) : 0; break;
    }
    case 4: { const float p = phase(t, 0.6f); a = pulse(p, 0, 0.2f); b = pulse(p, 0.5f, 0.2f); break; }  // chasing flash
    case 5: a = b = tri(t, 12); break;                                           // slow fade: 6 s up, 6 s down
    case 6: a = b = square(t, 1); break;                                         // twinkle/flash: 0.5 s on/off
  }
}

// The same 8 modes for a single (one-direction) string, as brightness patterns: returns the level 0..1.
inline float classic1(int mode, float t) {
  switch (mode) {
    default:
    case 0: return 1;                                                            // steady
    case 1: return mix(0.15f, 1, 0.6f * sine(t, 3) + 0.4f * sine(t, 1.3f));      // in waves: rolling swells
    case 2: return mix(0.25f, 1, square(t, 2));                                  // sequential: bright / dim, 1 s steps
    case 3: { const float p = phase(t, 8); return p < 0.5f ? mix(0.03f, 1, sinf(6.2831853f * p)) : 0.03f; }  // slo-glo
    case 4: return square(t, 0.3f, 0.4f);                                        // chasing flash: quick flashes
    case 5: return tri(t, 12);                                                   // slow fade: 6 s up, 6 s down
    case 6: return square(t, 1);                                                 // twinkle/flash: 0.5 s on/off
  }
}

// ---- Morse ------------------------------------------------------------------------------------------------------------
// Turns a message into on/off units (dot 1, dash 3, gap 1, letter gap 3, word gap 7). Returns true while "on" at unit u.
inline const char *morse_code(char c) {
  static const char *L[26] = {".-", "-...", "-.-.", "-..", ".", "..-.", "--.", "....", "..", ".---", "-.-", ".-..", "--",
                              "-.", "---", ".--.", "--.-", ".-.", "...", "-", "..-", "...-", ".--", "-..-", "-.--", "--.."};
  static const char *D[10] = {"-----", ".----", "..---", "...--", "....-", ".....", "-....", "--...", "---..", "----."};
  if (c >= 'a' && c <= 'z') c -= 32;
  if (c >= 'A' && c <= 'Z') return L[c - 'A'];
  if (c >= '0' && c <= '9') return D[c - '0'];
  return nullptr;
}
inline const std::vector<bool> &morse(const std::string &msg) {
  static std::string last = "\x01";
  static std::vector<bool> seq;
  if (msg == last) return seq;
  last = msg; seq.clear();
  for (char c : msg) {
    if (c == ' ') { seq.insert(seq.end(), 4, false); continue; }   // 3 already after the letter + 4 = 7
    const char *m = morse_code(c);
    if (!m) continue;
    for (const char *p = m; *p; p++) { seq.insert(seq.end(), *p == '-' ? 3 : 1, true); seq.push_back(false); }
    seq.insert(seq.end(), 2, false);
  }
  seq.insert(seq.end(), 7, false);   // pause before repeating
  return seq;
}

}  // namespace fx
