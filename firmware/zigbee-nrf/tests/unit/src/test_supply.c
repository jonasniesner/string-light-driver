// hardware-fresh light supply logic (lib/src/supply.c): trim maths and its fail direction, string-type set points,
// power caps, the start plan, the control step (trips, scales, constant current, open load) and the back-off.
#include <math.h>
#include <zephyr/ztest.h>

#include "sld/protect.h"
#include "sld/supply.h"

#define NEAR(a, b, tol, ...) zassert_true(fabsf((a) - (b)) <= (tol), __VA_ARGS__)

// The truth table in supply.h: D7 high (100 %, the PWM's idle level) is the BOTTOM of each range (review M1).
ZTEST(supply, test_trim_truth_table) {
  NEAR(sld_trim_vm(0, false, 3.3f), 3.525f, 0.01f, "VSEL low, D7 0 %%: ceiling");
  NEAR(sld_trim_vm(0, true, 3.3f), 6.943f, 0.01f, "VSEL high, D7 0 %%: ceiling");
  NEAR(sld_trim_vm(1, true, 3.3f), 2.75f, 0.02f, "VSEL high, D7 100 %%");
  zassert_true(sld_trim_vm(1, false, 3.3f) < 0.5f, "VSEL low, D7 100 %%: U1 does not switch");
  // floating D7 (reset): the FB network alone, VREF x (1 + R7 / Rlow); same as D7 at VREF
  NEAR(sld_trim_vm(SLD_FB_VREF / 3.3f, false, 3.3f), 2.509f, 0.01f, "VSEL low floating");
  NEAR(sld_trim_vm(SLD_FB_VREF / 3.3f, true, 3.3f), 5.927f, 0.01f, "VSEL high floating");
  NEAR(sld_vm_ceiling(false), 3.525f, 0.01f);
  NEAR(sld_vm_ceiling(true), 6.943f, 0.01f);
  // more D7 high = less VM, everywhere
  for (float d = 0; d < 1; d += 0.05f) {
    zassert_true(sld_trim_vm(d + 0.05f, true, 3.3f) < sld_trim_vm(d, true, 3.3f));
    zassert_true(sld_trim_vm(d + 0.05f, false, 3.3f) < sld_trim_vm(d, false, 3.3f));
  }
}

ZTEST(supply, test_trim_inverse) {
  for (float v = 2.8f; v <= 6.9f; v += 0.1f) NEAR(sld_trim_vm(sld_trim_duty(v, true, 3.3f), true, 3.3f), v, 0.001f, "%f", (double) v);
  for (float v = 2.8f; v <= 3.5f; v += 0.05f)
    NEAR(sld_trim_vm(sld_trim_duty(v, false, 3.3f), false, 3.3f), v, 0.001f, "%f", (double) v);
  // the floor in the low range is D7 ~17 % (sheet B2)
  NEAR(sld_trim_duty(2.8f, false, 3.3f), 0.173f, 0.005f);
  // out of range: clamped; unknown: the safe (lowest) end
  zassert_equal(sld_trim_duty(9, true, 3.3f), 0.0f);
  zassert_equal(sld_trim_duty(1, true, 3.3f), 1.0f);
  zassert_equal(sld_trim_duty(NAN, true, 3.3f), 1.0f);
  // VDD lower than nominal: more duty for the same VM
  zassert_true(sld_trim_duty(4.69f, true, 3.1f) > sld_trim_duty(4.69f, true, 3.3f));
}

ZTEST(supply, test_types) {
  sld_type_supply_t t = sld_type_supply(4);
  zassert_true(t.vsel_high && !t.cc);
  NEAR(t.vm, 6.27f, 0.001f);
  t = sld_type_supply(3);
  zassert_true(t.vsel_high && !t.cc);
  NEAR(t.vm, 4.69f, 0.001f);
  for (uint8_t c = 1; c <= 2; c++) {
    t = sld_type_supply(c);
    zassert_true(!t.vsel_high && t.cc, "type %u: constant current in the low range", c);
    zassert_true(t.vm < sld_vm_ceiling(false) - 0.1f, "type %u: max VM below the low-range ceiling", c);
    zassert_true(t.i_peak > 0 && t.i_peak < SLD_BRIDGE_MAX_A);
  }
  // every set point is inside its range, with room for the +-0.25 V correction under the ceiling
  for (uint8_t c = 1; c <= 4; c++) {
    t = sld_type_supply(c);
    zassert_true(t.vm >= SLD_VM_FLOOR && t.vm + SLD_CORR_MAX_V < sld_vm_ceiling(t.vsel_high) + 0.2f, "type %u", c);
  }
  zassert_true(sld_type_supply(0).vsel_high && sld_type_supply(9).vsel_high, "unknown -> 3xAA");
}

ZTEST(supply, test_adc_scaling) {
  NEAR(sld_vm_from_sense_mv(1000 * 6.27f * SLD_VM_SENSE_K), 6.27f, 0.001f);
  NEAR(sld_imon_amps_mv(99), 0.3f, 0.001f, "99 mV at 300 mA (sheet C)");
  zassert_equal(sld_imon_amps_mv(-3), 0.0f);
  zassert_true(isnan(sld_vm_from_sense_mv(NAN)));
}

ZTEST(supply, test_bridge_frac) {
  const float d[2] = {0.4f, 0.3f};
  float f[2];
  sld_bridge_frac(d, SLD_WIRING_TWO_2WIRE, f);
  NEAR(f[0], 0.4f, 1e-6f);
  NEAR(f[1], 0.3f, 1e-6f);
  sld_bridge_frac(d, SLD_WIRING_3WIRE_CA, f);
  NEAR(f[0], 0, 1e-6f);
  NEAR(f[1], 0.7f, 1e-6f);
  sld_bridge_frac(d, SLD_WIRING_3WIRE_CC, f);
  NEAR(f[0], 0.35f, 1e-6f);
  NEAR(f[1], 0, 1e-6f);
}

ZTEST(supply, test_power_caps) {
  NEAR(sld_supply_cap_w(false, 4.0f, 1), SLD_LOWPOWER_W, 1e-6f);
  NEAR(sld_supply_cap_w(false, 4.0f, 0.5f), SLD_LOWPOWER_W / 2, 1e-6f);
  // high power, full cell: the 1.5 A cell limit
  NEAR(sld_supply_cap_w(true, 4.0f, 1), (4.0f - 1.5f * SLD_CELL_PATH_OHM) * 1.5f * SLD_BB_EFF, 0.01f);
  // the cap falls with the cell voltage and is gone at SLD_VIN_MIN_V (review M2)
  float prev = 1e9f;
  for (float v = 4.2f; v >= 2.95f; v -= 0.05f) {
    const float c = sld_supply_cap_w(true, v, 1);
    zassert_true(c <= prev + 1e-6f, "monotonic at %f", (double) v);
    prev = c;
  }
  zassert_true(sld_supply_cap_w(true, 3.0f, 1) < 0.01f);
  zassert_true(sld_supply_cap_w(true, 3.1f, 1) < sld_supply_cap_w(true, 3.3f, 1));
  // unknown cell: 3.3 V assumed
  NEAR(sld_supply_cap_w(true, NAN, 1), sld_supply_cap_w(true, 3.3f, 1), 1e-6f);
  // gauge estimate
  NEAR(sld_supply_cell_a(3.4f, 4.0f), 1.0f, 0.001f);
  zassert_equal(sld_supply_cell_a(0, 4.0f), 0.0f);
}

ZTEST(supply, test_start_plan) {
  sld_start_plan_t p = sld_supply_plan(4, false, 3.9f, 60000, false);
  zassert_true(p.status == SLD_START_GO && p.cell_start && p.high_power, "4xAA, healthy cell, cold: stays on the cell");
  p = sld_supply_plan(3, false, 3.45f, 60000, false);
  zassert_true(p.cell_start && !p.high_power, "3.45 V: cell start, then 3V3_OUT");
  p = sld_supply_plan(1, false, 4.1f, 60000, false);
  zassert_true(p.cell_start && !p.high_power, "constant-current types hand over to 3V3_OUT");
  p = sld_supply_plan(4, true, 3.9f, 0, false);
  zassert_true(p.status == SLD_START_GO && !p.cell_start && !p.high_power, "USB present: 3V3_OUT, warm is fine");
  p = sld_supply_plan(4, false, 3.9f, SLD_COLD_MS - 1000, false);
  zassert_true(p.status == SLD_START_WAIT_COLD && p.wait_ms == 1000, "VIN_BB not bled: wait, never 3V3_OUT (M3)");
  p = sld_supply_plan(4, false, 3.35f, 60000, false);
  zassert_true(p.status == SLD_START_LOW_CELL && p.wait_ms > 0, "low cell: no start at all");
  p = sld_supply_plan(4, false, NAN, 60000, false);
  zassert_equal(p.status, SLD_START_LOW_CELL, "unknown cell");
  p = sld_supply_plan(4, false, 3.9f, 60000, true);
  zassert_true(p.status == SLD_START_GO && p.cell_start && !p.high_power, "back-off: still a cell start, no high power");
}

ZTEST(supply, test_start_set_point) {
  // every start begins at the bottom: VM_SENSE is checked against this before D2 (stale charge, review)
  sld_supply_t s;
  for (uint8_t c = 1; c <= 4; c++) {
    sld_supply_init(&s, c, false, 1, NAN);
    zassert_true(s.vm_set == sld_supply_start_vm(&s.t) && s.vm_set <= SLD_VM_START_HIGH, "type %u", c);
    zassert_true(sld_trim_vm(sld_supply_start_trim(&s, 0), s.t.vsel_high, 3.3f) >= SLD_VM_ARM / 0.95f - 0.05f);
  }
}

static sld_supply_in_t in_lit(float vm, float ia, float ib) {
  return (sld_supply_in_t) {.vm = vm, .i = {ia, ib}, .duty = {1, 1}, .wiring = SLD_WIRING_TWO_2WIRE, .vbat = 3.9f,
                            .vbus = false, .vdd = 3.3f, .dt_ms = SLD_SUPPLY_PERIOD_MS};
}

// run a voltage type through its start ramp with VM following the set point, no load
static void settle(sld_supply_t *s) {
  sld_supply_out_t o;
  for (int i = 0; i < 100; i++) {
    sld_supply_in_t in = in_lit(s->vm_set, 0, 0);
    sld_supply_step(s, &in, &o);
    zassert_equal(o.ev, SLD_SUP_RUN, "ramp step %d", i);
  }
  zassert_true(s->t.cc || s->vm_set == s->t.vm);
  zassert_equal(s->ramp, 1.0f);
}

ZTEST(supply, test_voltage_ramp_and_duty_ramp) {
  sld_supply_t s;
  sld_supply_out_t o;
  sld_supply_init(&s, 4, true, 1, NAN);
  sld_supply_in_t in = in_lit(SLD_VM_START_HIGH, 0, 0);
  sld_supply_step(&s, &in, &o);
  zassert_true(o.scale[0] < 0.1f, "outputs start dark after every start");
  zassert_true(s.vm_set < SLD_VM_START_HIGH + 0.3f, "VM ramps from the bottom");
  settle(&s);
  in = in_lit(6.27f, 0, 0);
  sld_supply_step(&s, &in, &o);
  zassert_equal(o.scale[0], 1.0f);
}

ZTEST(supply, test_overvoltage_trip) {
  sld_supply_t s;
  sld_supply_out_t o;
  sld_supply_init(&s, 3, false, 1, NAN);   // 4.69 V
  sld_supply_in_t in = in_lit(4.69f + SLD_OV_MARGIN_V + 0.05f, 0.1f, 0.1f);
  for (int i = 0; i < SLD_OV_SAMPLES - 1; i++) {
    sld_supply_step(&s, &in, &o);
    zassert_equal(o.ev, SLD_SUP_RUN, "one or two samples: noise");
  }
  sld_supply_step(&s, &in, &o);
  zassert_equal(o.ev, SLD_SUP_OVERVOLT);
  // normal regulation never trips
  sld_supply_init(&s, 4, true, 1, NAN);
  settle(&s);
  in = in_lit(6.3f, 0.2f, 0.2f);
  for (int i = 0; i < 500; i++) {
    sld_supply_step(&s, &in, &o);
    zassert_equal(o.ev, SLD_SUP_RUN);
  }
  // the hard ceiling, also with the stuck-low trim the review describes: 6.94 V asked for 4.69 V
  sld_supply_init(&s, 3, false, 1, NAN);
  in = in_lit(6.94f, 0, 0);
  for (int i = 0; i < SLD_OV_SAMPLES; i++) sld_supply_step(&s, &in, &o);
  zassert_equal(o.ev, SLD_SUP_OVERVOLT);
}

ZTEST(supply, test_undervoltage_trip) {
  sld_supply_t s;
  sld_supply_out_t o;
  sld_supply_init(&s, 4, true, 1, NAN);
  sld_supply_in_t in = in_lit(2.4f, 0.1f, 0);
  for (int t = 0; t < SLD_UV_MS - SLD_SUPPLY_PERIOD_MS; t += SLD_SUPPLY_PERIOD_MS) {
    sld_supply_step(&s, &in, &o);
    zassert_equal(o.ev, SLD_SUP_RUN);
  }
  sld_supply_step(&s, &in, &o);
  zassert_equal(o.ev, SLD_SUP_UNDERVOLT);
  // dark outputs: VM may sit anywhere low (not lit, nothing to protect)
  sld_supply_init(&s, 4, true, 1, NAN);
  in.duty[0] = in.duty[1] = 0;
  for (int i = 0; i < 20; i++) sld_supply_step(&s, &in, &o);
  zassert_equal(o.ev, SLD_SUP_RUN);
}

ZTEST(supply, test_handover_on_usb) {
  sld_supply_t s;
  sld_supply_out_t o;
  sld_supply_init(&s, 4, true, 1, NAN);
  settle(&s);
  sld_supply_in_t in = in_lit(6.27f, 0.1f, 0.1f);
  sld_supply_step(&s, &in, &o);
  zassert_false(o.handover);
  zassert_true(o.cell_a > 0, "high power: the gauge needs the cell current");
  in.vbus = true;
  sld_supply_step(&s, &in, &o);
  zassert_true(o.handover);
  zassert_false(s.high_power);
  zassert_equal(o.cell_a, 0.0f, "3V3_OUT: the nPM1300 sees the current");
  sld_supply_step(&s, &in, &o);
  zassert_false(o.handover, "once");
  // a heavy load: the low-power cap applies at once, SRC_BAT only drops once the load is under it
  sld_supply_init(&s, 4, true, 1, NAN);
  settle(&s);
  in = in_lit(6.27f, 0.3f, 0.3f);   // 3.8 W
  sld_supply_step(&s, &in, &o);
  in.vbus = true;
  sld_supply_step(&s, &in, &o);
  zassert_false(o.handover, "3.8 W must not land on 3V3_OUT");
  zassert_true(o.scale[0] * 3.76f <= SLD_LOWPOWER_W + 0.01f, "scaled down to the low-power cap in one step");
  zassert_true(o.cell_a > 0, "still on the cell");
  in.i[0] = in.i[1] = 0.1f;   // the light thread applied the scale
  sld_supply_step(&s, &in, &o);
  zassert_true(o.handover);
}

ZTEST(supply, test_scales) {
  sld_supply_t s;
  sld_supply_out_t o;
  // low power at 6.27 V: 0.25 A + 0.25 A = 3.1 W, over the 1.3 W cap
  sld_supply_init(&s, 4, false, 1, NAN);
  settle(&s);
  sld_supply_in_t in = in_lit(6.27f, 0.25f, 0.25f);
  sld_supply_step(&s, &in, &o);
  zassert_true(o.scale[0] < 0.5f && o.scale[0] == o.scale[1], "power cap: both outputs");
  NEAR(o.p_out_w, 6.27f * 0.5f, 0.01f);
  // one bridge over its 0.3 A average: only that output (2-wire)
  sld_supply_init(&s, 4, true, 1, NAN);
  settle(&s);
  in = in_lit(6.27f, 0.4f, 0.1f);
  sld_supply_step(&s, &in, &o);
  zassert_true(o.scale[0] < 0.8f);
  NEAR(o.scale[1], 1.0f, 1e-6f);
  // 3-wire: one bridge carries both sets, so both are scaled
  sld_supply_init(&s, 4, true, 1, NAN);
  settle(&s);
  in.wiring = SLD_WIRING_3WIRE_CA;
  in.i[0] = 0;
  in.i[1] = 0.4f;
  sld_supply_step(&s, &in, &o);
  zassert_true(o.scale[0] < 0.8f && o.scale[0] == o.scale[1]);
  // recovers once the load is gone
  in.i[1] = 0.05f;
  for (int i = 0; i < 200; i++) sld_supply_step(&s, &in, &o);
  NEAR(o.scale[0], 1.0f, 1e-6f);
}

// A parallel micro-LED string on VM: no current below ~2.85 V, then ~1 A/V. VM follows the trim up at once and
// falls at most 1 V/s (bleed + load). The loop must find the 65 mA without overshooting.
static float led_amps(float vm, float knee) { return vm > knee ? (vm - knee) * 1.0f : 0; }

ZTEST(supply, test_constant_current_converges) {
  sld_supply_t s;
  sld_supply_out_t o;
  sld_supply_init(&s, 1, false, 1, NAN);
  zassert_equal(s.vm_set, SLD_VM_FLOOR, "CC starts at the floor");
  float vm = SLD_VM_FLOOR, peak_max = 0;
  for (int i = 0; i < 30000 / SLD_SUPPLY_PERIOD_MS; i++) {
    const float duty = 0.5f;
    sld_supply_in_t in = in_lit(vm, led_amps(vm, 2.85f) * duty, 0);
    in.duty[0] = duty;
    in.duty[1] = 0;
    sld_supply_step(&s, &in, &o);
    zassert_equal(o.ev, SLD_SUP_RUN, "step %d", i);
    const float target = sld_trim_vm(o.trim_d, false, 3.3f);
    vm = target > vm ? target : fmaxf(target, vm - 1.0f * SLD_SUPPLY_PERIOD_MS / 1000.0f);
    peak_max = fmaxf(peak_max, led_amps(vm, 2.85f));
  }
  NEAR(led_amps(vm, 2.85f), 0.065f, 0.01f, "settled at %.3f A", (double) led_amps(vm, 2.85f));
  zassert_true(peak_max < 1.5f * 0.065f, "no overshoot past 1.5x (%.3f A)", (double) peak_max);
  zassert_true(s.vm_set <= sld_type_supply(1).vm);
}

ZTEST(supply, test_open_load_never_ramps_fast) {
  sld_supply_t s;
  sld_supply_out_t o;
  sld_supply_init(&s, 2, false, 1, NAN);
  float last = s.vm_set;
  bool went_open = false;
  for (int i = 0; i < 40000 / SLD_SUPPLY_PERIOD_MS; i++) {
    sld_supply_in_t in = in_lit(s.vm_set, 0, 0);   // nothing connected
    sld_supply_step(&s, &in, &o);
    zassert_true(s.vm_set - last <= SLD_OPEN_PROBE_VPS * SLD_SUPPLY_PERIOD_MS / 1000.0f + 1e-5f, "slow probe");
    zassert_true(s.vm_set <= sld_type_supply(2).vm + 1e-5f);
    last = s.vm_set;
    if (s.open_load) {
      went_open = true;
      zassert_equal(s.vm_set, SLD_VM_FLOOR, "open load: back to the floor");
      break;
    }
  }
  zassert_true(went_open);
  // held at the floor, then probes again
  for (int i = 0; i < SLD_OPEN_HOLD_MS / SLD_SUPPLY_PERIOD_MS + 1; i++) {
    sld_supply_in_t in = in_lit(SLD_VM_FLOOR, 0, 0);
    sld_supply_step(&s, &in, &o);
  }
  zassert_false(s.open_load);
}

ZTEST(supply, test_cc_holds_when_dim) {
  // below SLD_CC_MIN_FRAC the peak estimate is noise: the set point holds
  sld_supply_t s;
  sld_supply_out_t o;
  sld_supply_init(&s, 1, false, 1, NAN);
  s.vm_set = 3.0f;
  sld_supply_in_t in = in_lit(3.0f, 0.001f, 0);
  in.duty[0] = 0.05f;
  in.duty[1] = 0;
  for (int i = 0; i < 100; i++) sld_supply_step(&s, &in, &o);
  NEAR(s.vm_set, 3.0f, 1e-6f);
}

ZTEST(supply, test_backoff) {
  zassert_equal(sld_backoff_boot(0, false), 0);
  zassert_equal(sld_backoff_boot(0, true), 1);
  zassert_equal(sld_backoff_boot(SLD_BACKOFF_MAX, true), SLD_BACKOFF_MAX);
  zassert_equal(sld_backoff_boot(2, false), 2, "a clean boot keeps it (5 min of running clears it)");
  zassert_true(sld_backoff_no_high_power(1) && !sld_backoff_no_high_power(0));
  NEAR(sld_backoff_derate(1), 0.5f, 1e-6f);
  zassert_equal(sld_backoff_hold_ms(SLD_BACKOFF_HOLD_LEVEL - 1, 0), 0);
  zassert_equal(sld_backoff_hold_ms(SLD_BACKOFF_HOLD_LEVEL, 1000), SLD_BACKOFF_HOLD_MS - 1000);
  zassert_equal(sld_backoff_hold_ms(SLD_BACKOFF_HOLD_LEVEL, SLD_BACKOFF_HOLD_MS), 0);
}

ZTEST(supply, test_charge_window_range) {
  zassert_false(sld_charge_temp_ok_range(true, 4.9f, 5, 45));
  zassert_true(sld_charge_temp_ok_range(true, 5.0f, 5, 45));
  zassert_false(sld_charge_temp_ok_range(false, 6.0f, 5, 45), "resume 2 C inside");
  zassert_true(sld_charge_temp_ok_range(false, 7.0f, 5, 45));
  zassert_false(sld_charge_temp_ok_range(true, NAN, 5, 45));
  zassert_equal(sld_charge_temp_ok(true, 0.0f), sld_charge_temp_ok_range(true, 0.0f, 0, 45));
}

ZTEST(supply, test_cc_hint) {
  // a CC restart goes back near the last regulated VM (a dim string cannot be measured), a bit under it
  sld_supply_t s;
  sld_supply_out_t o;
  sld_supply_init(&s, 1, false, 1, 3.05f);
  zassert_equal(s.vm_set, SLD_VM_FLOOR, "the start itself is at the floor");
  sld_supply_in_t in = in_lit(SLD_VM_FLOOR, 0, 0);
  in.duty[0] = 0.02f;   // too dim to measure
  in.duty[1] = 0;
  sld_supply_step(&s, &in, &o);
  NEAR(s.vm_set, 3.05f - SLD_CC_HINT_BACK_V, 1e-5f);
  // no hint for the voltage types, and hints are clamped to the type's range
  sld_supply_init(&s, 4, true, 1, 3.05f);
  zassert_true(isnan(s.cc_good));
  sld_supply_init(&s, 1, false, 1, 9.0f);
  NEAR(s.cc_good, sld_type_supply(1).vm, 1e-6f);
  // the hint is a start value, not a floor: over-current pulls VM below it and drops the hint
  sld_supply_init(&s, 1, false, 1, 3.2f);
  in = in_lit(SLD_VM_FLOOR, 0, 0);
  in.duty[0] = 0.5f;
  in.duty[1] = 0;
  sld_supply_step(&s, &in, &o);
  const float start = s.vm_set;
  for (int i = 0; i < 25; i++) {
    in.vm = s.vm_set;
    in.i[0] = 0.5f * 0.2f;   // 200 mA peak, 3x the target
    sld_supply_step(&s, &in, &o);
  }
  zassert_true(s.vm_set < start - 0.3f, "falls at 1 V/s (%.2f)", (double) s.vm_set);
  zassert_true(isnan(s.cc_good));
}

ZTEST(supply, test_vm_sense_lost) {
  sld_supply_t s;
  sld_supply_out_t o;
  sld_supply_init(&s, 3, false, 1, NAN);
  sld_supply_in_t in = in_lit(NAN, 0.1f, 0.1f);
  for (int i = 0; i < SLD_NAN_SAMPLES - 1; i++) {
    sld_supply_step(&s, &in, &o);
    zassert_equal(o.ev, SLD_SUP_RUN);
  }
  sld_supply_step(&s, &in, &o);
  zassert_equal(o.ev, SLD_SUP_SENSE);
}

ZTEST_SUITE(supply, NULL, NULL, NULL, NULL, NULL);
