#include "sld/supply.h"

#include <math.h>

static inline float clampf(float v, float lo, float hi) { return v < lo ? lo : (v > hi ? hi : v); }

sld_type_supply_t sld_type_supply(uint8_t cells) {
  switch (cells) {
    case 4: return (sld_type_supply_t) {.vsel_high = true, .cc = false, .vm = 6.27f, .i_peak = 0};
    case 2: return (sld_type_supply_t) {.vsel_high = false, .cc = true, .vm = 3.40f, .i_peak = 0.110f};
    case 1: return (sld_type_supply_t) {.vsel_high = false, .cc = true, .vm = 3.30f, .i_peak = 0.065f};
    case 3:
    default: return (sld_type_supply_t) {.vsel_high = true, .cc = false, .vm = 4.69f, .i_peak = 0};
  }
}

static float rlow(bool vsel_high) {
  return vsel_high ? SLD_FB_R8 * SLD_FB_R11 / (SLD_FB_R8 + SLD_FB_R11) : SLD_FB_R8;
}

float sld_trim_vm(float d, bool vsel_high, float vdd) {
  if (!(vdd > 0)) vdd = SLD_VDD_V;
  d = clampf(d, 0, 1);
  return SLD_FB_VREF * (1 + SLD_FB_R7 / rlow(vsel_high)) + SLD_FB_R7 * (SLD_FB_VREF - d * vdd) / SLD_FB_RTRIM;
}

float sld_trim_duty(float vm, bool vsel_high, float vdd) {
  if (!(vdd > 0)) vdd = SLD_VDD_V;
  if (isnan(vm)) return 1;   // unknown: the safe end (lowest VM)
  const float v0 = SLD_FB_VREF * (1 + SLD_FB_R7 / rlow(vsel_high));
  const float vd7 = SLD_FB_VREF - (vm - v0) * SLD_FB_RTRIM / SLD_FB_R7;
  return clampf(vd7 / vdd, 0, 1);
}

float sld_vm_ceiling(bool vsel_high) { return sld_trim_vm(0, vsel_high, SLD_VDD_V); }

float sld_vm_from_sense_mv(float mv) { return isnan(mv) ? NAN : (mv < 0 ? 0 : mv / 1000.0f / SLD_VM_SENSE_K); }

float sld_imon_amps_mv(float mv) { return isnan(mv) ? NAN : (mv <= 0 ? 0 : mv / 1000.0f / SLD_IMON_OHM); }

void sld_bridge_frac(const float duty[2], sld_wiring_t wiring, float frac[2]) {
  const float a = clampf(duty[0], 0, 1), b = clampf(duty[1], 0, 1);
  switch (wiring) {
    case SLD_WIRING_3WIRE_CA:
      // COM (A1) high: current leaves through bridge B's low side for both sets (BIN2 / BIN1 pulses)
      frac[0] = 0;
      frac[1] = clampf(a + b, 0, 1);
      break;
    case SLD_WIRING_3WIRE_CC:
      // COM (A1) low: current returns through bridge A's low side; each set gets half a period at most
      frac[0] = clampf(0.5f * (a + b), 0, 1);
      frac[1] = 0;
      break;
    default:
      frac[0] = a;
      frac[1] = b;
      break;
  }
}

float sld_supply_cap_w(bool high_power, float vbat, float derate) {
  derate = clampf(isnan(derate) ? 1 : derate, 0, 1);
  if (!high_power) return SLD_LOWPOWER_W * derate;
  if (!(vbat > 0)) vbat = 3.3f;
  float i = (vbat - SLD_VIN_MIN_V) / SLD_CELL_PATH_OHM;
  i = clampf(i, 0, SLD_CELL_MAX_A);
  // the cell current goes in at VIN_BB = vbat - i R; P_out = VIN_BB x i x eff
  const float vin = vbat - i * SLD_CELL_PATH_OHM;
  return vin * i * SLD_BB_EFF * derate;
}

float sld_supply_cell_a(float p_out_w, float vbat) {
  if (!(p_out_w > 0)) return 0;
  if (!(vbat > 0)) vbat = 3.3f;
  return p_out_w / (SLD_BB_EFF * vbat);
}

sld_start_plan_t sld_supply_plan(uint8_t cells, bool vbus, float vbat, uint32_t off_ms, bool no_high_power) {
  sld_start_plan_t p = {SLD_START_GO, 0, false, false};
  if (vbus) return p;   // 3V3_OUT, low power
  if (!(vbat >= SLD_CELL_START_V)) {
    p.status = SLD_START_LOW_CELL;
    p.wait_ms = SLD_LOW_CELL_RETRY_MS;
    return p;
  }
  if (off_ms < SLD_COLD_MS) {
    p.status = SLD_START_WAIT_COLD;
    p.wait_ms = SLD_COLD_MS - off_ms;
    return p;
  }
  p.cell_start = true;
  p.high_power = !no_high_power && !sld_type_supply(cells).cc && vbat >= SLD_HIGH_POWER_V;
  return p;
}

float sld_supply_start_vm(const sld_type_supply_t *t) { return t->vsel_high ? SLD_VM_START_HIGH : SLD_VM_FLOOR; }

void sld_supply_init(sld_supply_t *s, uint8_t cells, bool high_power, float derate, float cc_hint) {
  s->t = sld_type_supply(cells);
  s->cells = cells;
  s->high_power = high_power;
  s->derate = clampf(isnan(derate) ? 1 : derate, 0.1f, 1);
  s->vm_set = sld_supply_start_vm(&s->t);   // every start: VM_SENSE must be at or under this before D2
  s->cc_good = s->t.cc && cc_hint > SLD_VM_FLOOR ? clampf(cc_hint, SLD_VM_FLOOR, s->t.vm) : NAN;
  s->hint_applied = false;
  s->handover_pending = false;
  s->ramp = 0;
  s->nan_count = 0;
  s->corr = 0;
  s->ov_ref = s->vm_set;
  s->ov_count = 0;
  s->uv_ms = 0;
  s->open_load = false;
  s->open_ms = 0;
  sld_budget_init(&s->power);
  sld_budget_init(&s->bridge[0]);
  sld_budget_init(&s->bridge[1]);
}

float sld_supply_start_trim(const sld_supply_t *s, float vdd) { return sld_trim_duty(s->vm_set, s->t.vsel_high, vdd); }

// CC: move the set point so the highest peak current of the conducting bridges meets the type's target
static void cc_step(sld_supply_t *s, const sld_supply_in_t *in, const float frac[2], float dt) {
  float peak = -1, best_frac = 0;
  for (int k = 0; k < 2; k++) {
    if (frac[k] < SLD_CC_MIN_FRAC || isnan(in->i[k])) continue;
    const float p = in->i[k] / frac[k];
    if (p > peak) peak = p;
    if (frac[k] > best_frac) best_frac = frac[k];
  }
  if (!s->hint_applied) {   // once per start: back near the last regulated VM (lights a dim string, unmeasurable)
    s->hint_applied = true;
    if (!isnan(s->cc_good) && s->vm_set < s->cc_good - SLD_CC_HINT_BACK_V) s->vm_set = s->cc_good - SLD_CC_HINT_BACK_V;
  }
  if (s->open_load) {   // nothing connected: stay at the floor, probe again later
    s->vm_set = SLD_VM_FLOOR;
    s->open_ms += in->dt_ms;
    if (s->open_ms >= SLD_OPEN_HOLD_MS) {
      s->open_load = false;
      s->open_ms = 0;
    }
    return;
  }
  if (peak < 0) return;   // nothing conducting enough to measure: hold
  float rate;   // V/s
  // "no current": under SLD_OPEN_A on average, and well under what the target would give at this conduction
  if (peak * best_frac < fminf(SLD_OPEN_A, 0.3f * s->t.i_peak * best_frac)) {   // conducting, no current: probe
    rate = SLD_OPEN_PROBE_VPS;
    if (s->vm_set >= s->t.vm - 0.01f && best_frac >= SLD_OPEN_MIN_FRAC) {
      s->open_ms += in->dt_ms;
      if (s->open_ms >= SLD_OPEN_TIME_MS) {   // at the top and still nothing: open load
        s->open_load = true;
        s->open_ms = 0;
        s->vm_set = SLD_VM_FLOOR;
        s->cc_good = NAN;
        return;
      }
    }
  } else {
    s->open_ms = 0;
    // 2 V/s per A of error, at most 0.2 V/s up and 1 V/s down (a parallel LED string's current rises steeply with VM)
    rate = clampf(2.0f * (s->t.i_peak - peak), -1.0f, 0.2f);
    if (peak > 1.5f * s->t.i_peak) rate = -1.0f;
    if (fabsf(peak - s->t.i_peak) < 0.2f * s->t.i_peak) s->cc_good = s->vm_set;
    else if (peak > 1.5f * s->t.i_peak) s->cc_good = NAN;   // over-current: the old hint is not safe (other string?)
    else if (rate < 0 && s->cc_good > s->vm_set) s->cc_good = s->vm_set;
  }
  s->vm_set += rate * dt;
  // anti-windup: U1 cannot pull VM down (power save mode), so don't ask for much less than what is there
  if (!isnan(in->vm) && s->vm_set < in->vm - 0.2f) s->vm_set = in->vm - 0.2f;
  s->vm_set = clampf(s->vm_set, SLD_VM_FLOOR, s->t.vm);
}

void sld_supply_step(sld_supply_t *s, const sld_supply_in_t *in, sld_supply_out_t *out) {
  const float dt = in->dt_ms / 1000.0f;
  out->ev = SLD_SUP_RUN;
  out->handover = false;
  if (s->high_power && in->vbus) {   // USB back while on the cell: the low-power cap now, SRC_BAT low once under it
    s->high_power = false;
    s->handover_pending = true;
  }
  s->ramp = fminf(1, s->ramp + (float) in->dt_ms / SLD_START_RAMP_MS);

  float frac[2];
  sld_bridge_frac(in->duty, in->wiring, frac);
  const bool lit = frac[0] > 0 || frac[1] > 0;

  // ---- set point
  if (s->t.cc) cc_step(s, in, frac, dt);
  else s->vm_set = fminf(s->t.vm, s->vm_set + SLD_VM_RAMP_VPS * dt);

  // ---- protection: over-voltage against the highest recent set point, under-voltage while lit
  const float decayed = s->ov_ref - SLD_OV_DECAY_VPS * dt;
  s->ov_ref = s->vm_set > decayed ? s->vm_set : decayed;
  if (isnan(in->vm)) {
    if (++s->nan_count >= SLD_NAN_SAMPLES) out->ev = SLD_SUP_SENSE;
  } else {
    s->nan_count = 0;
    const float hard = sld_vm_ceiling(s->t.vsel_high) + SLD_OV_MARGIN_V;
    if (in->vm > s->ov_ref + SLD_OV_MARGIN_V || in->vm > hard) s->ov_count++;
    else s->ov_count = 0;
    if (s->ov_count >= SLD_OV_SAMPLES) out->ev = SLD_SUP_OVERVOLT;
    if (lit && in->vm < SLD_VM_UVLO) s->uv_ms += in->dt_ms;
    else s->uv_ms = 0;
    if (s->uv_ms >= SLD_UV_MS && out->ev == SLD_SUP_RUN) out->ev = SLD_SUP_UNDERVOLT;
    // feed-forward correction (resistor tolerance, VDD) while settled: not during the start ramp and not while VM
    // bleeds down to a lower set point (U1 cannot pull it down). The error is clamped, not gated, so a large
    // tolerance stack is still corrected.
    const bool settled = (s->t.cc || s->vm_set >= s->t.vm) && s->ov_ref - s->vm_set < 0.02f;
    if (settled) {
      const float err = clampf(s->vm_set - in->vm, -0.2f, 0.2f);
      s->corr = clampf(s->corr + 0.5f * err * dt, -SLD_CORR_MAX_V, SLD_CORR_MAX_V);
    }
  }
  out->trim_d = sld_trim_duty(s->vm_set + s->corr, s->t.vsel_high, in->vdd);

  // ---- power cap and per-bridge current limit -> duty scales
  const float ia = isnan(in->i[0]) ? 0 : in->i[0], ib = isnan(in->i[1]) ? 0 : in->i[1];
  const float vm = isnan(in->vm) ? s->vm_set : in->vm;
  out->p_out_w = vm * (ia + ib);
  const float cap = sld_supply_cap_w(s->high_power, in->vbat, s->derate);
  sld_budget_update(&s->power, out->p_out_w, cap);
  if (s->handover_pending && out->p_out_w <= 1.05f * cap) {   // the load is down to what 3V3_OUT can carry
    s->handover_pending = false;
    out->handover = true;
  }
  sld_budget_update(&s->bridge[0], ia, SLD_BRIDGE_MAX_A);
  sld_budget_update(&s->bridge[1], ib, SLD_BRIDGE_MAX_A);
  float sa, sb;
  if (in->wiring == SLD_WIRING_TWO_2WIRE) {
    sa = s->bridge[0].scale;
    sb = s->bridge[1].scale;
  } else {   // 3-wire: one bridge carries both sets
    sa = sb = fminf(s->bridge[0].scale, s->bridge[1].scale);
  }
  out->scale[0] = s->ramp * s->power.scale * sa;
  out->scale[1] = s->ramp * s->power.scale * sb;
  out->cell_a = s->high_power || s->handover_pending ? sld_supply_cell_a(out->p_out_w, in->vbat) : 0;
}

int sld_backoff_boot(int level, bool ended_lit) {
  if (level < 0) level = 0;
  if (!ended_lit) return level;
  return level + 1 > SLD_BACKOFF_MAX ? SLD_BACKOFF_MAX : level + 1;
}

float sld_backoff_derate(int level) { return level >= 1 ? 0.5f : 1.0f; }

bool sld_backoff_no_high_power(int level) { return level >= 1; }

uint32_t sld_backoff_hold_ms(int level, int64_t uptime_ms) {
  if (level < SLD_BACKOFF_HOLD_LEVEL || uptime_ms >= SLD_BACKOFF_HOLD_MS) return 0;
  return (uint32_t) (SLD_BACKOFF_HOLD_MS - uptime_ms);
}
