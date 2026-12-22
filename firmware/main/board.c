#include "board.h"
#include "driver/i2c_master.h"
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "esp_check.h"

static const char *TAG = "board";
static i2c_master_bus_handle_t s_ldo_bus = NULL;
static i2c_master_dev_handle_t s_ldo_dev = NULL;

static esp_err_t ldo_write(uint8_t reg, uint8_t val)
{
    if (!s_ldo_dev) return ESP_ERR_INVALID_STATE;
    uint8_t buf[2] = { reg, val };
    return i2c_master_transmit(s_ldo_dev, buf, sizeof(buf), 200);
}

esp_err_t board_init_ldo(void)
{
    if (s_ldo_dev) return ESP_OK;
    i2c_master_bus_config_t cfg = {
        .clk_source = I2C_CLK_SRC_DEFAULT,
        .i2c_port = BOARD_I2C_LDO_PORT,
        .sda_io_num = BOARD_I2C_SDA_GPIO,
        .scl_io_num = BOARD_I2C_SCL_GPIO,
        .glitch_ignore_cnt = 7,
        .flags.enable_internal_pullup = false,
    };
    ESP_RETURN_ON_ERROR(i2c_new_master_bus(&cfg, &s_ldo_bus), TAG, "ldo i2c bus");
    i2c_device_config_t dev = {
        .dev_addr_length = I2C_ADDR_BIT_LEN_7,
        .device_address = BOARD_LDO_ADDR,
        .scl_speed_hz = BOARD_I2C_LDO_HZ,   /* Nano's LDO NACKs at 400 kHz */
    };
    ESP_RETURN_ON_ERROR(i2c_master_bus_add_device(s_ldo_bus, &dev, &s_ldo_dev), TAG, "ldo dev");

    /* Same power-up sequence as Waveshare's esp_lcd_dsi driver (B_w700_7c). */
    ldo_write(0xc0, 0x01);
    ldo_write(0xc2, 0x01);
    ldo_write(0xac, 0x01);
    ldo_write(0xab, 0x00);
    ldo_write(0xaa, 0x01);
    ldo_write(0xad, 0x01);
    vTaskDelay(pdMS_TO_TICKS(1000));
    ESP_LOGI(TAG, "Nano I2C LDO power sequence done");
    return ESP_OK;
}

void board_set_backlight(uint8_t level)
{
    esp_err_t e = ldo_write(BOARD_BACKLIGHT_REG, level);
    if (e != ESP_OK) ESP_LOGW(TAG, "backlight write failed: %s", esp_err_to_name(e));
}
