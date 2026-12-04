#include "sld/zattr.h"

#include <math.h>
#include <string.h>

#include "sld/battery.h"
#include "sld/fx.h"
#include "sld/light.h"
#include "sld/route.h"

static const sld_ao_def_t AO[] = {
    {SLD_EP_DUSK, "Dusk mode", 0, 1, 1, SLD_UNITS_NONE, SLD_NEEDS_NONE},
    {SLD_EP_EFFECT, "Effect", 0, FX_COUNT, 1, SLD_UNITS_NONE, SLD_NEEDS_NONE},
    {SLD_EP_SPEED, "Effect speed", 0.25f, 4, 0.25f, SLD_UNITS_NONE, SLD_NEEDS_NONE},
    {SLD_EP_AUTOOFF, "Auto-off hours", 0, 24, 0.5f, SLD_UNITS_HOURS, SLD_NEEDS_NONE},
    {SLD_EP_EFFECT_B, "Effect B", 0, FX_COUNT, 1, SLD_UNITS_NONE, SLD_NEEDS_TWO_OUTPUTS},
    {SLD_EP_USB_LIMIT, "USB input limit", 100, 1500, 100, SLD_UNITS_MA, SLD_NEEDS_ONE_OUTPUT},
    {SLD_EP_CELLS, "String type", 1, 4, 1, SLD_UNITS_NONE, SLD_NEEDS_TWO_OUTPUTS},
    {SLD_EP_WIRING, "Wiring", 0, SLD_WIRING_COUNT - 1, 1, SLD_UNITS_NONE, SLD_NEEDS_TWO_OUTPUTS},
    {SLD_EP_USB_LIMIT_PCB, "USB input limit", 100, 1500, 100, SLD_UNITS_MA, SLD_NEEDS_TWO_OUTPUTS},
};

const sld_ao_def_t *sld_ao_defs(size_t *count) {
  *count = sizeof AO / sizeof AO[0];
  return AO;
}

const sld_ao_def_t *sld_ao_def(uint8_t ep, int nout) {
  for (size_t i = 0; i < sizeof AO / sizeof AO[0]; i++) {
    if (AO[i].ep != ep) continue;
    if (AO[i].needs == SLD_NEEDS_TWO_OUTPUTS && nout < 2) continue;
    if (AO[i].needs == SLD_NEEDS_ONE_OUTPUT && nout != 1) continue;
    return &AO[i];
  }
  return NULL;
}

float sld_ao_apply(uint8_t ep, int nout, float in) {
  const sld_ao_def_t *d = sld_ao_def(ep, nout);
  if (!d) return in;
  if (isnan(in)) in = d->min;
  if (d->needs == SLD_NEEDS_TWO_OUTPUTS && ep == SLD_EP_CELLS) return sld_cells_from_ao(in);
  if (ep == sld_usb_limit_ep(nout)) return (float) sld_vbus_limit_ma(in);
  float v = roundf(in / d->res) * d->res;   // to the step (effect / wiring: whole numbers)
  return fminf(d->max, fmaxf(d->min, v));
}

int sld_out_of_ep(uint8_t ep, int nout) {
  if (nout < 2) return 0;
  return ep == SLD_EP_LIGHT_B ? 1 : 0;
}

uint8_t sld_usb_limit_ep(int nout) { return nout > 1 ? SLD_EP_USB_LIMIT_PCB : SLD_EP_USB_LIMIT; }

uint8_t sld_light_ep(int o) { return o ? SLD_EP_LIGHT_B : SLD_EP_LIGHT; }

size_t sld_zcl_string(uint8_t *dst, size_t dst_size, const char *s) {
  if (!dst_size) return 0;
  size_t n = s ? strlen(s) : 0;
  if (n > 254) n = 254;
  if (n > dst_size - 1) n = dst_size - 1;
  dst[0] = (uint8_t) n;
  memcpy(dst + 1, s, n);
  return n + 1;
}

uint32_t sld_ota_file_version(const char *v) {
  unsigned part[3] = {0, 0, 0};
  int i = 0;
  bool digit = false;
  for (const char *p = v; p && *p; p++) {
    if (*p >= '0' && *p <= '9') {
      part[i] = part[i] * 10 + (unsigned) (*p - '0');
      if (part[i] > 255) return 0;
      digit = true;
    } else if (*p == '.' && digit && i < 2) {
      i++;
      digit = false;
    } else {
      return 0;
    }
  }
  if (i != 2 || !digit) return 0;
  return (part[0] << 24) | (part[1] << 16) | (part[2] << 8);
}
