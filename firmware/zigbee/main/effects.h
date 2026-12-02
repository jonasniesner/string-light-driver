// Fairy-light effects (single, one-direction string): a C port of firmware/esphome/fairy-lights/fx.h + the effect
// list in firmware/esphome/fairy-lights-single.yaml. Same order, same maths. Index 0 = no effect (plain level).
#pragma once
#include <stdbool.h>
#include <stdint.h>

#define FX_COUNT 24   // effects 1..FX_COUNT; 0 = none

// Effect name (index 0..FX_COUNT), for logs.
const char *fx_name(int idx);

// Start (or restart) effect idx: resets its clock and state.
void fx_start(int idx);

// Advance the running effect by dt_ms of wall time at the given speed (0.25..4). Returns the string level 0..1
// (the light's brightness then scales it). Effects run at their own frame interval; between frames the last value
// is returned. *done is set true when an effect has finished and wants the light off (Sunset).
float fx_step(uint32_t dt_ms, float speed, bool *done);
