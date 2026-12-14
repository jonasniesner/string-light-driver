// hardware-fresh light supply (TPS2116 input switch + TPS63070 buck-boost with a firmware trim): the start / stop
// sequences and the >= 50 Hz control thread (VM set point, over- / under-voltage trips, power cap, per-bridge current
// limit, constant current for the resistorless string types). The maths is in lib/src/supply.c (unit-tested).
#pragma once
#include <stdbool.h>
#include <stdint.h>

// Boot: brown-out / watchdog back-off from the "lit" flag, the task watchdog. Call once, after the settings are loaded.
void supply_init(void);
// Light thread only. Start VM for the current string type (blocking, <= ~200 ms). False = not started: either it is
// not time yet (supply_retry_ms() > 0: VIN_BB or VM still bleeding, a low cell, the back-off hold; no fault) or it
// did not come up (a fault with back-off has been recorded, D2 / D8 are low).
bool supply_start(void);
// After supply_start returned false without a fault: when to try again (ms).
uint32_t supply_retry_ms(void);
// Light thread only. Inputs must already be low. D2 low, D8 low; D7 high (lowest VM) and VSEL kept while U1 can still
// run from VIN_BB, then D7 low and VSEL low after SLD_COLD_MS.
void supply_stop(void);
// Before an intentional reboot (OTA): VM off and the "lit" flag cleared, so it does not count as a brown-out.
void supply_shutdown(void);
// VM is up and controlled (false after a trip, until supply_stop / supply_start).
bool supply_running(void);
// The string type the supply was started for (a change needs a restart: VSEL and the mode only change with VM off).
uint8_t supply_cells(void);
// Duty scale per output (power cap, per-bridge current limit), 1 when not running.
void supply_scales(float scale[2]);
// Average cell current (A) the strings drew past the nPM1300 since the last call (high power only; 0 otherwise), for
// the fuel gauge.
float supply_cell_avg_a(void);
// Lights refused (brown-out back-off hold): ms left, 0 = free.
uint32_t supply_hold_ms(void);
// Supply fault (over- / under-voltage trip or a failed start) since the last clean start, for Zigbee.
bool supply_fault(void);
// VM set point (V) of the string type, for Zigbee ("Light voltage"); the measured VM while running.
float supply_vm(void);
