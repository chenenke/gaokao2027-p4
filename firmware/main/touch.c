#include "touch.h"
#include "board.h"
#include "esp_lcd_touch_gt911.h"
#include "esp_lvgl_port.h"
#include "driver/i2c_master.h"
#include "esp_log.h"
#include "esp_check.h"

static const char *TAG = "touch";

esp_err_t touch_init(lv_display_t *disp)
{
    i2c_master_bus_config_t bus_cfg = {
        .clk_source = I2C_CLK_SRC_DEFAULT,
        .i2c_port = BOARD_I2C_TOUCH_PORT,
        .sda_io_num = BOARD_I2C_SDA_GPIO,
        .scl_io_num = BOARD_I2C_SCL_GPIO,
        .glitch_ignore_cnt = 7,
        .flags.enable_internal_pullup = false,
    };
    i2c_master_bus_handle_t bus = NULL;
    ESP_RETURN_ON_ERROR(i2c_new_master_bus(&bus_cfg, &bus), TAG, "i2c bus");

    uint8_t addr = 0x5D;
    if (i2c_master_probe(bus, 0x5D, 50) != ESP_OK) {
        if (i2c_master_probe(bus, 0x14, 50) == ESP_OK) addr = 0x14;
        else {
            ESP_LOGE(TAG, "GT911 not found at 0x5D or 0x14");
            return ESP_ERR_NOT_FOUND;
        }
    }
    ESP_LOGI(TAG, "GT911 detected at 0x%02X", addr);

    const esp_lcd_panel_io_i2c_config_t io_cfg = {
        .dev_addr = addr,
        .scl_speed_hz = BOARD_I2C_TOUCH_HZ,
        .control_phase_bytes = 1,
        .dc_bit_offset = 0,
        .lcd_cmd_bits = 16,
        .flags.disable_control_phase = 1,
    };
    esp_lcd_panel_io_handle_t tp_io = NULL;
    ESP_RETURN_ON_ERROR(esp_lcd_new_panel_io_i2c(bus, &io_cfg, &tp_io), TAG, "touch io");

    const esp_lcd_touch_config_t tp_cfg = {
        .x_max = BOARD_LCD_H_RES,
        .y_max = BOARD_LCD_V_RES,
        .rst_gpio_num = GPIO_NUM_NC,
        .int_gpio_num = GPIO_NUM_NC,
        .levels = { .reset = 0, .interrupt = 0 },
        .flags = { .swap_xy = 0, .mirror_x = 0, .mirror_y = 0 },
    };
    esp_lcd_touch_handle_t tp = NULL;
    ESP_RETURN_ON_ERROR(esp_lcd_touch_new_i2c_gt911(tp_io, &tp_cfg, &tp), TAG, "gt911");

    const lvgl_port_touch_cfg_t lv_tp = { .disp = disp, .handle = tp };
    if (!lvgl_port_add_touch(&lv_tp)) return ESP_FAIL;
    ESP_LOGI(TAG, "GT911 touch attached to LVGL");
    return ESP_OK;
}
