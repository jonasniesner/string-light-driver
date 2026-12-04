// Zigbee attribute mapping (no ZBOSS): the endpoint layout, the Analog Output settings (range, step, units, ZCL
// description) and how a written value is clamped / rounded, ZCL string encoding. The firmware's ZBOSS glue
// (src/zigbee.c) builds its clusters from this table, so the tests cover what ZHA / Z2M see.
#pragma once
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

// Endpoints. The prebuilt ZBOSS library supports at most 8 endpoints (ZB_MAX_EP_NUMBER), so the PCB build packs
// several clusters per endpoint (one Analog Output, Binary Input and Analog Input each at most); ZHA / Z2M make one
// entity per cluster. Endpoints 1-4 match the ESP32-C6 build's DIY layout (README "What ZHA shows").
enum {
  SLD_EP_LIGHT = 1,      // Dimmable Light A, Power Configuration, OTA Upgrade client, AO "Dusk mode", BI "Charging"
  SLD_EP_EFFECT = 2,     // AO "Effect", BI "USB power"
  SLD_EP_SPEED = 3,      // AO "Effect speed", PCB: BI "Driver fault"
  SLD_EP_AUTOOFF = 4,    // AO "Auto-off hours" (also the dusk-mode on time); PCB: AI "String voltage",
                         // BI "String voltage mismatch"
  SLD_EP_LIGHT_B = 5,    // PCB: Dimmable Light B + AO "Effect B"; one-output boards: AO "USB input limit"
  SLD_EP_CELLS = 6,      // PCB: AO "String type" (one for the board: strings are never mixed)
  SLD_EP_WIRING = 7,     // PCB: AO "Wiring"
  SLD_EP_USB_LIMIT_PCB = 8,  // PCB: AO "USB input limit"
  SLD_EP_COUNT_MAX = 8,
};
// Where the other entities live
#define SLD_EP_EFFECT_B  SLD_EP_LIGHT_B    // AO
#define SLD_EP_DUSK      SLD_EP_LIGHT      // AO "Dusk mode": 0 = off, 1 = lights on at dusk (USB-C solar panel)
#define SLD_EP_CHARGING  SLD_EP_LIGHT      // BI "Charging" (nPM1300)
#define SLD_EP_USB       SLD_EP_EFFECT     // BI "USB power" (VBUS present: USB or a USB-C solar panel)
#define SLD_EP_FAULT     SLD_EP_SPEED      // BI "Driver fault" (DRV8833 nFAULT)
#define SLD_EP_RAIL      SLD_EP_AUTOOFF    // PCB: AI "String voltage" (V, 4.71 or 6.3, from the DIP switch)
#define SLD_EP_MISMATCH  SLD_EP_AUTOOFF    // PCB: BI "String voltage mismatch" (a string type that does not match it)
#define SLD_EP_USB_LIMIT SLD_EP_LIGHT_B    // AO "USB input limit" (mA) on one-output boards (PCB: endpoint 8)

#define SLD_UNITS_NONE  95   // BACnet engineering units: no units
#define SLD_UNITS_HOURS 71   // hours
#define SLD_UNITS_MA    2    // milliamperes
#define SLD_UNITS_VOLTS 5    // volts

typedef struct {
  uint8_t ep;
  const char *desc;   // ZCL Description (0x001C)
  float min, max, res;
  uint16_t units;     // EngineeringUnits (0x0075)
  uint8_t needs;      // SLD_NEEDS_*: which boards have this endpoint
} sld_ao_def_t;

enum { SLD_NEEDS_NONE = 0, SLD_NEEDS_TWO_OUTPUTS = 1, SLD_NEEDS_ONE_OUTPUT = 2 };

// Analog Output definition of ep on a board with nout outputs, or NULL. sld_ao_defs()/count: the whole table, in
// endpoint order (endpoint 5 appears twice: Effect B on two-output boards, USB input limit on one-output boards).
// sld_usb_limit_ep(nout): where "USB input limit" lives on a board.
uint8_t sld_usb_limit_ep(int nout);
const sld_ao_def_t *sld_ao_def(uint8_t ep, int nout);
const sld_ao_def_t *sld_ao_defs(size_t *count);

// The value a written PresentValue becomes on ep (clamped, rounded to the step; cells -> 1..4).
float sld_ao_apply(uint8_t ep, int nout, float in);

// Which output (0 = A, 1 = B) an endpoint's light / effect belongs to; nout = outputs on this board.
int sld_out_of_ep(uint8_t ep, int nout);
// Light endpoint of output o.
uint8_t sld_light_ep(int o);

// ZCL character string: dst[0] = length, then the bytes (no terminator). Truncates to 254 / dst_size - 1.
// Returns the total size written (length byte included).
size_t sld_zcl_string(uint8_t *dst, size_t dst_size, const char *s);

// OTA file version 0xMMmmpp00 from "M.m.p" (each 0..255); 0 on a parse error.
uint32_t sld_ota_file_version(const char *version);
