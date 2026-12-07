// Driver power sequencing and the boost input current budget (no Zephyr; hardware/SPEC.md section 9).
//
// On:  BOOST_EN (load switch Q3) -> 10 ms (it ramps through R25/C17) -> BST_ON (TPS61089 EN) -> 8 ms (soft start)
//      -> nSLEEP -> 1 ms -> PWM.
// Off: PWM inputs low (coast) -> nSLEEP low -> BST_ON low -> BOOST_EN low. Never PWM with nSLEEP low.
// Boards without a boost (diy) only have nSLEEP; v0.3-style boards have one boost enable (BOOST_EN only).
#pragma once
#include <stdbool.h>
#include <stdint.h>

#define SLD_SEQ_LOADSW_MS 10   // load switch soft turn-on
#define SLD_SEQ_BOOST_MS  8    // TPS61089 soft start (VM up)
#define SLD_SEQ_DRV_MS    1    // DRV8833 wake-up

typedef enum { SLD_LINE_BOOST_EN, SLD_LINE_BST_ON, SLD_LINE_NSLEEP, SLD_LINE_PWM } sld_line_t;

typedef struct {
  sld_line_t line;
  bool level;          // SLD_LINE_PWM: true = PWM may run, false = all inputs low
  uint16_t wait_ms;    // wait after this step
} sld_seq_step_t;

// The steps to switch the driver on or off on a board with these lines. Returns the number of steps (<= 4).
int sld_drive_sequence(bool on, bool has_boost_en, bool has_bst_on, sld_seq_step_t out[4]);

// ---- boost input current budget (<= 1.0 A, SPEC AI review P4) -------------------------------------------------------
#define SLD_BUDGET_A      1.0f     // boost input current limit (A)
#define SLD_CHOP_A        0.588f   // DRV8833 combined chop limit (one shared sense node, typical)
#define SLD_BOOST_EFF     0.88f    // TPS61089 efficiency, worst case used for the static bound

// Static (worst-case) scale for the output duties: the strings can at most draw the combined chop current while any
// output conducts, so input = min(1, sum of duties) x SLD_CHOP_A x VM / (Vbat x eff). Returns the factor (<= 1) that
// keeps that under limit_a. vbat <= 0 or NaN: 3.0 V (the cut-off) is assumed.
float sld_budget_static_scale(const float *duty, int n, float vm, float vbat, float limit_a);
// Worst-case boost input current (A) for these duties (the bound above).
float sld_budget_input_a(const float *duty, int n, float vm, float vbat);

// Closed loop on the measured input current (ISNS, sampled every <= 100 ms while lit): above the limit the scale
// drops at once to what fits (with 5 % margin); below 90 % of it the scale recovers by 5 % per sample.
typedef struct {
  float scale;   // 0..1
} sld_budget_t;
void sld_budget_init(sld_budget_t *b);
float sld_budget_update(sld_budget_t *b, float measured_a, float limit_a);
