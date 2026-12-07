// Light maths shared by the firmware and the unit tests (no Zephyr / ZBOSS): on/off fades, the per-output duty cap for
// the string type, gamma, and the identify / join flash timing. Port of the light task maths in
// firmware/zigbee/main/main.c (same numbers).
#pragma once
#include <stdbool.h>
#include <stdint.h>

#define SLD_GAMMA      2.8f    // same as the ESPHome build (gamma_correct: 2.8)
// String types (PCB). The caps were derived on v0.3, where each DRV8833 output chopped at ~294 mA
// (hardware/v0.3/sim/SIM.md sections 4-5); v0.4 has one 588 mA trip shared by both outputs (hardware/sim/SIM.md 2),
// so the CR2032 cap below is to be re-checked on v0.4 hardware (hardware/TEST-PLAN.md stage 11). The
// cap is the duty that brings the average current back to the string's stock current on its own battery, on the
// string's design rail (VM: the boost, 4.71 V, or 6.3 V with the PCB's light-voltage DIP switch):
//   4 = 4xAA string (built-in resistor): 100 % on 6.3 V (4 fresh cells = 6.28 V). Design rail 6.3 V.
//   3 = 3xAA string (built-in resistor): 100 % = stock brightness on 4.71 V (3 fresh cells).
//   2 = resistorless 2xAA string: ~103 mA stock at 3.0 V -> 143 mA average at 100 % on the PCB: cap 0.72.
//   1 = resistorless CR2032 "micro" string (20 LEDs in parallel on copper wire): a fresh coin cell's ~15-20 ohm internal
//       resistance holds it at ~65 mA (~3.2 mA per LED at ~2.9 V). Without that resistance the 4.71 V rail drives
//       it to v0.3's 294 mA chopper limit, so 65 / 294 = 0.22 keeps the average at stock (peaks stay at the limit,
//       ~15 mA per LED, inside a micro LED's 20 mA rating).
#define SLD_CAP_2XAA   0.72f
#define SLD_CAP_COIN   0.22f
#define SLD_CELLS_COIN 1       // "cells" value of the coin-cell micro string profile
#define SLD_CELLS_MAX  4       // 4 = 4xAA

// Light voltage (VM), set by the PCB's DIP switch and read on a GPIO
typedef enum { SLD_RAIL_4V7 = 0, SLD_RAIL_6V3 = 1 } sld_rail_t;
#define SLD_RAIL_4V7_V 4.69f   // TPS61089 set points (hardware/SPEC.md: 4.69 V / 6.27 V)
#define SLD_RAIL_6V3_V 6.27f
// Forward voltage of a string's LEDs (warm white, parallel): the part of VM the resistor / wire does not see
#define SLD_LED_VF     2.9f

// String type vs rail: OK, the rail is higher than the string's design (capped further), or lower (the string is
// dimmer than stock; no cap can fix that, flip the switch).
typedef enum { SLD_MATCH_OK = 0, SLD_MATCH_OVER = 1, SLD_MATCH_UNDER = 2 } sld_match_t;

float sld_rail_volts(sld_rail_t rail);
sld_rail_t sld_type_rail(uint8_t cells);               // the rail a string type is designed for
sld_match_t sld_type_match(uint8_t cells, sld_rail_t rail);
// Duty cap of a string type on a rail. On its design rail: the table above. On a higher rail the cap shrinks by the
// headroom ratio (design - Vf) / (rail - Vf), i.e. the same average current through the string's resistance, so a
// mismatch never runs a string harder than stock (3xAA on 6.3 V: 1.81 / 3.40 = 0.53). On a lower rail: unchanged.
float sld_type_cap(uint8_t cells, sld_rail_t rail);
#define SLD_FLASH_COUNT 3      // identify / joined: 3 flashes
#define SLD_FLASH_HALF_MS 250  // 250 ms on / 250 ms off

// Duty cap of one output: the string type on the current rail (cells: 1 = CR2032 micro string, 2 = 2xAA, 3 = 3xAA,
// 4 = 4xAA; only on boards with string types) times the board's max H-bridge duty (max_pct, 10..100).
float sld_out_cap_rail(uint8_t cells, sld_rail_t rail, bool has_string_types, int max_pct);
static inline float sld_out_cap(uint8_t cells, bool has_string_types, int max_pct) {
  return sld_out_cap_rail(cells, SLD_RAIL_4V7, has_string_types, max_pct);
}

// Write value for the "String cells" Analog Output: rounded to 1..4 (1 coin cell, 2, 3, 4 = 4xAA).
uint8_t sld_cells_from_ao(float in);

// One fade step: gain moves towards 1 (on) or 0 (off) linearly over fade_ms (<= 0 = instant).
float sld_fade_step(float gain, bool on, uint32_t dt_ms, int32_t fade_ms);

// ZCL CurrentLevel (0..254, 0 treated as 1) -> 0..1.
float sld_level01(uint8_t zcl_level);

// Final PWM duty 0..1 of one output: (fade gain x level x effect level)^gamma x string cap x battery cap; 0 while the
// board's power switch is off.
float sld_duty(float gain, float level01, float fx, float cap, float bat_cap, bool switch_on);

// Identify / join flash: is the string lit elapsed_ms after the start, and is the flash run over?
bool sld_flash_lit(uint32_t elapsed_ms);
bool sld_flash_done(uint32_t elapsed_ms);
