// Light maths shared by the firmware and the unit tests (no Zephyr / ZBOSS): on/off fades, the per-output duty cap for
// the string type, gamma, and the identify / join flash timing. Port of the light task maths in
// firmware/zigbee/main/main.c (same numbers).
#pragma once
#include <stdbool.h>
#include <stdint.h>

#define SLD_GAMMA      2.8f    // same as the ESPHome build (gamma_correct: 2.8)
// String types (PCB, VM = the fixed 4.71 V boost; the DRV8833 chops at its ISEN limit, ~294 mA per output,
// hardware/sim/SIM.md sections 4-5). The cap is the duty that brings the average current back to the string's stock
// current on its own battery:
//   3 = 3xAA string (built-in resistor): 100 % = stock brightness.
//   2 = resistorless 2xAA string: ~103 mA stock at 3.0 V -> 143 mA average at 100 % on the PCB: cap 0.72.
//   1 = resistorless CR2032 "micro" string (20 LEDs in parallel on copper wire): a fresh coin cell's ~15-20 ohm internal
//       resistance holds it at ~65 mA (~3.2 mA per LED at ~2.9 V). Without that resistance the 4.71 V rail drives
//       it to the 294 mA chopper limit, so 65 / 294 = 0.22 keeps the average at stock (peaks stay at the limit,
//       ~15 mA per LED, inside a micro LED's 20 mA rating).
#define SLD_CAP_2XAA   0.72f
#define SLD_CAP_COIN   0.22f
#define SLD_CELLS_COIN 1       // "cells" value of the coin-cell micro string profile
#define SLD_FLASH_COUNT 3      // identify / joined: 3 flashes
#define SLD_FLASH_HALF_MS 250  // 250 ms on / 250 ms off

// Duty cap of one output: the string type (cells: 1 = CR2032 micro string, 2 = 2xAA, 3 = 3xAA; only on boards with
// string types) times the board's max H-bridge duty (max_pct, 10..100).
float sld_out_cap(uint8_t cells, bool has_string_types, int max_pct);

// Write value for the "String cells" Analog Output: < 1.5 -> 1 (coin cell), < 2.5 -> 2, else 3.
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
