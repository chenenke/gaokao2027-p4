#pragma once
#include <stdbool.h>
#include <time.h>
#include "esp_err.h"

esp_err_t wifi_mgr_init(void);
bool wifi_mgr_connected(void);
bool wifi_mgr_time_synced(void);
void wifi_mgr_connect(const char *ssid, const char *pass);
/* Returns Beijing local time (UTC+8) via gmtime_r(now + 8h), no TZ variable needed. */
void wifi_mgr_get_time(struct tm *out);
void wifi_mgr_set_time(int year, int mon, int day, int hour, int min, int sec);
