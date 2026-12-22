#pragma once
#include <stdbool.h>
#include "esp_err.h"

#define STUDY_CARDS_MAX 8

typedef struct {
    char id[24];
    char subject[24];
    char kind[32];
    char front[256];
    char phonetic[128];
    char meaning[512];
    char extra[512];
    char tip[256];
} card_t;

typedef struct {
    char date[16];
    char title[64];
    int  day_index;
    bool from_net;
    int  card_count;
    card_t cards[STUDY_CARDS_MAX];
} daily_content_t;

void content_builtin_for_day(int day_index, const char *date_str, daily_content_t *out);
esp_err_t content_fetch_today(daily_content_t *out);
esp_err_t content_post_progress(const char *date_str, const char *card_id);
