// Zigbee attribute mapping (lib/src/zattr.c): endpoint table, Analog Output clamping, ZCL strings, OTA version.
#include <math.h>
#include <string.h>
#include <zephyr/ztest.h>

#include "sld/fx.h"
#include "sld/zattr.h"

ZTEST(zattr, test_table) {
  size_t n;
  const sld_ao_def_t *t = sld_ao_defs(&n);
  zassert_equal(n, 9);   // ep 5 twice (Effect B / USB input limit), USB input limit on ep 8 for the PCB
  zassert_true(t[n - 1].ep <= SLD_EP_COUNT_MAX, "ZBOSS: at most 8 endpoints");
  for (size_t i = 1; i < n; i++) zassert_true(t[i].ep >= t[i - 1].ep, "table in endpoint order");
  const sld_ao_def_t *e = sld_ao_def(SLD_EP_EFFECT, 2);
  zassert_not_null(e);
  zassert_str_equal(e->desc, "Effect");
  zassert_within(e->max, (float) FX_COUNT, 1e-6f);
  zassert_equal(e->needs, SLD_NEEDS_NONE);
  zassert_equal(sld_ao_def(SLD_EP_AUTOOFF, 2)->units, SLD_UNITS_HOURS);
  zassert_equal(sld_ao_def(SLD_EP_SPEED, 2)->units, SLD_UNITS_NONE);
  zassert_equal(sld_ao_def(SLD_EP_WIRING, 2)->needs, SLD_NEEDS_TWO_OUTPUTS);
  zassert_equal(sld_ao_def(SLD_EP_DUSK, 2)->needs, SLD_NEEDS_NONE);
  zassert_str_equal(sld_ao_def(SLD_EP_CELLS, 2)->desc, "String type", "one string type for both outputs");
  zassert_within(sld_ao_def(SLD_EP_CELLS, 2)->min, 1.0f, 1e-6f);
  zassert_within(sld_ao_def(SLD_EP_CELLS, 2)->max, 4.0f, 1e-6f);
  zassert_str_equal(sld_ao_def(SLD_EP_USB_LIMIT_PCB, 2)->desc, "USB input limit");
  zassert_equal(sld_usb_limit_ep(1), 5);
  zassert_equal(sld_usb_limit_ep(2), 8);
  zassert_str_equal(sld_ao_def(SLD_EP_LIGHT, 2)->desc, "Dusk mode");   // ep 1 carries the dusk setting
  zassert_is_null(sld_ao_def(9, 2));
  zassert_is_null(sld_ao_def(0, 2));
}

ZTEST(zattr, test_endpoint_5_depends_on_outputs) {
  zassert_str_equal(sld_ao_def(5, 2)->desc, "Effect B");
  zassert_str_equal(sld_ao_def(5, 1)->desc, "USB input limit");
  zassert_equal(sld_ao_def(5, 1)->units, SLD_UNITS_MA);
  zassert_is_null(sld_ao_def(SLD_EP_CELLS, 1), "one-output boards have no string types");
  zassert_is_null(sld_ao_def(SLD_EP_USB_LIMIT_PCB, 1));
  zassert_is_null(sld_ao_def(SLD_EP_WIRING, 1));
  zassert_not_null(sld_ao_def(SLD_EP_DUSK, 1), "dusk mode on every board");
  zassert_within(sld_ao_apply(SLD_EP_USB_LIMIT, 1, 450), 500.0f, 1e-6f);
  zassert_within(sld_ao_apply(SLD_EP_USB_LIMIT, 1, 120), 100.0f, 1e-6f);
  zassert_within(sld_ao_apply(SLD_EP_USB_LIMIT, 1, 940), 900.0f, 1e-6f);
  zassert_within(sld_ao_apply(SLD_EP_USB_LIMIT, 1, 9000), 1500.0f, 1e-6f);
  zassert_within(sld_ao_apply(SLD_EP_EFFECT_B, 2, 12.2f), 12.0f, 1e-6f);
  // every endpoint a board uses has at most one Analog Output
  for (int nout = 1; nout <= 2; nout++) {
    size_t n;
    const sld_ao_def_t *t = sld_ao_defs(&n);
    for (uint8_t ep = 1; ep <= SLD_EP_COUNT_MAX; ep++) {
      int count = 0;
      for (size_t i = 0; i < n; i++)
        if (t[i].ep == ep && sld_ao_def(ep, nout) == &t[i]) count++;
      zassert_true(count <= 1);
    }
  }
}

ZTEST(zattr, test_effect_values) {
  zassert_within(sld_ao_apply(SLD_EP_EFFECT, 2, 3.6f), 4.0f, 1e-6f);
  zassert_within(sld_ao_apply(SLD_EP_EFFECT, 2, -1), 0.0f, 1e-6f);
  zassert_within(sld_ao_apply(SLD_EP_EFFECT, 2, 30), (float) FX_COUNT, 1e-6f);
  zassert_within(sld_ao_apply(SLD_EP_EFFECT_B, 2, 12.2f), 12.0f, 1e-6f);
  zassert_within(sld_ao_apply(SLD_EP_EFFECT, 2, NAN), 0.0f, 1e-6f);
}

ZTEST(zattr, test_speed_autooff_wiring_cells) {
  zassert_within(sld_ao_apply(SLD_EP_SPEED, 2, 0.3f), 0.25f, 1e-6f);
  zassert_within(sld_ao_apply(SLD_EP_SPEED, 2, 0.1f), 0.25f, 1e-6f);
  zassert_within(sld_ao_apply(SLD_EP_SPEED, 2, 1.4f), 1.5f, 1e-6f);
  zassert_within(sld_ao_apply(SLD_EP_SPEED, 2, 9), 4.0f, 1e-6f);
  zassert_within(sld_ao_apply(SLD_EP_AUTOOFF, 2, 7.3f), 7.5f, 1e-6f);
  zassert_within(sld_ao_apply(SLD_EP_AUTOOFF, 2, 7.2f), 7.0f, 1e-6f);
  zassert_within(sld_ao_apply(SLD_EP_AUTOOFF, 2, 99), 24.0f, 1e-6f);
  zassert_within(sld_ao_apply(SLD_EP_AUTOOFF, 2, -2), 0.0f, 1e-6f);
  zassert_within(sld_ao_apply(SLD_EP_WIRING, 2, 5), 2.0f, 1e-6f);
  zassert_within(sld_ao_apply(SLD_EP_WIRING, 2, 0.6f), 1.0f, 1e-6f);
  zassert_within(sld_ao_apply(SLD_EP_CELLS, 2, 2.4f), 2.0f, 1e-6f);
  zassert_within(sld_ao_apply(SLD_EP_CELLS, 2, 2.6f), 3.0f, 1e-6f);
  zassert_within(sld_ao_apply(SLD_EP_CELLS, 2, 1), 1.0f, 1e-6f);
  zassert_within(sld_ao_apply(SLD_EP_CELLS, 2, 3.7f), 4.0f, 1e-6f);
  zassert_within(sld_ao_apply(SLD_EP_USB_LIMIT_PCB, 2, 777), 800.0f, 1e-6f);
  zassert_within(sld_ao_apply(SLD_EP_DUSK, 2, 0.7f), 1.0f, 1e-6f);
  zassert_within(sld_ao_apply(SLD_EP_DUSK, 2, 3), 1.0f, 1e-6f);

  zassert_within(sld_ao_apply(9, 2, 7.7f), 7.7f, 1e-6f);   // not an Analog Output: untouched
}

ZTEST(zattr, test_endpoint_to_output) {
  zassert_equal(sld_out_of_ep(SLD_EP_LIGHT, 2), 0);
  zassert_equal(sld_out_of_ep(SLD_EP_LIGHT_B, 2), 1);
  zassert_equal(sld_out_of_ep(SLD_EP_EFFECT_B, 2), 1);
  zassert_equal(sld_out_of_ep(SLD_EP_CELLS, 2), 0);
  zassert_equal(sld_out_of_ep(SLD_EP_LIGHT_B, 1), 0, "one-output boards map everything to A");
  zassert_equal(sld_light_ep(0), SLD_EP_LIGHT);
  zassert_equal(sld_light_ep(1), SLD_EP_LIGHT_B);
}

ZTEST(zattr, test_zcl_string) {
  uint8_t buf[34];
  zassert_equal(sld_zcl_string(buf, sizeof buf, "mrdarrengriffin"), 16);
  zassert_equal(buf[0], 15);
  zassert_mem_equal(buf + 1, "mrdarrengriffin", 15);
  zassert_equal(sld_zcl_string(buf, 5, "StringLights"), 5);   // truncated to fit
  zassert_equal(buf[0], 4);
  zassert_equal(sld_zcl_string(buf, sizeof buf, ""), 1);
  zassert_equal(buf[0], 0);
}

ZTEST(zattr, test_ota_file_version) {
  zassert_equal(sld_ota_file_version("1.3.0"), 0x01030000);
  zassert_equal(sld_ota_file_version("2.10.255"), 0x020AFF00);
  zassert_equal(sld_ota_file_version("1.2"), 0);
  zassert_equal(sld_ota_file_version("1.2.256"), 0);
  zassert_equal(sld_ota_file_version("1.x.0"), 0);
  zassert_true(sld_ota_file_version("1.3.1") > sld_ota_file_version("1.3.0"));
}

ZTEST_SUITE(zattr, NULL, NULL, NULL, NULL, NULL);
