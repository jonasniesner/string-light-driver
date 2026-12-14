# Unit tests of the hardware-independent modules (lib/): ztest on native_sim. Run with twister (README "Tests").
cmake_minimum_required(VERSION 3.20.0)
find_package(Zephyr REQUIRED HINTS $ENV{ZEPHYR_BASE})
project(sld_unit)

set(LIB ${CMAKE_CURRENT_SOURCE_DIR}/../../lib)
target_include_directories(app PRIVATE ${LIB}/include)
target_sources(app PRIVATE
  ${LIB}/src/fx.c ${LIB}/src/light.c ${LIB}/src/autooff.c ${LIB}/src/battery.c ${LIB}/src/route.c ${LIB}/src/zattr.c ${LIB}/src/dusk.c ${LIB}/src/protect.c ${LIB}/src/drive.c ${LIB}/src/supply.c
  src/test_fx.c src/test_light.c src/test_autooff.c src/test_battery.c src/test_route.c src/test_zattr.c src/test_dusk.c src/test_protect.c src/test_drive.c src/test_supply.c)
