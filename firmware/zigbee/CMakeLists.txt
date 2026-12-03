# String lights, Zigbee build (ESP-IDF + esp-zigbee-sdk 2.x). See README.md.
cmake_minimum_required(VERSION 3.16)
include($ENV{IDF_PATH}/tools/cmake/project.cmake)
set(COMPONENTS main)
project(string-lights-zigbee)
