// Firmware version. Bump all three together; build.sh reads FW_OTA_* from here for the Zigbee OTA file.
#pragma once
#define FW_VERSION_STR      "1.1.1"
#define FW_OTA_FILE_VERSION 0x01010100   // major.minor.patch.build bytes; must increase for ZHA to offer an update
#define FW_OTA_MANUF_CODE   0x131B       // Espressif's Zigbee manufacturer code (as in the esp-zigbee-sdk OTA example)
#define FW_OTA_IMAGE_TYPE   0x0F01       // "fairy lights" image type, unique within that manufacturer code
