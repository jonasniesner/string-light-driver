// Light supply of the hardware-fresh board (no Zephyr; hardware-fresh/ sheets B1, B2, C and
// reference/fresh-design-schematics/index.html "Firmware rules"): TPS2116 input switch (PWR_EN = D2, SRC_BAT = D8),
// TPS63070 buck-boost to VM with a firmware trim on FB (D7 PWM, R9 + R10 into FB) and a range pin (VSEL = D1), VM
// read back on VM_SENSE (D0), per-bridge string current on IMON_A / IMON_B (D9 / D10).
//
// Trim direction: D7 injects into FB, so a HIGHER D7 level gives a LOWER VM. The firmware drives D7 with an inverted
// PWM whose idle level is high: a stopped PWM, a zero pulse or a reset (D7 floats, VSEL and PWR_EN pulled low) all
// end at the bottom of the range, never at the top (PR #1 review M1). Truth table (nominal, VDD 3.3 V):
//
//   D7                      VSEL low (R18 default)     VSEL high
//   high, 100 % (idle)      0 V (below the floor:      2.75 V
//                           U1 stops switching)
//   floating (reset)        2.51 V                     5.93 V   (reset also pulls VSEL low: 2.51 V, and PWR_EN low)
//   low, 0 %                3.53 V (ceiling)           6.94 V (ceiling; 7.3 V worst case with PFM + 1 % parts)
//
// The firmware only drives D7 low (0 %) while PWR_EN is low (VM off), to save the ~6 uA the FB network draws from a
// high D7.
#pragma once
#include <stdbool.h>
#include <stdint.h>

#include "sld/drive.h"
#include "sld/route.h"

// ---- hardware constants (hardware-fresh/gen_sch.py, sheets B2 and C) ---------------------------------------------
#define SLD_FB_VREF     0.8f       // TPS63070 VREF
#define SLD_FB_R7       470e3f     // VM -> FB
#define SLD_FB_R8       220e3f     // FB -> GND
#define SLD_FB_R11      110e3f     // FB -> FB2 (in parallel with R8 while VSEL is high)
#define SLD_FB_RTRIM    370e3f     // R9 270k + R10 100k, D7 -> FB
#define SLD_VM_SENSE_K  (5.6f / 27.6f)   // R13 / (R12 + R13)
#define SLD_IMON_OHM    0.33f      // R16 / R20 (IMON = RC-filtered sense voltage: the bridge's average current)
#define SLD_VM_FLOOR    2.8f       // DRV8833 UVLO is 2.6 V max: never set VM lower
#define SLD_VM_UVLO     2.6f
#define SLD_VDD_V       3.3f       // D7 high level (nPM1300 BUCK2), nominal

// ---- string types (one for the board, cells 1..4 as on v0.4) -----------------------------------------------------
// With a firmware-set VM the string type picks the light voltage instead of a duty cap:
//   4 = 4xAA (resistor):          6.27 V, VSEL high (4 fresh AA)
//   3 = 3xAA (resistor):          4.69 V, VSEL high (3 fresh AA; 5 V USB lights also run here, a little dim)
//   2 = 2xAA without a resistor:  constant current, 110 mA peak (stock ~103 mA on 2 fresh AA), VM 2.8..3.4 V, VSEL low
//   1 = CR2032 micro string:      constant current, 65 mA peak (stock, the coin cell's resistance), VM 2.8..3.3 V,
//                                 VSEL low
// "Peak" = the current while the bridge conducts (IMON average / conduction fraction); the PWM duty dims below it.
typedef struct {
  bool vsel_high;
  bool cc;          // constant current: VM regulated on the measured peak current
  float vm;         // voltage mode: the set point; CC: the most VM may go to (V)
  float i_peak;     // CC: target peak current per bridge (A)
} sld_type_supply_t;

sld_type_supply_t sld_type_supply(uint8_t cells);

// ---- trim (FB network) -------------------------------------------------------------------------------------------
// VM for a D7 average high fraction d (0..1) and D7 high level vdd. VM = VREF (1 + R7 / Rlow) + R7 (VREF - d vdd) /
// RTRIM, Rlow = R8 (VSEL low) or R8 || R11 (VSEL high). May be <= 0: U1 then does not switch.
float sld_trim_vm(float d, bool vsel_high, float vdd);
// The D7 high fraction for a VM (the inverse), clamped to 0..1.
float sld_trim_duty(float vm, bool vsel_high, float vdd);
// Range ceiling (D7 at 0 %), nominal.
float sld_vm_ceiling(bool vsel_high);

// ADC readings: VM from the VM_SENSE pin voltage, a bridge's average current from its IMON pin voltage. NaN in, NaN out;
// negative readings (offset) give 0 A.
float sld_vm_from_sense_mv(float mv);
float sld_imon_amps_mv(float mv);

// Conduction fraction of bridge A and B for the output duties on a wiring: how much of each PWM period current can
// flow through that bridge's sense resistor (2-wire: the output's own duty; 3-wire: the set duties, the common pin's
// bridge carries both). Used to turn IMON (an average) into a peak current.
void sld_bridge_frac(const float duty[2], sld_wiring_t wiring, float frac[2]);

// ---- power limits ------------------------------------------------------------------------------------------------
#define SLD_LOWPOWER_W      1.3f    // low power: U1 runs from the XIAO's 3V3_OUT (TPS628438, 0.6 A, ~0.45 A sustained)
#define SLD_CELL_MAX_A      1.5f    // high power: cell current through J3 / Q1 / Q3 / F1 (F1 holds ~1.5 A warm)
#define SLD_CELL_PATH_OHM   0.10f   // BAT_P (where the nPM1300 measures) -> VIN_BB: TPS2116 + copper
#define SLD_VIN_MIN_V       3.0f    // keep VIN_BB above this under load (U1 EN falls at 2.56..2.79 V)
#define SLD_BB_EFF          0.85f   // TPS63070 + mux, worst case for the budget and the gauge estimate
#define SLD_BRIDGE_MAX_A    0.30f   // average current per bridge (the DRV8833 trip, 485..727 mA, is the backstop)

// Output power (W) the supply may deliver. Low power: SLD_LOWPOWER_W. High power: the cell current limit, the lower of
// SLD_CELL_MAX_A and what keeps VIN_BB >= SLD_VIN_MIN_V at this cell voltage (PR #1 review M2: the loaded cell sags,
// and a constant-power load would run away), times the efficiency. vbat NaN or <= 0: 3.3 V. derate 0..1 scales it
// (after an under-voltage trip, or the brown-out back-off).
float sld_supply_cap_w(bool high_power, float vbat, float derate);
// Cell current (A) for an output power in high power mode (for the fuel gauge: the nPM1300 does not see it).
float sld_supply_cell_a(float p_out_w, float vbat);

// ---- start plan --------------------------------------------------------------------------------------------------
#define SLD_COLD_MS         8000    // VIN_BB must have bled below 1 V before the cell is switched in (R5 + R6, tau ~3 s)
#define SLD_CELL_START_V    3.40f   // no cell start below this (cell voltage from the nPM1300)
#define SLD_HIGH_POWER_V    3.50f   // stay on the cell (high power) only above this

#define SLD_LOW_CELL_RETRY_MS 30000  // a low or unknown cell: look again this often

typedef enum {
  SLD_START_GO = 0,
  SLD_START_WAIT_COLD,   // on battery, VIN_BB not bled down yet: wait (never a warm start through 3V3_OUT, M3)
  SLD_START_LOW_CELL,    // on battery, cell under SLD_CELL_START_V or unknown: no start at all
} sld_start_status_t;

typedef struct {
  sld_start_status_t status;
  uint32_t wait_ms;  // not GO: when to look again
  bool cell_start;   // start U1 from the cell (D8, then D2): the default, avoids the ~1 A soft start on 3V3_OUT (M3)
  bool high_power;   // stay on the cell after the start; else hand over to 3V3_OUT once VM is up
} sld_start_plan_t;

// How to start for this string type. On USB: from 3V3_OUT (low power; USB carries the load). On battery: only from
// the cell, cold (VIN_BB off for >= SLD_COLD_MS, else wait) and with the cell at >= SLD_CELL_START_V (else no start);
// stay on the cell for the 4.7 / 6.3 V types with the cell >= SLD_HIGH_POWER_V and no back-off (no_high_power), else
// hand over to 3V3_OUT once VM is up.
sld_start_plan_t sld_supply_plan(uint8_t cells, bool vbus, float vbat, uint32_t off_ms, bool no_high_power);

// ---- run-time control (called every SLD_SUPPLY_PERIOD_MS while VM is up) -------------------------------------------
#define SLD_SUPPLY_PERIOD_MS 20     // >= 50 Hz (firmware rules)
#define SLD_OV_MARGIN_V      0.40f  // trip when VM is this far above what was asked recently ...
#define SLD_OV_SAMPLES       3      // ... for this many samples in a row
#define SLD_OV_DECAY_VPS     1.0f   // how fast "recently asked" follows a lower set point down (V/s); VM bleeds slower
#define SLD_UV_MS            100    // VM below the UVLO this long while running = U1 dropped out
#define SLD_CC_MIN_FRAC      0.10f  // below this conduction fraction the peak estimate is too noisy: hold VM
#define SLD_OPEN_A           0.003f // less than this with the bridge conducting = nothing connected
#define SLD_OPEN_PROBE_VPS   0.05f  // CC: VM rise rate while no current flows (never ramp to the top looking for it)
#define SLD_OPEN_HOLD_MS     30000  // open load: back to the floor for this long, then probe again
#define SLD_OPEN_MIN_FRAC    0.30f  // open load is only declared with a bridge conducting at least this much
#define SLD_OPEN_TIME_MS     5000   // CC: at the type's top this long without current = open load
#define SLD_VM_RAMP_VPS      10.0f  // voltage types: the set point rises from the floor at this rate after a start
#define SLD_START_RAMP_MS    300    // output duty ramp after every start (inrush on 3V3_OUT / the cell)
#define SLD_NAN_SAMPLES      5      // VM unreadable this many samples in a row: switch off
#define SLD_CC_HINT_BACK_V   0.10f  // CC: restart this far under the last regulated VM (LED Vf moves with temperature)

typedef enum {
  SLD_SUP_RUN = 0,
  SLD_SUP_OVERVOLT,     // VM above what was asked: lights off at once (D2 low), back-off
  SLD_SUP_UNDERVOLT,    // VM under the DRV8833 UVLO while running: U1 dropped out (low cell / 3V3_OUT sag)
  SLD_SUP_SENSE,        // VM_SENSE unreadable: no over-voltage protection, switch off
} sld_sup_event_t;

typedef struct {
  float vm;             // measured VM (V), NaN = no reading
  float i[2];           // bridge A / B average current (A)
  float duty[2];        // output duties as driven (after every cap and scale)
  sld_wiring_t wiring;
  float vbat;           // cell voltage (V), NaN = unknown
  bool vbus;            // USB-C power present
  float vdd;            // D7 high level (V); <= 0 = SLD_VDD_V
  uint32_t dt_ms;
} sld_supply_in_t;

typedef struct {
  float trim_d;         // D7 high fraction to drive
  sld_sup_event_t ev;
  bool handover;        // switch to 3V3_OUT now (SRC_BAT low only): USB came back while on the cell and the load is
                        // already down to the low-power cap
  float scale[2];       // duty scale for output A / B (power cap and per-bridge current limit)
  float p_out_w;        // measured output power (VM x total IMON)
  float cell_a;         // estimated cell current in high power mode, else 0
} sld_supply_out_t;

typedef struct {
  sld_type_supply_t t;
  uint8_t cells;
  bool high_power;
  float derate;         // power cap factor
  float vm_set;         // set point (V)
  float corr;           // integral correction of the feed-forward (V), +-SLD_CORR_MAX_V
  float ov_ref;         // highest recent set point (decays at SLD_OV_DECAY_VPS)
  int ov_count;
  uint32_t uv_ms;
  bool open_load;
  uint32_t open_ms;     // CC: time at the top without current; open load: time held at the floor
  float cc_good;        // CC: the last set point that met the target (NaN = none yet), the next start's hint
  bool hint_applied;    // the hint is used once, on the first step after a start
  bool handover_pending;   // USB came back in high power: the low-power cap applies, SRC_BAT drops once under it
  float ramp;           // start duty ramp 0..1
  uint8_t nan_count;
  sld_budget_t power;   // output power loop
  sld_budget_t bridge[2];   // per-bridge average current loops
} sld_supply_t;

#define SLD_CORR_MAX_V 0.25f

#define SLD_VM_START_HIGH 3.20f   // VSEL high: start set point (the range's bottom, 2.75 V, plus the tolerance stack)
#define SLD_VM_ARM        2.70f   // VM above this (> DRV8833 UVLO, 2.6 V max) + 1 ms: nFAULT is armed
#define SLD_VM_OFF_V      1.00f   // VSEL may change only with VM under this (VIN_BB and VM bled)
// Start set point: the floor, or SLD_VM_START_HIGH in the high range. VM_SENSE must be at or under it before D2.
float sld_supply_start_vm(const sld_type_supply_t *t);
// Start state for a string type: the set point begins at the floor (voltage types then ramp to their voltage at
// SLD_VM_RAMP_VPS); a CC type starts SLD_CC_HINT_BACK_V under cc_hint (its last regulated VM, NaN = none) once running.
void sld_supply_init(sld_supply_t *s, uint8_t cells, bool high_power, float derate, float cc_hint);
// The trim for the first start (VM before any reading): what sld_supply_init chose.
float sld_supply_start_trim(const sld_supply_t *s, float vdd);
// One control step.
void sld_supply_step(sld_supply_t *s, const sld_supply_in_t *in, sld_supply_out_t *out);

// ---- brown-out / watchdog back-off --------------------------------------------------------------------------------
// A boot after a run that ended with VM up (brown-out, watchdog or crash: the "lit" flag in settings was still set)
// raises the level; SLD_BACKOFF_CLEAR_MS of running without such a reset (lit time, summed) clears it. Level >= 1: no high power and half the power
// cap; level >= SLD_BACKOFF_HOLD_LEVEL: lights refused for SLD_BACKOFF_HOLD_MS after boot.
#define SLD_BACKOFF_MAX         5
#define SLD_BACKOFF_HOLD_LEVEL  3
#define SLD_BACKOFF_HOLD_MS     (10 * 60 * 1000)
#define SLD_BACKOFF_CLEAR_MS    (5 * 60 * 1000)
int sld_backoff_boot(int level, bool ended_lit);
float sld_backoff_derate(int level);
bool sld_backoff_no_high_power(int level);
uint32_t sld_backoff_hold_ms(int level, int64_t uptime_ms);
