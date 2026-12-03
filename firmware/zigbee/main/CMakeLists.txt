idf_component_register(SRCS "main.c" "board.c" "effects.c" "ota_file_parser.c"
                       PRIV_INCLUDE_DIRS "."
                       PRIV_REQUIRES nvs_flash esp_pm esp_driver_gpio esp_driver_ledc esp_timer esp_hw_support app_update esp_adc)
