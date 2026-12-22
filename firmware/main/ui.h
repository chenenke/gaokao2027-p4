#pragma once
#include <stdbool.h>
#include "content_client.h"
#include "esp_err.h"
#include <time.h>

esp_err_t ui_init(void);
void ui_tick(const struct tm *now);
void ui_set_content(const daily_content_t *c);
void ui_set_status(const char *text);
void ui_refresh_mastery(void);
void ui_open_settings(void);
