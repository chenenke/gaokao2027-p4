/* Gaokao 2027 countdown + daily study cards
 * Waveshare ESP32-P4-Nano + W700BH018I-30Z 7" MIPI-DSI touchscreen
 */
#include <stdio.h>
#include <string.h>
#include <time.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "esp_log.h"
#include "esp_lvgl_port.h"
#include "board.h"
#include "display.h"
#include "touch.h"
#include "wifi_mgr.h"
#include "study_store.h"
#include "content_client.h"
#include "ui.h"

static const char *TAG = "main";
static volatile bool s_reload_requested = true;
static char s_last_date[16] = { 0 };
static bool s_ever_loaded = false;

void app_request_reload(void) { s_reload_requested = true; }

static void status_line(char *buf, size_t n, const daily_content_t *c)
{
    const char *net = wifi_mgr_connected() ? "WiFi" : "离线";
    const char *clk = wifi_mgr_time_synced() ? "校时OK" : "待校时";
    const char *src = (c && c->from_net) ? "网址" : "内置";
    snprintf(buf, n, "%s · %s · %s", net, clk, src);
}

static void content_task(void *arg)
{
    (void)arg;
    /* daily_content_t is ~14KB; keep it out of the task stack. */
    static daily_content_t content;
    char st[96];
    while (1) {
        if (s_reload_requested) {
            s_reload_requested = false;
            ESP_LOGI(TAG, "fetching daily content");
            esp_err_t e = content_fetch_today(&content);
            bool changed = !s_ever_loaded || strcmp(s_last_date, content.date) != 0;
            if (e == ESP_OK || !s_ever_loaded) {
                if (changed) {
                    strcpy(s_last_date, content.date);
                    s_ever_loaded = true;
                    lvgl_port_lock(0);
                    ui_set_content(&content);
                    lvgl_port_unlock();
                }
                status_line(st, sizeof(st), &content);
                lvgl_port_lock(0);
                ui_set_status(st);
                lvgl_port_unlock();
                ESP_LOGI(TAG, "content date=%s cards=%d source=%s",
                         content.date, content.card_count, content.from_net ? "HTTP" : "builtin");
            } else {
                lvgl_port_lock(0);
                ui_set_status("内容获取失败，沿用当前题库");
                lvgl_port_unlock();
            }
        }
        vTaskDelay(pdMS_TO_TICKS(2000));
    }
}

static void serial_task(void *arg)
{
    (void)arg;
    char line[256];
    while (1) {
        if (!fgets(line, sizeof(line), stdin)) {
            vTaskDelay(pdMS_TO_TICKS(200));
            continue;
        }
        size_t n = strlen(line);
        while (n && (line[n - 1] == '\n' || line[n - 1] == '\r')) line[--n] = '\0';
        if (!n) continue;
        if (strncmp(line, "wifi ", 5) == 0) {
            char ssid[64] = { 0 }, pass[64] = { 0 };
            if (sscanf(line + 5, "%63s %63s", ssid, pass) >= 1) {
                wifi_mgr_connect(ssid, pass);
                printf("wifi set: %s\n", ssid);
            }
        } else if (strncmp(line, "url ", 4) == 0) {
            study_store_set_url(line + 4);
            printf("url set: %s\n", line + 4);
            app_request_reload();
        } else if (strncmp(line, "token ", 6) == 0) {
            study_store_set_token(line + 6);
            printf("token set (len=%d)\n", (int)strlen(line + 6));
            app_request_reload();
        } else if (strcmp(line, "token") == 0) {
            study_store_set_token("");
            printf("token cleared\n");
            app_request_reload();
        } else if (strncmp(line, "time ", 5) == 0) {
            int y, mo, d, h, mi, s;
            if (sscanf(line + 5, "%d-%d-%d %d:%d:%d", &y, &mo, &d, &h, &mi, &s) == 6) {
                wifi_mgr_set_time(y, mo, d, h, mi, s);
                printf("time set\n");
            } else printf("usage: time YYYY-MM-DD HH:MM:SS\n");
        } else if (strcmp(line, "shot") == 0) {
            display_dump_fb();
        } else if (strcmp(line, "settings") == 0) {
            lvgl_port_lock(0);
            ui_open_settings();
            lvgl_port_unlock();
        } else if (strcmp(line, "reload") == 0) {
            app_request_reload();
        } else if (strcmp(line, "clear") == 0) {
            study_store_clear_progress();
            printf("progress cleared\n");
        } else if (strcmp(line, "status") == 0) {
            char url[160] = { 0 }, ssid[64] = { 0 }, tok[128] = { 0 };
            study_store_get_url(url, sizeof(url));
            study_store_get_ssid(ssid, sizeof(ssid));
            study_store_get_token(tok, sizeof(tok));
            printf("wifi=%s(%s) synced=%d url=%s token=%s mastered=%d\n",
                   ssid, wifi_mgr_connected() ? "up" : "down",
                   wifi_mgr_time_synced(), url, tok[0] ? "set" : "none",
                   study_store_mastered_count());
        } else if (strcmp(line, "help") == 0) {
            printf("commands: wifi <ssid> <pass> | url <http://...> | token <value> | time YYYY-MM-DD HH:MM:SS | reload | clear | status | shot | settings\n");
        }
    }
}

void app_main(void)
{
    ESP_LOGI(TAG, "Gaokao 2027 desk clock starting");
    ESP_ERROR_CHECK(study_store_init());
    ESP_ERROR_CHECK(display_init());
    ESP_ERROR_CHECK(touch_init(display_get_lv()));
    ESP_ERROR_CHECK(ui_init());
    ESP_ERROR_CHECK(wifi_mgr_init());

    xTaskCreate(content_task, "content", 16384, NULL, 5, NULL);
    xTaskCreate(serial_task, "serial", 4096, NULL, 3, NULL);

    struct tm now;
    bool prev_conn = false, prev_sync = false;
    char prev_day[32] = { 0 };
    while (1) {
        wifi_mgr_get_time(&now);
        bool conn = wifi_mgr_connected();
        bool sync = wifi_mgr_time_synced();
        char day[32];
        snprintf(day, sizeof(day), "%04u-%02u-%02u",
                 (unsigned)(now.tm_year + 1900), (unsigned)(now.tm_mon + 1),
                 (unsigned)now.tm_mday);
        if ((conn && !prev_conn) || (sync && !prev_sync) ||
            (prev_day[0] && strcmp(day, prev_day) != 0)) {
            s_reload_requested = true;
            ESP_LOGI(TAG, "auto reload (conn=%d sync=%d day=%s)", conn, sync, day);
        }
        prev_conn = conn;
        prev_sync = sync;
        strcpy(prev_day, day);

        lvgl_port_lock(0);
        ui_tick(&now);
        lvgl_port_unlock();
        vTaskDelay(pdMS_TO_TICKS(1000));
    }
}
