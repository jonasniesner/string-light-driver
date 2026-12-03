// Dusk mode (no Zephyr): on-device "lights on at dusk" for a USB-C solar panel plugged into the XIAO's USB-C, so it
// works without Home Assistant. Daylight = the panel powers VBUS. Power must first be present for confirm_ms; when it
// then stays away for confirm_ms (dusk), the lights turn on. They turn off after on_hours (0 = no limit) or at dawn
// (power back for confirm_ms), whichever comes first, and the cycle waits for the next daylight. Turning the lights
// off by hand while dusk mode has them on ends that night's run. Booting in the dark never turns them on (no
// daylight seen yet). With a USB charger instead of a panel, unplugging it counts as dusk: leave dusk mode off.
#pragma once
#include <stdbool.h>
#include <stdint.h>

typedef struct {
  uint32_t confirm_ms;   // how long dark / daylight must last (minutes, in ms)
  float on_hours;        // on-time limit, 0 = until dawn
} sld_dusk_cfg_t;

typedef enum {
  SLD_DUSK_WAIT_DAY = 0,   // waiting to see daylight (boot, disabled, after a run)
  SLD_DUSK_DAY,            // daylight seen: waiting for dusk
  SLD_DUSK_ON,             // dusk mode turned the lights on
} sld_dusk_state_t;

typedef enum { SLD_DUSK_NONE = 0, SLD_DUSK_TURN_ON, SLD_DUSK_TURN_OFF } sld_dusk_action_t;

typedef struct {
  sld_dusk_state_t state;
  int64_t run_start_ms;   // start of the current dark / daylight run, -1 = none
  int64_t on_at_ms;       // when the lights went on
} sld_dusk_t;

void sld_dusk_init(sld_dusk_t *d);
typedef enum { SLD_DARK = 0, SLD_DAYLIGHT = 1, SLD_LIGHT_UNKNOWN = -1 } sld_daylight_t;

// One reading at uptime now_ms: daylight = VBUS present (unknown = no reading). enabled = the "Dusk mode" setting.
sld_dusk_action_t sld_dusk_update(sld_dusk_t *d, const sld_dusk_cfg_t *cfg, bool enabled, sld_daylight_t light,
                                  int64_t now_ms);
// The lights were turned off by hand (or auto-off) while dusk mode had them on: end tonight's run.
void sld_dusk_lights_off(sld_dusk_t *d);
