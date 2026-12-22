#include "display.h"
#include "board.h"
#include "esp_lcd_jd9165.h"
#include "esp_lcd_mipi_dsi.h"
#include "esp_lcd_panel_ops.h"
#include "esp_ldo_regulator.h"
#include "esp_lvgl_port.h"
#include "esp_log.h"
#include "esp_check.h"

static const char *TAG = "display";
static lv_display_t *s_lv_disp = NULL;
static esp_lcd_panel_io_handle_t s_io = NULL;
static esp_lcd_panel_handle_t s_panel = NULL;

lv_display_t *display_get_lv(void) { return s_lv_disp; }

static void enable_dsi_phy_power(void)
{
    esp_ldo_channel_handle_t ldo = NULL;
    esp_ldo_channel_config_t cfg = {
        .chan_id = 3,               /* LDO_VO3 -> VDD_MIPI_DPHY */
        .voltage_mv = 2500,
    };
    ESP_ERROR_CHECK(esp_ldo_acquire_channel(&cfg, &ldo));
    ESP_LOGI(TAG, "MIPI DSI PHY powered (LDO3 2500mV)");
}

esp_err_t display_init(void)
{
    ESP_RETURN_ON_ERROR(board_init_ldo(), TAG, "board LDO");
    enable_dsi_phy_power();
    board_set_backlight(0);

    esp_lcd_dsi_bus_config_t bus_cfg = {
        .bus_id = 0,
        .num_data_lanes = 2,
        .phy_clk_src = 0,
        .lane_bit_rate_mbps = BOARD_DSI_LANE_MBPS,   /* 400 */
    };
    esp_lcd_dsi_bus_handle_t dsi_bus = NULL;
    ESP_RETURN_ON_ERROR(esp_lcd_new_dsi_bus(&bus_cfg, &dsi_bus), TAG, "dsi bus");

    esp_lcd_dbi_io_config_t dbi_cfg = {
        .virtual_channel = 0,
        .lcd_cmd_bits = 8,
        .lcd_param_bits = 8,
    };
    ESP_RETURN_ON_ERROR(esp_lcd_new_panel_io_dbi(dsi_bus, &dbi_cfg, &s_io), TAG, "dbi io");

    esp_lcd_dpi_panel_config_t dpi_cfg = {
        .dpi_clk_src = MIPI_DSI_DPI_CLK_SRC_DEFAULT,
        .dpi_clock_freq_mhz = BOARD_DPI_FREQ_MHZ,    /* 48 */
        .virtual_channel = 0,
        .in_color_format = LCD_COLOR_FMT_RGB565,
        .out_color_format = LCD_COLOR_FMT_RGB565,
        .num_fbs = 1,
        .video_timing = {
            .h_size = BOARD_LCD_H_RES,
            .v_size = BOARD_LCD_V_RES,
            .hsync_back_porch = 136,
            .hsync_pulse_width = 24,
            .hsync_front_porch = 160,
            .vsync_back_porch = 21,
            .vsync_pulse_width = 2,
            .vsync_front_porch = 12,
        },
    };
    jd9165_vendor_config_t vendor_cfg = {
        .mipi_config = {
            .dsi_bus = dsi_bus,
            .dpi_config = &dpi_cfg,
        },
    };
    const esp_lcd_panel_dev_config_t panel_cfg = {
        .reset_gpio_num = BOARD_LCD_RST_GPIO,
        .rgb_ele_order = LCD_RGB_ELEMENT_ORDER_RGB,
        .bits_per_pixel = 16,
        .vendor_config = &vendor_cfg,
    };
    ESP_RETURN_ON_ERROR(esp_lcd_new_panel_jd9165(s_io, &panel_cfg, &s_panel), TAG, "jd9165 panel");
    ESP_RETURN_ON_ERROR(esp_lcd_dpi_panel_enable_dma2d(s_panel), TAG, "dma2d");
    ESP_RETURN_ON_ERROR(esp_lcd_panel_reset(s_panel), TAG, "panel reset");
    ESP_RETURN_ON_ERROR(esp_lcd_panel_init(s_panel), TAG, "panel init");
    ESP_RETURN_ON_ERROR(esp_lcd_panel_disp_on_off(s_panel, true), TAG, "disp on");
    board_set_backlight(BOARD_BACKLIGHT_LEVEL);

    const lvgl_port_cfg_t lv_cfg = {
        .task_priority = 4,
        .task_stack = 8192,
        .task_affinity = -1,
        .task_max_sleep_ms = 500,
        .timer_period_ms = 5,
    };
    ESP_RETURN_ON_ERROR(lvgl_port_init(&lv_cfg), TAG, "lvgl port init");

    const lvgl_port_display_cfg_t disp_cfg = {
        .io_handle = s_io,
        .panel_handle = s_panel,
        .buffer_size = BOARD_LCD_H_RES * BOARD_LCD_V_RES,
        .double_buffer = true,
        .hres = BOARD_LCD_H_RES,
        .vres = BOARD_LCD_V_RES,
        .monochrome = false,
        .color_format = LV_COLOR_FORMAT_RGB565,
        .rotation = { .swap_xy = false, .mirror_x = false, .mirror_y = false },
        .flags = {
            .buff_dma = false,
            .buff_spiram = true,
            .sw_rotate = false,
            .swap_bytes = false,
            .full_refresh = false,
            .direct_mode = false,
        },
    };
    const lvgl_port_display_dsi_cfg_t dpi_lv_cfg = {
        .flags = { .avoid_tearing = false },
    };
    s_lv_disp = lvgl_port_add_disp_dsi(&disp_cfg, &dpi_lv_cfg);
    if (!s_lv_disp) return ESP_FAIL;
    ESP_LOGI(TAG, "W700 1024x600 DSI 48MHz/400Mbps ready");
    return ESP_OK;
}

/* Serial diagnostic: dump the active RGB565 framebuffer as
 * "FB <w> <h> <stride>\n" + raw bytes + "SUM <checksum>\n".
 * LVGL is locked so the picture cannot tear mid-transfer. */
void display_dump_fb(void)
{
    if (!s_lv_disp) {
        printf("FB ERR\n");
        return;
    }
    lvgl_port_lock(0);
    esp_log_level_set("*", ESP_LOG_NONE);
    lv_draw_buf_t *db = lv_display_get_buf_active(s_lv_disp);
    if (!db || !db->data) {
        esp_log_level_set("*", ESP_LOG_INFO);
        lvgl_port_unlock();
        printf("FB ERR\n");
        return;
    }
    int w = (int)lv_display_get_horizontal_resolution(s_lv_disp);
    int h = (int)lv_display_get_vertical_resolution(s_lv_disp);
    /* RGB565 full-frame buffer is tightly packed; header.stride is not
     * reliable for this LVGL 9.6 / esp_lvgl_port DSI buffer. */
    uint32_t stride = (uint32_t)w * 2;
    size_t n = (size_t)stride * (size_t)h;
    printf("FB %d %d %u\n", w, h, (unsigned)stride);
    fflush(stdout);
    fwrite(db->data, 1, n, stdout);
    fflush(stdout);
    uint32_t sum = 0;
    for (size_t i = 0; i < n; i += 16) sum += db->data[i];
    printf("SUM %u\n", (unsigned)sum);
    fflush(stdout);
    esp_log_level_set("*", ESP_LOG_INFO);
    lvgl_port_unlock();
}
