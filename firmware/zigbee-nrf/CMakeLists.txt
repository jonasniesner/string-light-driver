# String Light Driver, Zigbee firmware for the Seeed XIAO nRF54LM20A (nRF Connect SDK + Zigbee R23 add-on).
# Build with ./build.sh <variant> (README "Build"); the board definition lives in boards/ (BOARD_ROOT).
cmake_minimum_required(VERSION 3.20.0)
find_package(Zephyr REQUIRED HINTS $ENV{ZEPHYR_BASE})
project(string_light_driver_zigbee_nrf)

target_include_directories(app PRIVATE lib/include src)
target_sources(app PRIVATE
  lib/src/fx.c lib/src/light.c lib/src/autooff.c lib/src/battery.c lib/src/route.c lib/src/zattr.c lib/src/dusk.c lib/src/protect.c lib/src/drive.c lib/src/supply.c
  src/main.c src/board.c src/power.c src/zigbee.c src/settings.c src/zboss_mem.c)

# hardware-fresh light supply (TPS2116 + TPS63070 with a firmware trim)
if(CONFIG_SLD_VARIANT_PCB_FRESH)
  target_sources(app PRIVATE src/supply.c)
endif()

# Battery model for the nRF Fuel Gauge (src/power.c). Default: the example LiPo model shipped with the nRF Connect
# SDK's nPM13xx fuel gauge sample; point CONFIG_SLD_BATTERY_MODEL at a model made for your cell (nPM PowerUP).
if(CONFIG_SLD_FUEL_GAUGE)
  if(CONFIG_SLD_BATTERY_MODEL STREQUAL "")
    set(SLD_MODEL ${ZEPHYR_NRF_MODULE_DIR}/samples/pmic/native/npm13xx_fuel_gauge/src/battery_model.inc)
  else()
    set(SLD_MODEL ${CONFIG_SLD_BATTERY_MODEL})
  endif()
  target_compile_definitions(app PRIVATE SLD_BATTERY_MODEL_INC="${SLD_MODEL}")
endif()

# zb_memconfig in the prebuilt ZBOSS is plain ELF: keep our memory-config globals out of LTO (as the add-on samples)
if(CONFIG_LTO)
  set_source_files_properties(src/zboss_mem.c PROPERTIES COMPILE_OPTIONS -fno-lto)
endif()
