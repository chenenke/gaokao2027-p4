#include "content_client.h"
#include "study_store.h"
#include "wifi_mgr.h"
#include "content_builtin.h"
#include "cJSON.h"
#include "esp_http_client.h"
#include "esp_log.h"
#include <stdio.h>
#include <string.h>
#include <time.h>

static const char *TAG = "content";
#define START_YEAR 2026
#define START_MON  12
#define START_DAY  22

static int day_index_from_date(int y, int m, int d)
{
    struct tm a = { .tm_year = y - 1900, .tm_mon = m - 1, .tm_mday = d };
    struct tm b = { .tm_year = START_YEAR - 1900, .tm_mon = START_MON - 1, .tm_mday = START_DAY };
    long diff = (long)((mktime(&a) - mktime(&b)) / 86400);
    return diff < 0 ? 0 : (int)diff;
}

static void copy_field(char *dst, size_t n, const char *src)
{
    if (!src) { dst[0] = '\0'; return; }
    strncpy(dst, src, n - 1);
    dst[n - 1] = '\0';
}

static void copy_card(card_t *dst, const study_card_t *src)
{
    memset(dst, 0, sizeof(*dst));
    copy_field(dst->id, sizeof(dst->id), src->id);
    copy_field(dst->subject, sizeof(dst->subject), src->subject);
    copy_field(dst->kind, sizeof(dst->kind), src->kind);
    copy_field(dst->front, sizeof(dst->front), src->front);
    copy_field(dst->phonetic, sizeof(dst->phonetic), src->phonetic);
    copy_field(dst->meaning, sizeof(dst->meaning), src->meaning);
    copy_field(dst->extra, sizeof(dst->extra), src->extra);
    copy_field(dst->tip, sizeof(dst->tip), src->tip);
}

/* Exact same rotation as content/generate.py so online and offline match. */
void content_builtin_for_day(int day_index, const char *date_str, daily_content_t *out)
{
    memset(out, 0, sizeof(*out));
    copy_field(out->date, sizeof(out->date), date_str);
    snprintf(out->title, sizeof(out->title), "今日精读 · 第 %d 天", day_index + 1);
    out->day_index = day_index;
    out->from_net = false;

    struct { const study_card_t *pool; int n; int quota; } groups[] = {
        { g_bank_ENGLISH,  G_BANK_ENGLISH_N,  2 },
        { g_bank_CHINESE,  G_BANK_CHINESE_N,  1 },
        { g_bank_GEOGRAPHY,G_BANK_GEOGRAPHY_N,1 },
        { g_bank_MATH,     G_BANK_MATH_N,     2 },
        { g_bank_PHYSICS,  G_BANK_PHYSICS_N,  1 },
        { g_bank_CHEMISTRY,G_BANK_CHEMISTRY_N,1 },
    };
    for (size_t g = 0; g < sizeof(groups) / sizeof(groups[0]); ++g) {
        for (int k = 0; k < groups[g].quota && out->card_count < STUDY_CARDS_MAX; ++k) {
            int idx = (day_index * groups[g].quota + k) % groups[g].n;
            copy_card(&out->cards[out->card_count++], &groups[g].pool[idx]);
        }
    }
}

static const char *jstr(cJSON *obj, const char *key)
{
    cJSON *v = cJSON_GetObjectItemCaseSensitive(obj, key);
    return cJSON_IsString(v) ? cJSON_GetStringValue(v) : "";
}

/* Attach the device token if configured; never log its value. */
static void apply_token_header(esp_http_client_handle_t client)
{
    char token[128] = { 0 };
    study_store_get_token(token, sizeof(token));
    if (!token[0]) return;
    char auth[160];
    snprintf(auth, sizeof(auth), "Bearer %s", token);
    esp_http_client_set_header(client, "Authorization", auth);
}

static esp_err_t http_get_json(const char *url, char *buf, size_t cap)
{
    esp_http_client_config_t cfg = {
        .url = url,
        .method = HTTP_METHOD_GET,
        .timeout_ms = 8000,
    };
    esp_http_client_handle_t client = esp_http_client_init(&cfg);
    if (!client) return ESP_ERR_NO_MEM;
    apply_token_header(client);
    /* Use streaming API: perform() consumes the response body before we can read it. */
    esp_err_t e = esp_http_client_open(client, 0);
    if (e == ESP_OK) {
        /* fetch_headers() returns content length (>=0), not ESP_OK. */
        if (esp_http_client_fetch_headers(client) < 0) e = ESP_FAIL;
    }
    if (e == ESP_OK) {
        int status = esp_http_client_get_status_code(client);
        if (status != 200) {
            ESP_LOGW(TAG, "GET %s -> HTTP %d", url, status);
            e = ESP_FAIL;
        } else {
            int len = esp_http_client_get_content_length(client);
            size_t want = (len > 0 && (size_t)len < cap) ? (size_t)len : cap - 1;
            size_t got = 0;
            while (got < want) {
                int r = esp_http_client_read(client, buf + got, (int)(want - got));
                if (r <= 0) break;
                got += (size_t)r;
            }
            buf[got] = '\0';
            ESP_LOGI(TAG, "GET ok, %u bytes", (unsigned)got);
            if (got == 0) e = ESP_FAIL;
        }
    } else {
        ESP_LOGW(TAG, "GET failed: %s", esp_err_to_name(e));
    }
    esp_http_client_close(client);
    esp_http_client_cleanup(client);
    return e;
}

esp_err_t content_fetch_today(daily_content_t *out)
{
    struct tm now;
    wifi_mgr_get_time(&now);
    char date[16];
    snprintf(date, sizeof(date), "%04u-%02u-%02u",
             (unsigned)(now.tm_year + 1900), (unsigned)(now.tm_mon + 1), (unsigned)now.tm_mday);
    int day_idx = day_index_from_date(now.tm_year + 1900, now.tm_mon + 1, now.tm_mday);
    content_builtin_for_day(day_idx, date, out);

    char base[160] = { 0 };
    study_store_get_url(base, sizeof(base));
    if (!base[0]) return ESP_ERR_NOT_FOUND;   /* offline built-in content */

    size_t n = strlen(base);
    while (n > 0 && (base[n - 1] == '/' || base[n - 1] == ' ')) base[--n] = '\0';
    char url[256];
    snprintf(url, sizeof(url), "%s/content/%s.json", base, date);

    static char s_buf[16384];
    if (http_get_json(url, s_buf, sizeof(s_buf)) != ESP_OK) return ESP_ERR_NOT_FOUND;

    cJSON *root = cJSON_Parse(s_buf);
    if (!root) { ESP_LOGW(TAG, "bad JSON"); return ESP_FAIL; }
    cJSON *arr = cJSON_GetObjectItemCaseSensitive(root, "cards");
    if (!cJSON_IsArray(arr)) { cJSON_Delete(root); return ESP_FAIL; }

    /* ~14KB struct: static to avoid exhausting the caller's stack. */
    static daily_content_t tmp;
    memcpy(&tmp, out, sizeof(tmp));
    tmp.card_count = 0;
    copy_field(tmp.date, sizeof(tmp.date), jstr(root, "date"));
    copy_field(tmp.title, sizeof(tmp.title), jstr(root, "title"));
    cJSON *di = cJSON_GetObjectItemCaseSensitive(root, "day_index");
    if (cJSON_IsNumber(di)) tmp.day_index = di->valueint;

    cJSON *c = NULL;
    cJSON_ArrayForEach(c, arr) {
        if (tmp.card_count >= STUDY_CARDS_MAX || !cJSON_IsObject(c)) break;
        card_t *d = &tmp.cards[tmp.card_count++];
        memset(d, 0, sizeof(*d));
        copy_field(d->id, sizeof(d->id), jstr(c, "id"));
        copy_field(d->subject, sizeof(d->subject), jstr(c, "subject"));
        copy_field(d->kind, sizeof(d->kind), jstr(c, "kind"));
        copy_field(d->front, sizeof(d->front), jstr(c, "front"));
        copy_field(d->phonetic, sizeof(d->phonetic), jstr(c, "phonetic"));
        copy_field(d->meaning, sizeof(d->meaning), jstr(c, "meaning"));
        copy_field(d->extra, sizeof(d->extra), jstr(c, "extra"));
        copy_field(d->tip, sizeof(d->tip), jstr(c, "tip"));
    }
    cJSON_Delete(root);
    if (tmp.card_count == 0) return ESP_FAIL;
    tmp.from_net = true;
    *out = tmp;
    return ESP_OK;
}

esp_err_t content_post_progress(const char *date_str, const char *card_id)
{
    char base[160] = { 0 };
    study_store_get_url(base, sizeof(base));
    if (!base[0]) return ESP_ERR_NOT_FOUND;
    size_t n = strlen(base);
    while (n > 0 && (base[n - 1] == '/' || base[n - 1] == ' ')) base[--n] = '\0';
    char url[256];
    snprintf(url, sizeof(url), "%s/progress", base);

    char body[256];
    snprintf(body, sizeof(body),
             "{\"device\":\"gaokao2027-p4\",\"date\":\"%s\",\"id\":\"%s\"}",
             date_str ? date_str : "", card_id ? card_id : "");

    esp_http_client_config_t cfg = { .url = url, .method = HTTP_METHOD_POST, .timeout_ms = 5000 };
    esp_http_client_handle_t client = esp_http_client_init(&cfg);
    if (!client) return ESP_ERR_NO_MEM;
    esp_http_client_set_header(client, "Content-Type", "application/json");
    apply_token_header(client);
    esp_http_client_set_post_field(client, body, (int)strlen(body));
    esp_err_t e = esp_http_client_perform(client);
    if (e == ESP_OK) ESP_LOGI(TAG, "progress POST %s -> %d", card_id,
                             esp_http_client_get_status_code(client));
    else ESP_LOGW(TAG, "progress POST failed: %s", esp_err_to_name(e));
    esp_http_client_cleanup(client);
    return e;
}
