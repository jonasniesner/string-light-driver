// Zigbee device (ZBOSS, Zigbee R23 add-on): endpoints and clusters from lib/zattr (README "What ZHA shows"),
// commissioning, Sleepy End Device polling, OTA (Zigbee FOTA library), identify.
#pragma once
#include <stdbool.h>
#include <stdint.h>

#include "power.h"

// Register the device and start the stack (call once from main).
void zigbee_start(void);
// Thread-safe requests (run in the ZBOSS thread)
void zigbee_set_onoff(int o, bool on);          // reflect an on/off change made on the device in the attribute
void zigbee_set_poll(bool lights_on);           // poll interval for the light state
void zigbee_factory_reset(void);                // leave + forget the network, start pairing again
void zigbee_report_power(const power_status_t *s);
void zigbee_report_rail(void);                  // String voltage + mismatch (PCB)
