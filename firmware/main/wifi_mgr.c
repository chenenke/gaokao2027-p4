#include "wifi_mgr.h"
#include "board.h"
#include "study_store.h"
#include "esp_wifi.h"
#include "esp_event.h"
#include "esp_netif.h"
#include "esp_sntp.h"
#include "esp_log.h"
#include "esp_check.h"
#include "esp_timer.h"
#include <string.h>
#include <sys/time.h>

static const char *TAG = "wifi";
static bool s_connected = false;
static bool s_sntp_started = false;
static int64_t s_last_disconnect_ms = 0;

static void start_sntp(void)
{
    if (s_sntp_started) return;
    esp_sntp_setoperatingmode(ESP_SNTP_OPMODE_POLL);
    esp_sntp_setservername(0, "ntp.aliyun.com");
    esp_sntp_setservername(1, "pool.ntp.org");
    esp_sntp_init();
    s_sntp_started = true;
    ESP_LOGI(TAG, "SNTP started");
}

static void event_handler(void *arg, esp_event_base_t base, int32_t id, void *data)
{
    (void)arg; (void)data;
    if (base == WIFI_EVENT && id == WIFI_EVENT_STA_START) {
        esp_wifi_connect();
    } else if (base == WIFI_EVENT && id == WIFI_EVENT_STA_DISCONNECTED) {
        s_connected = false;
        start_sntp();   /* SNTP needs a socket even before join; lwIP will retry */
        int64_t now = esp_timer_get_time() / 1000;
        if (now - s_last_disconnect_ms > 5000) {
            s_last_disconnect_ms = now;
            esp_wifi_connect();
        }
    } else if (base == IP_EVENT && id == IP_EVENT_STA_GOT_IP) {
        ip_event_got_ip_t *ev = (ip_event_got_ip_t *)data;
        s_connected = true;
        start_sntp();
        ESP_LOGI(TAG, "WiFi connected, IP " IPSTR, IP2STR(&ev->ip_info.ip));
    }
}

esp_err_t wifi_mgr_init(void)
{
    ESP_ERROR_CHECK(esp_netif_init());
    ESP_ERROR_CHECK(esp_event_loop_create_default());
    esp_netif_create_default_wifi_sta();

    wifi_init_config_t cfg = WIFI_INIT_CONFIG_DEFAULT();
    ESP_RETURN_ON_ERROR(esp_wifi_init(&cfg), TAG, "wifi_init");
    ESP_ERROR_CHECK(esp_event_handler_instance_register(WIFI_EVENT, ESP_EVENT_ANY_ID,
                                                        &event_handler, NULL, NULL));
    ESP_ERROR_CHECK(esp_event_handler_instance_register(IP_EVENT, IP_EVENT_STA_GOT_IP,
                                                        &event_handler, NULL, NULL));
    ESP_RETURN_ON_ERROR(esp_wifi_set_storage(WIFI_STORAGE_RAM), TAG, "storage");
    ESP_RETURN_ON_ERROR(esp_wifi_set_mode(WIFI_MODE_STA), TAG, "mode");
    ESP_RETURN_ON_ERROR(esp_wifi_start(), TAG, "start");

    char ssid[64] = { 0 }, pass[64] = { 0 };
    study_store_get_ssid(ssid, sizeof(ssid));
    study_store_get_pass(pass, sizeof(pass));
    if (ssid[0]) {
        ESP_LOGI(TAG, "auto-connecting saved SSID %s", ssid);
        wifi_mgr_connect(ssid, pass);
    } else {
        ESP_LOGI(TAG, "no saved WiFi; use SETTINGS to enter SSID/password");
    }
    return ESP_OK;
}

void wifi_mgr_connect(const char *ssid, const char *pass)
{
    if (!ssid || !ssid[0]) return;
    wifi_config_t c = { 0 };
    strncpy((char *)c.sta.ssid, ssid, sizeof(c.sta.ssid) - 1);
    strncpy((char *)c.sta.password, pass ? pass : "", sizeof(c.sta.password) - 1);
    c.sta.threshold.authmode = WIFI_AUTH_OPEN;
    if (esp_wifi_set_config(WIFI_IF_STA, &c) != ESP_OK) {
        ESP_LOGW(TAG, "set_config failed");
        return;
    }
    study_store_set_ssid(ssid);
    study_store_set_pass(pass ? pass : "");
    esp_wifi_connect();
}

bool wifi_mgr_connected(void) { return s_connected; }

bool wifi_mgr_time_synced(void)
{
    return s_sntp_started && esp_sntp_get_sync_status() == SNTP_SYNC_STATUS_COMPLETED;
}

void wifi_mgr_get_time(struct tm *out)
{
    time_t bj = time(NULL) + BEIJING_UTC_OFFSET;
    gmtime_r(&bj, out);
}

void wifi_mgr_set_time(int year, int mon, int day, int hour, int min, int sec)
{
    struct tm t = { 0 };
    t.tm_year = year - 1900;
    t.tm_mon = mon - 1;
    t.tm_mday = day;
    t.tm_hour = hour;
    t.tm_min = min;
    t.tm_sec = sec;
    time_t utc = mktime(&t) - BEIJING_UTC_OFFSET;
    struct timeval tv = { .tv_sec = utc, .tv_usec = 0 };
    settimeofday(&tv, NULL);
    ESP_LOGI(TAG, "manual time set to %04d-%02d-%02d %02d:%02d", year, mon, day, hour, min);
}
