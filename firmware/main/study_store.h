#pragma once
#include <stdbool.h>
#include <stddef.h>
#include "esp_err.h"

#define DEFAULT_CONTENT_URL ""

esp_err_t study_store_init(void);
esp_err_t study_store_get_str(const char *key, char *buf, size_t len);
esp_err_t study_store_set_str(const char *key, const char *val);

static inline esp_err_t study_store_get_ssid(char *b, size_t n) { return study_store_get_str("ssid", b, n); }
static inline esp_err_t study_store_set_ssid(const char *s) { return study_store_set_str("ssid", s); }
static inline esp_err_t study_store_get_pass(char *b, size_t n) { return study_store_get_str("pass", b, n); }
static inline esp_err_t study_store_set_pass(const char *s) { return study_store_set_str("pass", s); }
static inline esp_err_t study_store_get_url(char *b, size_t n) { return study_store_get_str("url", b, n); }
static inline esp_err_t study_store_set_url(const char *s) { return study_store_set_str("url", s); }
static inline esp_err_t study_store_get_token(char *b, size_t n) { return study_store_get_str("token", b, n); }
static inline esp_err_t study_store_set_token(const char *s) { return study_store_set_str("token", s); }

bool study_store_is_mastered(const char *id);
bool study_store_mark_mastered(const char *id);
void study_store_clear_progress(void);
int  study_store_mastered_count(void);
