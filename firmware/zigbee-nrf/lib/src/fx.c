// Effects for a single (one-direction) string. Port of firmware/esphome/string-lights/fx.h (shapes, classic1, Morse)
// and the 24 lambdas in firmware/esphome/string-lights-single.yaml. Each effect keeps its ESPHome update_interval, so
// the per-frame random probabilities behave the same as the ESPHome build. Same code as firmware/zigbee/main/effects.c;
// hardware independent (the random source is injectable: fx_set_rng), unit-tested in tests/unit.
#include "sld/fx.h"
#include <math.h>
#include <stddef.h>
#include <string.h>

#define TAU 6.2831853f

// ---- shapes (0..1) ------------------------------------------------------------------------------------------------
static inline float clampf(float v) { return v < 0 ? 0 : (v > 1 ? 1 : v); }
static inline float phase(float t, float period) { float p = fmodf(t / period, 1.0f); return p < 0 ? p + 1 : p; }
static inline float sine(float t, float period, float ph) { return 0.5f - 0.5f * cosf(TAU * (t / period + ph)); }
static inline float tri(float t, float period) { float p = phase(t, period); return p < 0.5f ? p * 2 : 2 - p * 2; }
static inline float square(float t, float period, float duty) { return phase(t, period) < duty ? 1.0f : 0.0f; }
static inline float pulse(float p, float start, float len) { return (p >= start && p < start + len) ? 1.0f : 0.0f; }
static inline float smooth(float x) { x = clampf(x); return x * x * (3 - 2 * x); }
// xorshift32 by default; the firmware seeds it from the hardware RNG, tests inject their own source
static uint32_t s_xs = 0x2545F491u;
static uint32_t xorshift(void) { s_xs ^= s_xs << 13; s_xs ^= s_xs >> 17; s_xs ^= s_xs << 5; return s_xs; }
static uint32_t (*s_rng)(void) = xorshift;
void fx_set_rng(uint32_t (*rng)(void)) { s_rng = rng ? rng : xorshift; }
void fx_seed(uint32_t seed) { s_xs = seed ? seed : 0x2545F491u; }
static inline float rnd(void) { return (s_rng() >> 8) / 16777216.0f; }
static inline float rndr(float lo, float hi) { return lo + (hi - lo) * rnd(); }
static inline float approach(float cur, float target, float k) { return cur + (target - cur) * k; }
static inline float mix(float a, float b, float x) { return a + (b - a) * x; }

// The classic 8-mode controller as brightness patterns (fx::classic1).
static float classic1(int mode, float t) {
  switch (mode) {
    default:
    case 0: return 1;
    case 1: return mix(0.15f, 1, 0.6f * sine(t, 3, 0) + 0.4f * sine(t, 1.3f, 0));    // in waves
    case 2: return mix(0.25f, 1, square(t, 2, 0.5f));                                 // sequential
    case 3: { const float p = phase(t, 8); return p < 0.5f ? mix(0.03f, 1, sinf(TAU * p)) : 0.03f; }  // slo-glo
    case 4: return square(t, 0.3f, 0.4f);                                             // chasing flash
    case 5: return tri(t, 12);                                                        // slow fade
    case 6: return square(t, 1, 0.5f);                                                // twinkle/flash
  }
}

// ---- Morse ("MERRY XMAS"; the ESPHome build has a text entity for it, Zigbee has no text entity) ------------------
#define MORSE_MSG "MERRY XMAS"
static uint8_t s_morse[256];
static size_t s_morse_len;
static const char *morse_code(char c) {
  static const char *L[26] = {".-", "-...", "-.-.", "-..", ".", "..-.", "--.", "....", "..", ".---", "-.-", ".-..", "--",
                              "-.", "---", ".--.", "--.-", ".-.", "...", "-", "..-", "...-", ".--", "-..-", "-.--", "--.."};
  static const char *D[10] = {"-----", ".----", "..---", "...--", "....-", ".....", "-....", "--...", "---..", "----."};
  if (c >= 'a' && c <= 'z') c -= 32;
  if (c >= 'A' && c <= 'Z') return L[c - 'A'];
  if (c >= '0' && c <= '9') return D[c - '0'];
  return NULL;
}
static void morse_push(uint8_t v, int n) { while (n-- > 0 && s_morse_len < sizeof s_morse) s_morse[s_morse_len++] = v; }
static void morse_build(void) {
  if (s_morse_len) return;
  for (const char *c = MORSE_MSG; *c; c++) {
    if (*c == ' ') { morse_push(0, 4); continue; }
    const char *m = morse_code(*c);
    if (!m) continue;
    for (const char *p = m; *p; p++) { morse_push(1, *p == '-' ? 3 : 1); morse_push(0, 1); }
    morse_push(0, 2);
  }
  morse_push(0, 7);
}

// ---- effect table ---------------------------------------------------------------------------------------------------
static const struct { const char *name; uint16_t interval_ms; } FX[FX_COUNT + 1] = {
    {"None", 1000},   // 0: plain brightness (interval unused)
    {"Steady", 1000}, {"Combination", 30}, {"In Waves", 30}, {"Sequential", 30}, {"Slo-Glo", 30},
    {"Chasing Flash", 20}, {"Slow Fade", 30}, {"Twinkle Flash", 20},
    {"Breathe", 30}, {"Wave", 30}, {"Heartbeat", 20}, {"Pulse", 20}, {"Sunrise", 500}, {"Sunset", 500},
    {"Candle", 50}, {"Fireplace", 40}, {"Sparkle", 30}, {"Twinkle", 30}, {"Random Flash", 30}, {"Lightning", 25},
    {"Disco", 20},
    {"Strobe", 10}, {"Double Flash", 10}, {"Morse", 20},
};


const char *fx_name(int idx) { return (idx >= 0 && idx <= FX_COUNT) ? FX[idx].name : "?"; }

void fx_start(fx_state_t *s, int idx) {
  memset(s, 0, sizeof *s);
  s->idx = (idx >= 0 && idx <= FX_COUNT) ? idx : 0;
  s->initial = true;
  s->out = 1;
  s->since = FX[s->idx].interval_ms;   // first frame now
}

static float frame(fx_state_t *s, float speed, bool initial, bool *done) {
  const float t = s->t;
  switch (s->idx) {
    default:
    case 0: case 1: return 1;
    case 2: return classic1(1 + ((int) (t / 8)) % 6, t);
    case 3: return classic1(1, t);
    case 4: return classic1(2, t);
    case 5: return classic1(3, t);
    case 6: return classic1(4, t);
    case 7: return classic1(5, t);
    case 8: return classic1(6, t);
    case 9: return mix(0.05f, 1, sine(t, 5, 0));                                           // Breathe
    case 10: return mix(0.2f, 1, 0.8f * sine(t, 8, 0) + 0.2f * sine(t, 2.3f, 0));          // Wave
    case 11: {                                                                             // Heartbeat
      const float p = phase(t, 1.2f);
      const float b1 = expf(-p * 18), b2 = p >= 0.22f ? 0.6f * expf(-(p - 0.22f) * 14) : 0;
      return mix(0.05f, 1, b1 > b2 ? b1 : b2);
    }
    case 12: return mix(0.05f, 1, expf(-phase(t, 2) * 4));                                 // Pulse
    case 13: return smooth(t / 1800);                                                      // Sunrise: 30 min at 1x
    case 14:                                                                               // Sunset: then off
      if (t >= 1800) *done = true;
      return 1 - smooth(t / 1800);
    case 15:                                                                               // Candle
      if (initial) s->v = s->tv = 1;
      if (rnd() < 0.075f * speed) s->tv = rnd() < 0.1f ? rndr(0.35f, 0.6f) : rndr(0.7f, 1);
      s->v = approach(s->v, s->tv, 0.4f);
      return s->v;
    case 16:                                                                               // Fireplace
      if (initial) s->v = s->tv = 0.7f;
      if (rnd() < 0.12f * speed) s->tv = rndr(0.25f, 1);
      s->v = approach(s->v, s->tv, 0.12f);
      return s->v * rndr(0.9f, 1);
    case 17:                                                                               // Sparkle
      if (initial) s->v = 0.3f;
      if (rnd() < 0.08f * speed) s->v = 1;
      s->v = approach(s->v, 0.3f, 0.2f);
      return s->v;
    case 18:                                                                               // Twinkle
      if (initial) s->v = 1;
      if (rnd() < 0.05f * speed) s->v = rndr(0.1f, 0.5f);
      s->v = approach(s->v, 1, 0.15f);
      return s->v;
    case 19:                                                                               // Random Flash
      if (initial) s->v = 0;
      if (rnd() < 0.04f * speed) s->v = rndr(0.6f, 1);
      s->v = approach(s->v, 0.03f, 0.35f);
      return s->v;
    case 20:                                                                               // Lightning
      if (initial) { s->v = 0; s->next = rndr(1, 4); }
      if (t >= s->next) {
        s->v = rndr(0.6f, 1);
        s->next = t + (rnd() < 0.6f ? rndr(0.06f, 0.2f) : rndr(3, 10));
      }
      s->v = approach(s->v, 0.02f, 0.4f);
      return s->v;
    case 21: {                                                                             // Disco
      if (initial) s->beat = -1;
      const int nb = (int) (t / 0.25f);
      if (nb != s->beat) {
        s->beat = nb;
        if (nb % 16 == 0) s->mode = rnd() < 0.4f ? (rnd() < 0.5f ? 4 : 6) : 0;
        s->v = rnd() < 0.6f ? 1 : rndr(0.2f, 0.6f);
      }
      if (s->mode) return classic1(s->mode, t);
      s->v = approach(s->v, 0, 0.06f);
      return s->v;
    }
    case 22: return square(t, 0.1f, 0.3f);                                                 // Strobe
    case 23: { const float p = phase(t, 1); return pulse(p, 0, 0.08f) + pulse(p, 0.15f, 0.08f); }  // Double Flash
    case 24:                                                                               // Morse, 1 unit = 0.2 s
      morse_build();
      return s_morse_len ? s_morse[((size_t) (t / 0.2f)) % s_morse_len] : 0;
  }
}

float fx_step(fx_state_t *s, uint32_t dt_ms, float speed, bool *done) {
  *done = false;
  if (!(speed > 0)) speed = 1;
  s->since += dt_ms;
  if (s->since < FX[s->idx].interval_ms) return s->out;
  // fx::time(): advance the clock by the real time since the last frame x speed (0 on the first frame)
  if (s->initial) s->t = 0;
  else s->t += s->since / 1000.0f * speed;
  s->since = 0;
  s->out = clampf(frame(s, speed, s->initial, done));
  s->initial = false;
  return s->out;
}

uint32_t fx_interval_ms(int idx) { return (idx >= 0 && idx <= FX_COUNT) ? FX[idx].interval_ms : 1000; }

uint32_t fx_ms_to_next_frame(const fx_state_t *s) {
  const uint32_t iv = FX[s->idx].interval_ms;
  return s->since >= iv ? 0 : iv - s->since;
}
