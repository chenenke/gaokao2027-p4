idf_component_register(
  SRCS "main.c" "board.c" "display.c" "touch.c" "wifi_mgr.c"
       "study_store.c" "content_client.c" "ui.c"
  INCLUDE_DIRS "."
  REQUIRES esp_lcd_jd9165
           fonts
           lvgl__lvgl
           esp_lvgl_port
           esp_lcd_touch_gt911
           esp_lcd
           esp_driver_i2c
           esp_driver_gpio
           esp_hw_support
           esp_wifi
           esp_netif
           esp_event
           esp_timer
           esp_http_client
           cjson
           nvs_flash
           lwip
           esp_system
)
