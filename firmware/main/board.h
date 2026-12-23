/* board.h -- Waveshare ESP32-P4-Nano + W700BH018I-30Z (7" 1024x600 MIPI-DSI)
 *
 * Proven display constants on the W700 7-inch panel:
 *   DPI 48 MHz (IDF 6.1 exact clock, no hfp compensation),
 *   DSI 2 lanes x 400 Mbps (bandwidth floor 48*16/2 = 384 Mbps),
 *   JD9165BA init sequence from the vendor's esp_lcd_jd9165 component,
 *   GT911 on I2C0 GPIO7/8, backlight on the Nano's I2C LDO 0x45/0x96.
 */
#pragma once
#include <stdint.h>
#include "esp_err.h"
#include "driver/i2c_types.h"

#define BOARD_LCD_H_RES        1024
#define BOARD_LCD_V_RES        600
#define BOARD_DPI_FREQ_MHZ     48
#define BOARD_DSI_LANE_MBPS    400
#define BOARD_LCD_RST_GPIO     23

#define BOARD_I2C_SDA_GPIO     7
#define BOARD_I2C_SCL_GPIO     8
#define BOARD_I2C_TOUCH_PORT   I2C_NUM_0
#define BOARD_I2C_TOUCH_HZ     400000
#define BOARD_I2C_LDO_PORT     I2C_NUM_1
#define BOARD_I2C_LDO_HZ       100000

#define BOARD_LDO_ADDR         0x45
#define BOARD_BACKLIGHT_REG    0x96
#define BOARD_BACKLIGHT_LEVEL  230

/* 2027 Gaokao starts on 2027-06-07 (Beijing time, UTC+8). */
#define GAOKAO_YEAR   2027
#define GAOKAO_MONTH  6
#define GAOKAO_DAY    7
#define BEIJING_UTC_OFFSET  (8 * 3600)

esp_err_t board_init_ldo(void);
void board_set_backlight(uint8_t level);
