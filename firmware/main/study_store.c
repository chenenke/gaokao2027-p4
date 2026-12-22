#include "study_store.h"
#include "nvs.h"
#include "nvs_flash.h"
#include "esp_log.h"
#include "esp_check.h"
#include <string.h>
#include <stdio.h>

static const char *TAG = "store";
static const char *NS = "gaokao2027";

/* Mastered card IDs are kept as a newline-separated blob in NVS (140 cards -> ~1.1 KB). */
static char s_mastered[2048] = { 0 };
static nvs_handle_t s_nvs = 0;

esp_err_t study_store_init(void)
{
    esp_err_t e = nvs_flash_init();
    if (e == ESP_ERR_NVS_NO_FREE_PAGES || e == ESP_ERR_NVS_NEW_VERSION_FOUND) {
        ESP_ERROR_CHECK(nvs_flash_erase());
        e = nvs_flash_init();
    }
    ESP_RETURN_ON_ERROR(e, TAG, "nvs_flash_init");
    ESP_RETURN_ON_ERROR(nvs_open(NS, NVS_READWRITE, &s_nvs), TAG, "nvs_open");

    size_t len = sizeof(s_mastered);
    e = nvs_get_blob(s_nvs, "mastered", s_mastered, &len);
    if (e == ESP_ERR_NVS_NOT_FOUND) {
        s_mastered[0] = '\0';
    } else if (e != ESP_OK) {
        ESP_LOGW(TAG, "read mastered: %s", esp_err_to_name(e));
        s_mastered[0] = '\0';
    } else {
        s_mastered[len < sizeof(s_mastered) ? len : sizeof(s_mastered) - 1] = '\0';
    }
    ESP_LOGI(TAG, "loaded %d mastered cards", study_store_mastered_count());
    return ESP_OK;
}

esp_err_t study_store_get_str(const char *key, char *buf, size_t len)
{
    if (!buf || !len) return ESP_ERR_INVALID_ARG;
    buf[0] = '\0';
    if (!s_nvs) return ESP_ERR_INVALID_STATE;
    size_t got = len;
    esp_err_t e = nvs_get_str(s_nvs, key, buf, &got);
    if (e == ESP_ERR_NVS_NOT_FOUND) return ESP_OK;
    return e;
}

esp_err_t study_store_set_str(const char *key, const char *val)
{
    if (!s_nvs) return ESP_ERR_INVALID_STATE;
    return nvs_set_str(s_nvs, key, val ? val : "") == ESP_OK
        ? nvs_commit(s_nvs) : ESP_FAIL;
}

static bool contains_id(const char *id)
{
    if (!id || !*id) return false;
    size_t n = strlen(id);
    const char *p = s_mastered;
    while (*p) {
        const char *end = strchr(p, '\n');
        size_t line = end ? (size_t)(end - p) : strlen(p);
        if (line == n && memcmp(p, id, n) == 0) return true;
        if (!end) break;
        p = end + 1;
    }
    return false;
}

bool study_store_is_mastered(const char *id) { return contains_id(id); }

bool study_store_mark_mastered(const char *id)
{
    if (!id || !*id || contains_id(id)) return false;
    size_t used = strlen(s_mastered);
    size_t n = strlen(id);
    if (used + n + 2 >= sizeof(s_mastered)) {
        ESP_LOGW(TAG, "mastered list full");
        return false;
    }
    if (used) s_mastered[used++] = '\n';
    memcpy(s_mastered + used, id, n + 1);
    esp_err_t e = nvs_set_blob(s_nvs, "mastered", s_mastered, strlen(s_mastered));
    if (e == ESP_OK) e = nvs_commit(s_nvs);
    if (e != ESP_OK) {
        ESP_LOGW(TAG, "save mastered: %s", esp_err_to_name(e));
        s_mastered[used - (used > n + 1 ? 1 : 0)] = '\0';
        return false;
    }
    return true;
}

void study_store_clear_progress(void)
{
    s_mastered[0] = '\0';
    nvs_erase_key(s_nvs, "mastered");
    nvs_commit(s_nvs);
}

int study_store_mastered_count(void)
{
    int cnt = 0;
    for (const char *p = s_mastered; *p; ++p) if (*p == '\n') cnt++;
    return (*s_mastered ? cnt + 1 : 0);
}
