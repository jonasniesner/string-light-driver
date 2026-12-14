// Zigbee device (zigbee.h). Endpoint layout: lib/include/sld/zattr.h. ZBOSS calls are made in the ZBOSS thread only;
// other threads go through zigbee_schedule_callback().
#include "zigbee.h"

#include <math.h>
#include <string.h>
#include <zephyr/kernel.h>
#include <zephyr/logging/log.h>
#include <zephyr/sys/reboot.h>
#include <zephyr/dfu/mcuboot.h>
#include <app_version.h>

#include <ram_pwrdn.h>
#include <zboss_api.h>
#include <zboss_api_addons.h>
#include <zb_nrf_platform.h>
#include <zigbee/zigbee_app_utils.h>
#include <zigbee/zigbee_error_handler.h>
#include <zigbee/zigbee_fota.h>

#include "app.h"
#include "board.h"
#include "sld/battery.h"
#include "sld/light.h"
#include "sld/zattr.h"
#if BOARD_HAS_SUPPLY
#include "supply.h"
#endif

LOG_MODULE_DECLARE(sld, CONFIG_SLD_LOG_LEVEL);

#if CONFIG_ZIGBEE_FOTA_ENDPOINT != 1
#error "The OTA Upgrade client must be on endpoint 1 (CONFIG_ZIGBEE_FOTA_ENDPOINT=1)"
#endif
#ifdef ZB_APS_ENCRYPTION_PER_CLUSTER
#error "SIMPLE_DESC below assumes no per-cluster encryption field"
#endif

#define TWO (BOARD_OUTPUTS > 1)

// ---- attribute storage --------------------------------------------------------------------------------------------
typedef struct {
  zb_zcl_identify_attrs_t identify;
  zb_zcl_scenes_attrs_t scenes;
  zb_zcl_groups_attrs_t groups;
  zb_zcl_on_off_attrs_t on_off;
  zb_zcl_level_control_attrs_t level;
} light_attrs_t;

typedef struct {   // Power Configuration, battery set 1
  zb_uint8_t voltage, size, quantity, rated_voltage, alarm_mask, voltage_min_threshold, remaining;
  zb_uint8_t threshold1, threshold2, threshold3, min_threshold, pct_threshold1, pct_threshold2, pct_threshold3;
  zb_uint32_t alarm_state;
} power_attrs_t;

typedef struct {   // Analog Output (0x000D): ZBOSS has no implementation, declared here
  zb_uint16_t rev;
  zb_uint8_t desc[24];
  float max, min, pv, res;
  zb_uint8_t oos;
  zb_uint8_t status;
  zb_uint16_t units;
} ao_attrs_t;

typedef struct {   // Analog Input (0x000C): read-only values
  zb_uint16_t rev;
  zb_uint8_t desc[24];
  float pv, res;
  zb_uint8_t oos;
  zb_uint8_t status;
  zb_uint16_t units;
} ai_attrs_t;

typedef struct {   // Binary Input (0x000F)
  zb_uint16_t rev;
  zb_uint8_t desc[24];
  zb_uint8_t oos, pv;   // ZCL bool: 1 byte
  zb_uint8_t status;
} bi_attrs_t;

static zb_zcl_basic_attrs_ext_t s_basic;
static light_attrs_t s_light[2];
static power_attrs_t s_power;

#define ATTR(id, type, access, ptr) {(id), (type), (access), ZB_ZCL_NON_MANUFACTURER_SPECIFIC, (void *) (ptr)}
#define ATTR_END {ZB_ZCL_NULL_ID, 0, 0, ZB_ZCL_NON_MANUFACTURER_SPECIFIC, NULL}
#define ACC_RO ZB_ZCL_ATTR_ACCESS_READ_ONLY
#define ACC_RO_REP (ZB_ZCL_ATTR_ACCESS_READ_ONLY | ZB_ZCL_ATTR_ACCESS_REPORTING)
#define ACC_RW_REP (ZB_ZCL_ATTR_ACCESS_READ_WRITE | ZB_ZCL_ATTR_ACCESS_REPORTING)

#define AO_ATTR_LIST(name, a)                                                                       \
  static zb_zcl_attr_t name[] = {                                                                  \
      ATTR(ZB_ZCL_ATTR_GLOBAL_CLUSTER_REVISION_ID, ZB_ZCL_ATTR_TYPE_U16, ACC_RO, &(a).rev),            \
      ATTR(0x001C, ZB_ZCL_ATTR_TYPE_CHAR_STRING, ACC_RO, (a).desc),                                    \
      ATTR(0x0041, ZB_ZCL_ATTR_TYPE_SINGLE, ACC_RO, &(a).max),                                         \
      ATTR(0x0045, ZB_ZCL_ATTR_TYPE_SINGLE, ACC_RO, &(a).min),                                         \
      ATTR(0x0051, ZB_ZCL_ATTR_TYPE_BOOL, ACC_RO, &(a).oos),                                           \
      ATTR(0x0055, ZB_ZCL_ATTR_TYPE_SINGLE, ACC_RW_REP, &(a).pv),                                      \
      ATTR(0x006A, ZB_ZCL_ATTR_TYPE_SINGLE, ACC_RO, &(a).res),                                         \
      ATTR(0x006F, ZB_ZCL_ATTR_TYPE_8BITMAP, ACC_RO_REP, &(a).status),                                 \
      ATTR(0x0075, ZB_ZCL_ATTR_TYPE_16BIT_ENUM, ACC_RO, &(a).units),                                   \
      ATTR_END}

#define AI_ATTR_LIST(name, a)                                                                       \
  static zb_zcl_attr_t name[] = {                                                                  \
      ATTR(ZB_ZCL_ATTR_GLOBAL_CLUSTER_REVISION_ID, ZB_ZCL_ATTR_TYPE_U16, ACC_RO, &(a).rev),        \
      ATTR(0x001C, ZB_ZCL_ATTR_TYPE_CHAR_STRING, ACC_RO, (a).desc),                                \
      ATTR(0x0051, ZB_ZCL_ATTR_TYPE_BOOL, ACC_RO, &(a).oos),                                       \
      ATTR(0x0055, ZB_ZCL_ATTR_TYPE_SINGLE, ACC_RO_REP, &(a).pv),                                  \
      ATTR(0x006A, ZB_ZCL_ATTR_TYPE_SINGLE, ACC_RO, &(a).res),                                     \
      ATTR(0x006F, ZB_ZCL_ATTR_TYPE_8BITMAP, ACC_RO_REP, &(a).status),                             \
      ATTR(0x0075, ZB_ZCL_ATTR_TYPE_16BIT_ENUM, ACC_RO, &(a).units),                               \
      ATTR_END}

#define BI_ATTR_LIST(name, a)                                                                       \
  static zb_zcl_attr_t name[] = {                                                                  \
      ATTR(ZB_ZCL_ATTR_GLOBAL_CLUSTER_REVISION_ID, ZB_ZCL_ATTR_TYPE_U16, ACC_RO, &(a).rev),            \
      ATTR(0x001C, ZB_ZCL_ATTR_TYPE_CHAR_STRING, ACC_RO, (a).desc),                                    \
      ATTR(0x0051, ZB_ZCL_ATTR_TYPE_BOOL, ACC_RO, &(a).oos),                                           \
      ATTR(0x0055, ZB_ZCL_ATTR_TYPE_BOOL, ACC_RO_REP, &(a).pv),                                        \
      ATTR(0x006F, ZB_ZCL_ATTR_TYPE_8BITMAP, ACC_RO_REP, &(a).status),                                 \
      ATTR_END}

// Analog Output entities, indexed by endpoint - 1 (every endpoint 1..8 has at most one)
static ao_attrs_t s_ao[SLD_EP_COUNT_MAX];
static bi_attrs_t s_bi_charging, s_bi_usb;
#if TWO
static ai_attrs_t s_ai_rail;      // "Light voltage" (v0.4: the DIP switch; hardware-fresh: VM, measured while lit)
static bi_attrs_t s_bi_mismatch;  // v0.4: "Light voltage mismatch"; hardware-fresh: "Supply fault"
#endif
#if BOARD_HAS_FAULT
static bi_attrs_t s_bi_fault;
#endif

// ---- Analog Output cluster handlers (installed by the cluster's init function) ------------------------------------
static void ao_writeback(zb_cb_param_t ep);

static zb_ret_t ao_check(zb_uint16_t attr_id, zb_uint8_t ep, zb_uint8_t *value) {
  ARG_UNUSED(ep);
  if (attr_id == 0x0055) {
    float f;
    memcpy(&f, value, sizeof f);
    if (!isfinite(f)) return RET_OUT_OF_RANGE;
  }
  return RET_OK;
}

static void ao_write_hook(zb_uint8_t ep, zb_uint16_t attr_id, zb_uint8_t *value, zb_uint16_t manuf) {
  ARG_UNUSED(manuf);
  if (attr_id != 0x0055) return;
  float f;
  memcpy(&f, value, sizeof f);
  const float applied = app_ao_written(ep, f);
  if (applied != f) ZB_SCHEDULE_APP_CALLBACK(ao_writeback, ep);   // after the stack stored the raw value
}

static void ao_init_server(void) {
  zb_zcl_add_cluster_handlers(ZB_ZCL_CLUSTER_ID_ANALOG_OUTPUT, ZB_ZCL_CLUSTER_SERVER_ROLE, ao_check, ao_write_hook,
                              NULL);
}

#define AO_CLUSTER(list) \
  {ZB_ZCL_CLUSTER_ID_ANALOG_OUTPUT, ARRAY_SIZE(list), (list), ZB_ZCL_CLUSTER_SERVER_ROLE, ZB_ZCL_MANUF_CODE_INVALID, \
   ao_init_server}
#define BI_CLUSTER(list) ZB_ZCL_CLUSTER_DESC(ZB_ZCL_CLUSTER_ID_BINARY_INPUT, ARRAY_SIZE(list), (list), \
                                             ZB_ZCL_CLUSTER_SERVER_ROLE, ZB_ZCL_MANUF_CODE_INVALID)

// Simple descriptor with exact cluster counts (one anonymous packed type per endpoint)
#define SIMPLE_DESC(name, ep, dev, nin, nout, ...)                                                    \
  static struct {                                                                                    \
    zb_uint8_t endpoint;                                                                             \
    zb_uint16_t app_profile_id;                                                                      \
    zb_uint16_t app_device_id;                                                                       \
    zb_bitfield_t app_device_version : 4;                                                            \
    zb_bitfield_t reserved : 4;                                                                      \
    zb_uint8_t app_input_cluster_count;                                                              \
    zb_uint8_t app_output_cluster_count;                                                             \
    zb_uint16_t app_cluster_list[(nin) + (nout)];                                                    \
  } ZB_PACKED_STRUCT name = {ep, ZB_AF_HA_PROFILE_ID, dev, 1, 0, nin, nout, {__VA_ARGS__}}

#define DEV_DIMMABLE_LIGHT 0x0101
#define DEV_LEVEL_OUTPUT   0x0003   // HA "Level Controllable Output"
#define DEV_SIMPLE_SENSOR  0x000C

#define ENDPOINT(name, ep, clusters, simple, nrep, nlev)                                              \
  ZBOSS_DEVICE_DECLARE_REPORTING_CTX(rep_##name, (nrep));                                            \
  ZBOSS_DEVICE_DECLARE_LEVEL_CONTROL_CTX(lev_##name, (nlev) ? (nlev) : 1);                           \
  ZB_AF_DECLARE_ENDPOINT_DESC(name, ep, ZB_AF_HA_PROFILE_ID, 0, NULL, ARRAY_SIZE(clusters), clusters, \
                              (zb_af_simple_desc_1_1_t *) &(simple), (nrep), rep_##name, (nlev), lev_##name)

// ---- endpoint 1: light A, power, OTA client, Dusk mode, Charging ------------------------------------------------------
ZB_ZCL_DECLARE_BASIC_ATTRIB_LIST_EXT(basic_attrs, &s_basic.zcl_version, &s_basic.app_version, &s_basic.stack_version,
                                     &s_basic.hw_version, s_basic.mf_name, s_basic.model_id, s_basic.date_code,
                                     &s_basic.power_source, s_basic.location_id, &s_basic.ph_env, s_basic.sw_ver);
static zb_uint16_t s_power_rev = ZB_ZCL_POWER_CONFIG_CLUSTER_REVISION_DEFAULT;
static zb_zcl_attr_t power_attrs[] = {
    ATTR(ZB_ZCL_ATTR_GLOBAL_CLUSTER_REVISION_ID, ZB_ZCL_ATTR_TYPE_U16, ACC_RO, &s_power_rev),
    ATTR(ZB_ZCL_ATTR_POWER_CONFIG_BATTERY_VOLTAGE_ID, ZB_ZCL_ATTR_TYPE_U8, ACC_RO_REP, &s_power.voltage),
    ATTR(ZB_ZCL_ATTR_POWER_CONFIG_BATTERY_PERCENTAGE_REMAINING_ID, ZB_ZCL_ATTR_TYPE_U8, ACC_RO_REP, &s_power.remaining),
    ATTR(ZB_ZCL_ATTR_POWER_CONFIG_BATTERY_SIZE_ID, ZB_ZCL_ATTR_TYPE_8BIT_ENUM, ACC_RO, &s_power.size),
    ATTR(ZB_ZCL_ATTR_POWER_CONFIG_BATTERY_QUANTITY_ID, ZB_ZCL_ATTR_TYPE_U8, ACC_RO, &s_power.quantity),
    ATTR(ZB_ZCL_ATTR_POWER_CONFIG_BATTERY_RATED_VOLTAGE_ID, ZB_ZCL_ATTR_TYPE_U8, ACC_RO, &s_power.rated_voltage),
    ATTR(ZB_ZCL_ATTR_POWER_CONFIG_BATTERY_VOLTAGE_MIN_THRESHOLD_ID, ZB_ZCL_ATTR_TYPE_U8, ACC_RO,
         &s_power.voltage_min_threshold),
    ATTR_END};

#define LIGHT_ATTR_LISTS(n, a)                                                                                \
  ZB_ZCL_DECLARE_IDENTIFY_ATTRIB_LIST(identify_attrs_##n, &(a).identify.identify_time);                     \
  ZB_ZCL_DECLARE_GROUPS_ATTRIB_LIST(groups_attrs_##n, &(a).groups.name_support);                            \
  ZB_ZCL_DECLARE_SCENES_ATTRIB_LIST(scenes_attrs_##n, &(a).scenes.scene_count, &(a).scenes.current_scene,   \
                                    &(a).scenes.current_group, &(a).scenes.scene_valid,                     \
                                    &(a).scenes.name_support);                                              \
  ZB_ZCL_DECLARE_ON_OFF_ATTRIB_LIST(on_off_attrs_##n, &(a).on_off.on_off);                                  \
  ZB_ZCL_DECLARE_LEVEL_CONTROL_ATTRIB_LIST(level_attrs_##n, &(a).level.current_level, &(a).level.remaining_time)

LIGHT_ATTR_LISTS(a, s_light[0]);
BI_ATTR_LIST(bi_charging_attrs, s_bi_charging);
AO_ATTR_LIST(ao1_attrs, s_ao[0]);

// The Zigbee FOTA library's OTA Upgrade client attributes (zigbee_fota.c, 15 attributes + terminator). Placing them
// on endpoint 1 instead of the library's own endpoint saves an endpoint (ZBOSS allows 8).
extern zb_zcl_attr_t ota_upgrade_attr_list[];
#define OTA_ATTR_COUNT 16

#define LIGHT_CLUSTERS(n)                                                                                       \
  ZB_ZCL_CLUSTER_DESC(ZB_ZCL_CLUSTER_ID_IDENTIFY, ARRAY_SIZE(identify_attrs_##n), identify_attrs_##n,          \
                      ZB_ZCL_CLUSTER_SERVER_ROLE, ZB_ZCL_MANUF_CODE_INVALID),                                  \
      ZB_ZCL_CLUSTER_DESC(ZB_ZCL_CLUSTER_ID_SCENES, ARRAY_SIZE(scenes_attrs_##n), scenes_attrs_##n,             \
                          ZB_ZCL_CLUSTER_SERVER_ROLE, ZB_ZCL_MANUF_CODE_INVALID),                              \
      ZB_ZCL_CLUSTER_DESC(ZB_ZCL_CLUSTER_ID_GROUPS, ARRAY_SIZE(groups_attrs_##n), groups_attrs_##n,             \
                          ZB_ZCL_CLUSTER_SERVER_ROLE, ZB_ZCL_MANUF_CODE_INVALID),                              \
      ZB_ZCL_CLUSTER_DESC(ZB_ZCL_CLUSTER_ID_ON_OFF, ARRAY_SIZE(on_off_attrs_##n), on_off_attrs_##n,             \
                          ZB_ZCL_CLUSTER_SERVER_ROLE, ZB_ZCL_MANUF_CODE_INVALID),                              \
      ZB_ZCL_CLUSTER_DESC(ZB_ZCL_CLUSTER_ID_LEVEL_CONTROL, ARRAY_SIZE(level_attrs_##n), level_attrs_##n,        \
                          ZB_ZCL_CLUSTER_SERVER_ROLE, ZB_ZCL_MANUF_CODE_INVALID)
#define LIGHT_CLUSTER_IDS                                                                                       \
  ZB_ZCL_CLUSTER_ID_IDENTIFY, ZB_ZCL_CLUSTER_ID_SCENES, ZB_ZCL_CLUSTER_ID_GROUPS, ZB_ZCL_CLUSTER_ID_ON_OFF,     \
      ZB_ZCL_CLUSTER_ID_LEVEL_CONTROL

static zb_zcl_cluster_desc_t ep1_clusters[] = {
    ZB_ZCL_CLUSTER_DESC(ZB_ZCL_CLUSTER_ID_BASIC, ARRAY_SIZE(basic_attrs), basic_attrs, ZB_ZCL_CLUSTER_SERVER_ROLE,
                        ZB_ZCL_MANUF_CODE_INVALID),
    LIGHT_CLUSTERS(a),
    ZB_ZCL_CLUSTER_DESC(ZB_ZCL_CLUSTER_ID_POWER_CONFIG, ARRAY_SIZE(power_attrs), power_attrs,
                        ZB_ZCL_CLUSTER_SERVER_ROLE, ZB_ZCL_MANUF_CODE_INVALID),
    BI_CLUSTER(bi_charging_attrs),
    AO_CLUSTER(ao1_attrs),
    ZB_ZCL_CLUSTER_DESC(ZB_ZCL_CLUSTER_ID_OTA_UPGRADE, OTA_ATTR_COUNT, ota_upgrade_attr_list,
                        ZB_ZCL_CLUSTER_CLIENT_ROLE, ZB_ZCL_MANUF_CODE_INVALID),
};
SIMPLE_DESC(ep1_simple, SLD_EP_LIGHT, DEV_DIMMABLE_LIGHT, 9, 1, ZB_ZCL_CLUSTER_ID_BASIC, LIGHT_CLUSTER_IDS,
            ZB_ZCL_CLUSTER_ID_POWER_CONFIG, ZB_ZCL_CLUSTER_ID_BINARY_INPUT, ZB_ZCL_CLUSTER_ID_ANALOG_OUTPUT,
            ZB_ZCL_CLUSTER_ID_OTA_UPGRADE);
// reportable: on/off, level, battery voltage + %, charging + dusk mode (value + status flags)
ENDPOINT(ep1, SLD_EP_LIGHT, ep1_clusters, ep1_simple, 8, 1);

// ---- endpoint 2: Effect, USB power ------------------------------------------------------------------------------------
AO_ATTR_LIST(ao2_attrs, s_ao[1]);
BI_ATTR_LIST(bi_usb_attrs, s_bi_usb);
static zb_zcl_cluster_desc_t ep2_clusters[] = {AO_CLUSTER(ao2_attrs), BI_CLUSTER(bi_usb_attrs)};
SIMPLE_DESC(ep2_simple, SLD_EP_EFFECT, DEV_LEVEL_OUTPUT, 2, 0, ZB_ZCL_CLUSTER_ID_ANALOG_OUTPUT,
            ZB_ZCL_CLUSTER_ID_BINARY_INPUT);
ENDPOINT(ep2, SLD_EP_EFFECT, ep2_clusters, ep2_simple, 4, 0);

// ---- endpoint 3: Effect speed (+ Driver fault) ------------------------------------------------------------------------
AO_ATTR_LIST(ao3_attrs, s_ao[2]);
#if BOARD_HAS_FAULT
BI_ATTR_LIST(bi_fault_attrs, s_bi_fault);
static zb_zcl_cluster_desc_t ep3_clusters[] = {AO_CLUSTER(ao3_attrs), BI_CLUSTER(bi_fault_attrs)};
SIMPLE_DESC(ep3_simple, SLD_EP_SPEED, DEV_LEVEL_OUTPUT, 2, 0, ZB_ZCL_CLUSTER_ID_ANALOG_OUTPUT,
            ZB_ZCL_CLUSTER_ID_BINARY_INPUT);
ENDPOINT(ep3, SLD_EP_SPEED, ep3_clusters, ep3_simple, 4, 0);
#else
static zb_zcl_cluster_desc_t ep3_clusters[] = {AO_CLUSTER(ao3_attrs)};
SIMPLE_DESC(ep3_simple, SLD_EP_SPEED, DEV_LEVEL_OUTPUT, 1, 0, ZB_ZCL_CLUSTER_ID_ANALOG_OUTPUT);
ENDPOINT(ep3, SLD_EP_SPEED, ep3_clusters, ep3_simple, 2, 0);
#endif

// ---- endpoint 4: Auto-off hours -----------------------------------------------------------------------------------------
AO_ATTR_LIST(ao4_attrs, s_ao[3]);
#if TWO
// PCB: + Light voltage (read-only) and Light voltage mismatch (diagnostic)
AI_ATTR_LIST(ai_rail_attrs, s_ai_rail);
BI_ATTR_LIST(bi_mismatch_attrs, s_bi_mismatch);
static zb_zcl_cluster_desc_t ep4_clusters[] = {
    AO_CLUSTER(ao4_attrs),
    // read-only: no cluster handlers (the prebuilt ZBOSS has no Analog Input implementation to init)
    {ZB_ZCL_CLUSTER_ID_ANALOG_INPUT, ARRAY_SIZE(ai_rail_attrs), ai_rail_attrs, ZB_ZCL_CLUSTER_SERVER_ROLE,
     ZB_ZCL_MANUF_CODE_INVALID, NULL},
    BI_CLUSTER(bi_mismatch_attrs)};
SIMPLE_DESC(ep4_simple, SLD_EP_AUTOOFF, DEV_LEVEL_OUTPUT, 3, 0, ZB_ZCL_CLUSTER_ID_ANALOG_OUTPUT,
            ZB_ZCL_CLUSTER_ID_ANALOG_INPUT, ZB_ZCL_CLUSTER_ID_BINARY_INPUT);
ENDPOINT(ep4, SLD_EP_AUTOOFF, ep4_clusters, ep4_simple, 6, 0);
#else
static zb_zcl_cluster_desc_t ep4_clusters[] = {AO_CLUSTER(ao4_attrs)};
SIMPLE_DESC(ep4_simple, SLD_EP_AUTOOFF, DEV_LEVEL_OUTPUT, 1, 0, ZB_ZCL_CLUSTER_ID_ANALOG_OUTPUT);
ENDPOINT(ep4, SLD_EP_AUTOOFF, ep4_clusters, ep4_simple, 2, 0);
#endif

#define AO_ONLY_EP(n, epid)                                                                                \
  AO_ATTR_LIST(ao##n##_attrs, s_ao[(epid) - 1]);                                                           \
  static zb_zcl_cluster_desc_t ep##n##_clusters[] = {AO_CLUSTER(ao##n##_attrs)};                           \
  SIMPLE_DESC(ep##n##_simple, epid, DEV_LEVEL_OUTPUT, 1, 0, ZB_ZCL_CLUSTER_ID_ANALOG_OUTPUT);              \
  ENDPOINT(ep##n, epid, ep##n##_clusters, ep##n##_simple, 2, 0)

#if TWO
// ---- endpoint 5: light B + Effect B; 6, 7: string types; 8: wiring ---------------------------------------------------------
LIGHT_ATTR_LISTS(b, s_light[1]);
AO_ATTR_LIST(ao5_attrs, s_ao[4]);
static zb_zcl_cluster_desc_t ep5_clusters[] = {LIGHT_CLUSTERS(b), AO_CLUSTER(ao5_attrs)};
SIMPLE_DESC(ep5_simple, SLD_EP_LIGHT_B, DEV_DIMMABLE_LIGHT, 6, 0, LIGHT_CLUSTER_IDS, ZB_ZCL_CLUSTER_ID_ANALOG_OUTPUT);
ENDPOINT(ep5, SLD_EP_LIGHT_B, ep5_clusters, ep5_simple, 4, 1);

AO_ONLY_EP(6, SLD_EP_CELLS);           // one string type for both outputs
AO_ONLY_EP(7, SLD_EP_WIRING);
AO_ONLY_EP(8, SLD_EP_USB_LIMIT_PCB);
#else
// ---- endpoint 5 (one-output boards): USB input limit ------------------------------------------------------------------
AO_ONLY_EP(5, SLD_EP_USB_LIMIT);
#endif

ZB_AF_START_DECLARE_ENDPOINT_LIST(s_ep_list)
&ep1, &ep2, &ep3, &ep4,
    &ep5,
#if TWO
    &ep6, &ep7, &ep8,
#endif
ZB_AF_FINISH_DECLARE_ENDPOINT_LIST;
ZBOSS_DECLARE_DEVICE_CTX(s_device_ctx, s_ep_list, ARRAY_SIZE(s_ep_list));
BUILD_ASSERT(ARRAY_SIZE(s_ep_list) <= SLD_EP_COUNT_MAX, "ZBOSS supports 8 endpoints");

// ---- attribute init -----------------------------------------------------------------------------------------------
static void zcl_str(zb_char_t *dst, size_t n, const char *s) { sld_zcl_string((uint8_t *) dst, n, s); }

static void ao_init(uint8_t ep, float value) {
  const sld_ao_def_t *d = sld_ao_def(ep, BOARD_OUTPUTS);
  ao_attrs_t *a = &s_ao[ep - 1];
  a->rev = 1;
  sld_zcl_string(a->desc, sizeof a->desc, d->desc);
  a->min = d->min;
  a->max = d->max;
  a->res = d->res;
  a->units = d->units;
  a->pv = value;
}

static void bi_init(bi_attrs_t *b, const char *desc) {
  b->rev = 1;
  sld_zcl_string(b->desc, sizeof b->desc, desc);
}

static void attrs_init(void) {
  s_basic.zcl_version = ZB_ZCL_VERSION;
  s_basic.app_version = (sld_ota_file_version(APP_VERSION_STRING) >> 16) & 0xFF;
  s_basic.stack_version = 0x50;
  s_basic.hw_version = CONFIG_ZIGBEE_FOTA_HW_VERSION;
  zcl_str(s_basic.mf_name, sizeof s_basic.mf_name, CONFIG_SLD_MANUFACTURER);
  zcl_str(s_basic.model_id, sizeof s_basic.model_id, CONFIG_SLD_MODEL_ID);
  zcl_str(s_basic.date_code, sizeof s_basic.date_code, "");
  s_basic.power_source = IS_ENABLED(CONFIG_SLD_SLEEPY) ? ZB_ZCL_BASIC_POWER_SOURCE_BATTERY
                                                       : ZB_ZCL_BASIC_POWER_SOURCE_DC_SOURCE;
  zcl_str(s_basic.location_id, sizeof s_basic.location_id, "");
  s_basic.ph_env = ZB_ZCL_BASIC_ENV_UNSPECIFIED;
  zcl_str(s_basic.sw_ver, sizeof s_basic.sw_ver, APP_VERSION_STRING);

  for (int o = 0; o < BOARD_OUTPUTS; o++) {
    light_attrs_t *l = &s_light[o];
    l->identify.identify_time = ZB_ZCL_IDENTIFY_IDENTIFY_TIME_DEFAULT_VALUE;
    l->on_off.on_off = ZB_FALSE;   // always boots off
    l->level.current_level = g.out[o].level;
    l->level.remaining_time = ZB_ZCL_LEVEL_CONTROL_REMAINING_TIME_DEFAULT_VALUE;
  }

  s_power.voltage = 0;
  s_power.remaining = 0xFF;   // unknown until the first reading
  s_power.size = ZB_ZCL_POWER_CONFIG_BATTERY_SIZE_OTHER;
  s_power.quantity = 1;
  s_power.rated_voltage = 37;   // 3.7 V LiPo, 100 mV units
  s_power.voltage_min_threshold = 33;

  ao_init(SLD_EP_EFFECT, g.out[0].effect);
  ao_init(SLD_EP_SPEED, g.speed);
  ao_init(SLD_EP_AUTOOFF, g.autooff_h);
  bi_init(&s_bi_usb, "USB power");
  bi_init(&s_bi_charging, "Charging");
#if BOARD_HAS_FAULT
  bi_init(&s_bi_fault, "Driver fault");
#endif
  ao_init(SLD_EP_DUSK, g.dusk);
#if TWO
  ao_init(SLD_EP_EFFECT_B, g.out[1].effect);
  ao_init(SLD_EP_CELLS, g.cells);
  ao_init(SLD_EP_WIRING, g.wiring);
  ao_init(SLD_EP_USB_LIMIT_PCB, g.vbus_limit_ma);
  s_ai_rail.rev = 1;
  sld_zcl_string(s_ai_rail.desc, sizeof s_ai_rail.desc, "Light voltage");
  s_ai_rail.res = 0.01f;
  s_ai_rail.units = SLD_UNITS_VOLTS;
#if BOARD_HAS_SUPPLY
  s_ai_rail.pv = supply_vm();
  bi_init(&s_bi_mismatch, "Supply fault");   // over- / under-voltage trip or a failed start (cleared by a good start)
  s_bi_mismatch.pv = false;
#else
  s_ai_rail.pv = sld_rail_volts(g.rail);
  bi_init(&s_bi_mismatch, "Light voltage mismatch");
  s_bi_mismatch.pv = sld_type_match(g.cells, g.rail) != SLD_MATCH_OK;
#endif
#else
  ao_init(SLD_EP_USB_LIMIT, g.vbus_limit_ma);
#endif
}

// ---- ZBOSS-thread helpers -----------------------------------------------------------------------------------------
static void ao_writeback(zb_cb_param_t ep) {
  float v = 0;
  switch ((uint8_t) ep) {
    case SLD_EP_EFFECT: v = g.out[0].effect; break;
    case SLD_EP_SPEED: v = g.speed; break;
    case SLD_EP_AUTOOFF: v = g.autooff_h; break;
#if TWO
    case SLD_EP_EFFECT_B: v = g.out[1].effect; break;
    case SLD_EP_CELLS: v = g.cells; break;
    case SLD_EP_WIRING: v = g.wiring; break;
    case SLD_EP_USB_LIMIT_PCB: v = g.vbus_limit_ma; break;
#endif
    case SLD_EP_DUSK: v = g.dusk; break;
#if !(TWO)
    case SLD_EP_USB_LIMIT: v = g.vbus_limit_ma; break;
#endif
    default: return;
  }
  ZB_ZCL_SET_ATTRIBUTE((uint8_t) ep, ZB_ZCL_CLUSTER_ID_ANALOG_OUTPUT, ZB_ZCL_CLUSTER_SERVER_ROLE, 0x0055,
                       (zb_uint8_t *) &v, ZB_FALSE);
}

static void set_onoff_cb(zb_cb_param_t p) {
  const int o = (int) (p >> 1);
  zb_uint8_t on = p & 1;
  ZB_ZCL_SET_ATTRIBUTE(sld_light_ep(o), ZB_ZCL_CLUSTER_ID_ON_OFF, ZB_ZCL_CLUSTER_SERVER_ROLE,
                       ZB_ZCL_ATTR_ON_OFF_ON_OFF_ID, &on, ZB_FALSE);
}

void zigbee_set_onoff(int o, bool on) { zigbee_schedule_callback(set_onoff_cb, ((zb_cb_param_t) o << 1) | on); }

static bool s_ota_busy;
static void set_poll_cb(zb_cb_param_t on) {
#if CONFIG_SLD_SLEEPY
  if (s_ota_busy) return;
  zb_zdo_pim_set_long_poll_interval(on ? CONFIG_SLD_POLL_ON_MS : CONFIG_SLD_POLL_OFF_MS);
#endif
}
void zigbee_set_poll(bool lights_on) { zigbee_schedule_callback(set_poll_cb, lights_on); }

static void factory_reset_cb(zb_cb_param_t p) {
  ARG_UNUSED(p);
  LOG_WRN("factory reset: leaving the network");
  zb_bdb_reset_via_local_action(0);
}
void zigbee_factory_reset(void) { zigbee_schedule_callback(factory_reset_cb, 0); }

static power_status_t s_pending;
static K_MUTEX_DEFINE(s_pending_lock);

static void report_power_cb(zb_cb_param_t p) {
  ARG_UNUSED(p);
  power_status_t s;
  k_mutex_lock(&s_pending_lock, K_FOREVER);
  s = s_pending;
  k_mutex_unlock(&s_pending_lock);
  if (s.pmic) {
    zb_uint8_t v = sld_zcl_battery_voltage(s.vbat);
    zb_uint8_t pct = sld_zcl_battery_percent(s.soc);
    ZB_ZCL_SET_ATTRIBUTE(SLD_EP_LIGHT, ZB_ZCL_CLUSTER_ID_POWER_CONFIG, ZB_ZCL_CLUSTER_SERVER_ROLE,
                         ZB_ZCL_ATTR_POWER_CONFIG_BATTERY_VOLTAGE_ID, &v, ZB_FALSE);
    ZB_ZCL_SET_ATTRIBUTE(SLD_EP_LIGHT, ZB_ZCL_CLUSTER_ID_POWER_CONFIG, ZB_ZCL_CLUSTER_SERVER_ROLE,
                         ZB_ZCL_ATTR_POWER_CONFIG_BATTERY_PERCENTAGE_REMAINING_ID, &pct, ZB_FALSE);
  }
  zb_uint8_t b = s.vbus;
  ZB_ZCL_SET_ATTRIBUTE(SLD_EP_USB, ZB_ZCL_CLUSTER_ID_BINARY_INPUT, ZB_ZCL_CLUSTER_SERVER_ROLE, 0x0055, &b, ZB_FALSE);
  b = s.charging;
  ZB_ZCL_SET_ATTRIBUTE(SLD_EP_CHARGING, ZB_ZCL_CLUSTER_ID_BINARY_INPUT, ZB_ZCL_CLUSTER_SERVER_ROLE, 0x0055, &b,
                       ZB_FALSE);
  // StatusFlags bit 1 (FAULT): the nPM1300 charger stopped on an error (safety timer, battery or thermal fault)
  b = s.pmic && s.charger_err ? 0x02 : 0x00;
  ZB_ZCL_SET_ATTRIBUTE(SLD_EP_CHARGING, ZB_ZCL_CLUSTER_ID_BINARY_INPUT, ZB_ZCL_CLUSTER_SERVER_ROLE, 0x006F, &b,
                       ZB_FALSE);
#if BOARD_HAS_FAULT
  b = s.fault;
  ZB_ZCL_SET_ATTRIBUTE(SLD_EP_FAULT, ZB_ZCL_CLUSTER_ID_BINARY_INPUT, ZB_ZCL_CLUSTER_SERVER_ROLE, 0x0055, &b,
                       ZB_FALSE);
#endif
}

static void report_rail_cb(zb_cb_param_t p) {
  ARG_UNUSED(p);
#if TWO
#if BOARD_HAS_SUPPLY
  float v = roundf(supply_vm() * 100) / 100;
  zb_uint8_t m = supply_fault();
#else
  float v = sld_rail_volts(g.rail);
  zb_uint8_t m = sld_type_match(g.cells, g.rail) != SLD_MATCH_OK;
#endif
  ZB_ZCL_SET_ATTRIBUTE(SLD_EP_RAIL, ZB_ZCL_CLUSTER_ID_ANALOG_INPUT, ZB_ZCL_CLUSTER_SERVER_ROLE, 0x0055,
                       (zb_uint8_t *) &v, ZB_FALSE);
  ZB_ZCL_SET_ATTRIBUTE(SLD_EP_MISMATCH, ZB_ZCL_CLUSTER_ID_BINARY_INPUT, ZB_ZCL_CLUSTER_SERVER_ROLE, 0x0055, &m,
                       ZB_FALSE);
#endif
}

void zigbee_report_rail(void) { zigbee_schedule_callback(report_rail_cb, 0); }

void zigbee_report_power(const power_status_t *s) {
  k_mutex_lock(&s_pending_lock, K_FOREVER);
  s_pending = *s;
  k_mutex_unlock(&s_pending_lock);
  zigbee_schedule_callback(report_power_cb, 0);
}

// ---- ZCL callbacks ------------------------------------------------------------------------------------------------
static int out_of_light_ep(uint8_t ep) { return (BOARD_OUTPUTS > 1 && ep == SLD_EP_LIGHT_B) ? 1 : 0; }

static void zcl_device_cb(zb_cb_param_t bufid) {
  zb_zcl_device_callback_param_t *p = ZB_BUF_GET_PARAM(bufid, zb_zcl_device_callback_param_t);
  p->status = RET_OK;
  switch (p->device_cb_id) {
    case ZB_ZCL_OTA_UPGRADE_VALUE_CB_ID:
      zigbee_fota_zcl_cb(bufid);
      break;
    case ZB_ZCL_LEVEL_CONTROL_SET_VALUE_CB_ID: {
      const zb_uint8_t l = p->cb_param.level_control_set_value_param.new_value;
      ZB_ZCL_SET_ATTRIBUTE(p->endpoint, ZB_ZCL_CLUSTER_ID_LEVEL_CONTROL, ZB_ZCL_CLUSTER_SERVER_ROLE,
                           ZB_ZCL_ATTR_LEVEL_CONTROL_CURRENT_LEVEL_ID, (zb_uint8_t *) &l, ZB_FALSE);
      app_level_changed(out_of_light_ep(p->endpoint), l);
    } break;
    case ZB_ZCL_SET_ATTR_VALUE_CB_ID: {
      const zb_zcl_set_attr_value_param_t *a = &p->cb_param.set_attr_value_param;
      if (a->cluster_id == ZB_ZCL_CLUSTER_ID_ON_OFF && a->attr_id == ZB_ZCL_ATTR_ON_OFF_ON_OFF_ID) {
        app_on_changed(out_of_light_ep(p->endpoint), a->values.data8);
      } else if (a->cluster_id == ZB_ZCL_CLUSTER_ID_LEVEL_CONTROL &&
                 a->attr_id == ZB_ZCL_ATTR_LEVEL_CONTROL_CURRENT_LEVEL_ID) {
        app_level_changed(out_of_light_ep(p->endpoint), (uint8_t) a->values.data16);
      } else {
        p->status = RET_NOT_IMPLEMENTED;
      }
    } break;
    case ZB_ZCL_IDENTIFY_EFFECT_CB_ID:
      switch (p->cb_param.identify_effect_value_param.effect_id) {
        case 0xFF: app_identify_stop(); break;   // stop effect
        case 0xFE: break;                        // finish: let the 3 flashes finish
        default: app_flash("trigger effect"); break;
      }
      break;
    default:
      p->status = RET_NOT_IMPLEMENTED;
      break;
  }
}

static void identify_cb(zb_cb_param_t start) {
  if (start) app_flash("identify");
}

// ---- OTA ------------------------------------------------------------------------------------------------------------
static void ota_poll_cb(zb_cb_param_t busy) {
#if CONFIG_SLD_SLEEPY
  s_ota_busy = busy;
  zb_zdo_pim_set_long_poll_interval(busy ? 100 : (app_any_on() ? CONFIG_SLD_POLL_ON_MS : CONFIG_SLD_POLL_OFF_MS));
#endif
}

static void ota_evt(const struct zigbee_fota_evt *evt) {
  switch (evt->id) {
    case ZIGBEE_FOTA_EVT_PROGRESS:
      if (!s_ota_busy) {
        LOG_WRN("OTA download started");
        ota_poll_cb(1);   // already in the ZBOSS thread
      }
      break;
    case ZIGBEE_FOTA_EVT_FINISHED:
      LOG_WRN("OTA finished: rebooting into the new image");
      power_up_unused_ram();
#if BOARD_HAS_SUPPLY
      supply_shutdown();   // VM off and the "lit" flag cleared: an OTA reboot is not a brown-out
#endif
      sys_reboot(SYS_REBOOT_COLD);
      break;
    case ZIGBEE_FOTA_EVT_ERROR:
      LOG_ERR("OTA transfer failed");
      ota_poll_cb(0);
      break;
    default:
      break;
  }
}

// ---- signals --------------------------------------------------------------------------------------------------------
static void set_manuf_code_cb(zb_ret_t status) { ARG_UNUSED(status); }

void zboss_signal_handler(zb_cb_param_t bufid) {
  zb_zdo_app_signal_hdr_t *hdr = NULL;
  const zb_zdo_app_signal_type_t sig = zb_get_app_signal(bufid, &hdr);
  const zb_ret_t status = ZB_GET_APP_SIGNAL_STATUS(bufid);

  zigbee_fota_signal_handler(bufid);
  switch (sig) {
    case ZB_BDB_SIGNAL_DEVICE_FIRST_START:
    case ZB_BDB_SIGNAL_DEVICE_REBOOT:
    case ZB_BDB_SIGNAL_STEERING:
      ZB_ERROR_CHECK(zigbee_default_signal_handler(bufid));
      if (status == RET_OK && ZB_JOINED()) {
        if (!g.joined) LOG_INF("joined: PAN 0x%04x, channel %d", ZB_PIBCACHE_PAN_ID(), zb_get_current_channel());
        if (!g.joined && sig == ZB_BDB_SIGNAL_STEERING) app_flash("joined");
        g.joined = true;
        app_pairing_led(false);
        set_poll_cb(app_any_on());
        zb_set_node_descriptor_manufacturer_code_req(CONFIG_ZIGBEE_FOTA_MANUFACTURER_ID, set_manuf_code_cb);
      } else {
        g.joined = false;
        app_pairing_led(true);   // searching: zigbee_default_signal_handler keeps retrying network steering
      }
      break;
    case ZB_ZDO_SIGNAL_LEAVE:
      g.joined = false;
      app_pairing_led(true);
      ZB_ERROR_CHECK(zigbee_default_signal_handler(bufid));
      break;
    default:
      ZB_ERROR_CHECK(zigbee_default_signal_handler(bufid));
      break;
  }
  if (bufid) zb_buf_free(bufid);
}

void zigbee_start(void) {
  if (!boot_is_img_confirmed()) boot_write_img_confirmed();
  attrs_init();
  ZB_ZCL_REGISTER_DEVICE_CB(zcl_device_cb);
  ZB_AF_REGISTER_DEVICE_CTX(&s_device_ctx);
  for (int o = 0; o < BOARD_OUTPUTS; o++) {
    ZB_ZCL_SET_ATTRIBUTE(sld_light_ep(o), ZB_ZCL_CLUSTER_ID_LEVEL_CONTROL, ZB_ZCL_CLUSTER_SERVER_ROLE,
                         ZB_ZCL_ATTR_LEVEL_CONTROL_CURRENT_LEVEL_ID, (zb_uint8_t *) &s_light[o].level.current_level,
                         ZB_FALSE);
    ZB_AF_SET_IDENTIFY_NOTIFICATION_HANDLER(sld_light_ep(o), identify_cb);
  }
  zigbee_fota_init(ota_evt);
  zb_set_ed_timeout(ED_AGING_TIMEOUT_64MIN);
  zigbee_configure_sleepy_behavior(IS_ENABLED(CONFIG_SLD_SLEEPY));
#if CONFIG_SLD_SLEEPY
  zb_zdo_pim_set_long_poll_interval(CONFIG_SLD_POLL_OFF_MS);
#endif
  app_pairing_led(true);
  zigbee_enable();
}
