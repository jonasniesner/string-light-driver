// String-light effects (per one-direction string or LED set): a C port of firmware/esphome/string-lights/fx.h + the effect
// list in firmware/esphome/string-lights-single.yaml. Same order, same maths. Index 0 = no effect (plain level).
// Hardware independent (no Zephyr / ZBOSS): unit-tested on native_sim (tests/unit).
#pragma once
#include <stdbool.h>
#include <stdint.h>

#define FX_COUNT 24   // effects 1..FX_COUNT; 0 = none

// Effect name (index 0..FX_COUNT), for logs.
const char *fx_name(int idx);

// One running effect (one per output: the PCB build runs an effect on each string).
typedef struct {
  int idx;
  bool initial;
  uint32_t since;   // ms since the last frame
  float t;          // effect clock, seconds x speed
  float out;        // last level
  float v, tv, next;
  int beat, mode;
} fx_state_t;

// Start (or restart) effect idx on s: resets its clock and state.
void fx_start(fx_state_t *s, int idx);

// Advance the running effect by dt_ms of wall time at the given speed (0.25..4). Returns the string level 0..1
// (the light's brightness then scales it). Effects run at their own frame interval; between frames the last value
// is returned. *done is set true when an effect has finished and wants the light off (Sunset).
float fx_step(fx_state_t *s, uint32_t dt_ms, float speed, bool *done);

// Frame interval of effect idx (ms) and the time until s renders its next frame (0 = due now). The light thread
// sleeps this long between frames, so the CPU idles between effect ticks.
uint32_t fx_interval_ms(int idx);
uint32_t fx_ms_to_next_frame(const fx_state_t *s);

// Random source (returns 32 random bits). NULL = the built-in xorshift32, seeded with fx_seed().
void fx_set_rng(uint32_t (*rng)(void));
void fx_seed(uint32_t seed);
