// String wiring (PCB): how two output duties map onto the DRV8833's four inputs AIN1 AIN2 BIN1 BIN2 (no Zephyr).
// Port of board_drive() in firmware/zigbee/main/board.c. hardware/DESIGN.md explains the 3-wire cases.
#pragma once
#include <stdbool.h>

typedef enum {
  SLD_WIRING_TWO_2WIRE = 0,   // string 1 on A1/A2, string 2 on B1/B2 (+ on A1 / B1)
  SLD_WIRING_3WIRE_CA = 1,    // one 3-wire string, common + : COM = A1, set 1 = B1, set 2 = B2 (independent)
  SLD_WIRING_3WIRE_CC = 2,    // one 3-wire string, common - : COM = A1, set 1 = B1, set 2 = B2 (time-sliced, <= 50 %)
  SLD_WIRING_COUNT
} sld_wiring_t;

enum { SLD_CH_AIN1, SLD_CH_AIN2, SLD_CH_BIN1, SLD_CH_BIN2, SLD_CH_COUNT };

// One PWM channel: high for `duty` of each period, at the start of the period (at_end false) or at its end (true; the
// nRF PWM does this with an inverted-polarity channel, which is how common-cathode time-slicing is done).
typedef struct {
  float duty;
  bool at_end;
} sld_pwm_ch_t;

// duty[0] = output A (string A / set 1), duty[1] = output B (string B / set 2), both 0..1.
void sld_route(const float duty[2], sld_wiring_t wiring, sld_pwm_ch_t out[SLD_CH_COUNT]);
