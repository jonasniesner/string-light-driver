// Firmware version. Bump all three together; build.sh reads FW_OTA_* (and the board's image type) from here for the
// Zigbee OTA file and the release metadata.
#pragma once
#include "sdkconfig.h"
#define FW_VERSION_STR      "1.2.0"
#define FW_OTA_FILE_VERSION 0x01020000   // major.minor.patch.build bytes; must increase for ZHA to offer an update
#define FW_OTA_MANUF_CODE   0x131B       // Espressif's Zigbee manufacturer code (as in the esp-zigbee-sdk OTA example)
// Image type per board (unique within that manufacturer code), so an update never crosses boards
#define FW_OTA_IMAGE_TYPE_DIY 0x0F01     // "fairy lights", hand-wired (the v1.x image type)
#define FW_OTA_IMAGE_TYPE_PCB 0x0F02     // "fairy lights", v0.3 PCB
#if CONFIG_FAIRY_BOARD_PCB
#define FW_OTA_IMAGE_TYPE FW_OTA_IMAGE_TYPE_PCB
#else
#define FW_OTA_IMAGE_TYPE FW_OTA_IMAGE_TYPE_DIY
#endif
