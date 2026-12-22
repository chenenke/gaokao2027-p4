#include "ui.h"
#include "board.h"
#include "study_store.h"
#include "wifi_mgr.h"
#include "content_client.h"
#include "esp_lvgl_port.h"
#include "esp_log.h"
#include "lvgl.h"
#include <stdio.h>
#include <string.h>
#include <math.h>

extern const lv_font_t lv_font_cjk_20;
extern const lv_font_t lv_font_cjk_28;
extern const lv_font_t lv_font_big_56;
extern const lv_font_t lv_font_big_80;

static const char *TAG = "ui";
#define W 1024
#define H 600

#define C_BG       0x0B1B3A
#define C_HEADER   0x132B56
#define C_CARD     0x162F5B
#define C_GOLD     0xF5C451
#define C_GREEN    0x1B9E5A
#define C_BLUE     0x2574D6
#define C_MUTED    0xA7BCDF
#define C_WHITE    0xFFFFFF
#define C_RED      0xE05A5A

static lv_obj_t *s_main = NULL;
static lv_obj_t *s_settings = NULL;
static lv_obj_t *s_days = NULL, *s_status = NULL, *s_bar = NULL;
static lv_obj_t *s_badge = NULL, *s_counter = NULL;
static lv_obj_t *s_front = NULL, *s_phonetic = NULL, *s_meaning = NULL, *s_extra = NULL, *s_tip = NULL;
static lv_obj_t *s_mastered_lbl = NULL, *s_got_btn = NULL, *s_got_lbl = NULL;
static lv_obj_t *s_ssid_ta = NULL, *s_pass_ta = NULL, *s_url_ta = NULL;
static lv_obj_t *s_token_ta = NULL, *s_cfg_status = NULL;

static daily_content_t s_content = { 0 };
static int s_idx = 0;
static bool s_loaded = false;

static void set_font(lv_obj_t *obj, const lv_font_t *font)
{
    lv_obj_set_style_text_font(obj, font, LV_PART_MAIN | LV_STATE_DEFAULT);
}

static lv_obj_t *make_label(lv_obj_t *parent, const char *txt, const lv_font_t *font,
                            uint32_t color, int x, int y, int w)
{
    lv_obj_t *l = lv_label_create(parent);
    lv_label_set_text(l, txt ? txt : "");
    set_font(l, font);
    lv_obj_set_style_text_color(l, lv_color_hex(color), LV_PART_MAIN | LV_STATE_DEFAULT);
    lv_obj_set_pos(l, x, y);
    if (w > 0) {
        lv_obj_set_width(l, w);
        lv_label_set_long_mode(l, LV_LABEL_LONG_WRAP);
    }
    return l;
}

static lv_obj_t *make_button(lv_obj_t *parent, const char *txt, int x, int y, int w, int h,
                             uint32_t bg, lv_event_cb_t cb)
{
    lv_obj_t *b = lv_button_create(parent);
    lv_obj_set_pos(b, x, y);
    lv_obj_set_size(b, w, h);
    lv_obj_set_style_bg_color(b, lv_color_hex(bg), LV_PART_MAIN | LV_STATE_DEFAULT);
    lv_obj_set_style_radius(b, 12, LV_PART_MAIN | LV_STATE_DEFAULT);
    lv_obj_set_style_border_width(b, 0, LV_PART_MAIN | LV_STATE_DEFAULT);
    lv_obj_set_style_shadow_width(b, 0, LV_PART_MAIN | LV_STATE_DEFAULT);
    lv_obj_t *l = lv_label_create(b);
    lv_label_set_text(l, txt);
    set_font(l, &lv_font_cjk_20);
    lv_obj_set_style_text_color(l, lv_color_hex(C_WHITE), LV_PART_MAIN | LV_STATE_DEFAULT);
    lv_obj_center(l);
    if (cb) lv_obj_add_event_cb(b, cb, LV_EVENT_CLICKED, NULL);
    return b;
}

/* Compute Beijing-time seconds remaining until 2027-06-07 00:00:00. */
static long seconds_to_gaokao(const struct tm *now)
{
    struct tm t = { 0 };
    t.tm_year = GAOKAO_YEAR - 1900;
    t.tm_mon = GAOKAO_MONTH - 1;
    t.tm_mday = GAOKAO_DAY;
    time_t target = mktime(&t);   /* local == UTC (TZ unset) */
    time_t cur = mktime((struct tm *)now);
    long diff = (long)(target - cur);
    return diff > 0 ? diff : 0;
}

static int mastered_today(void)
{
    int n = 0;
    for (int i = 0; i < s_content.card_count; ++i)
        if (study_store_is_mastered(s_content.cards[i].id)) n++;
    return n;
}

static void render_card(void)
{
    if (!s_content.card_count) {
        lv_label_set_text(s_badge, "今日内容加载中…");
        lv_label_set_text(s_front, "");
        lv_label_set_text(s_phonetic, "");
        lv_label_set_text(s_meaning, "");
        lv_label_set_text(s_extra, "");
        lv_label_set_text(s_tip, "");
        lv_label_set_text(s_counter, "0 / 0");
        return;
    }
    if (s_idx < 0) s_idx = 0;
    if (s_idx >= s_content.card_count) s_idx = s_content.card_count - 1;
    const card_t *c = &s_content.cards[s_idx];

    char buf[128];
    snprintf(buf, sizeof(buf), "%s · %s", c->subject, c->kind);
    lv_label_set_text(s_badge, buf);
    snprintf(buf, sizeof(buf), "%d / %d", s_idx + 1, s_content.card_count);
    lv_label_set_text(s_counter, buf);

    lv_label_set_text(s_front, c->front);
    lv_label_set_text(s_phonetic, c->phonetic);
    if (c->phonetic[0]) lv_obj_remove_flag(s_phonetic, LV_OBJ_FLAG_HIDDEN);
    else lv_obj_add_flag(s_phonetic, LV_OBJ_FLAG_HIDDEN);

    /* Meaning is the answer line; extra/tip are reference notes. */
    lv_label_set_text(s_meaning, c->meaning);
    lv_label_set_text(s_extra, c->extra);
    snprintf(buf, sizeof(buf), "考点 · %s", c->tip);
    lv_label_set_text(s_tip, c->tip[0] ? buf : "");

    bool done = study_store_is_mastered(c->id);
    lv_label_set_text(s_got_lbl, done ? "已会 ✓" : "会了 ✓");
    lv_obj_set_style_bg_color(s_got_btn, lv_color_hex(done ? 0x2F5F4B : C_GREEN),
                              LV_PART_MAIN | LV_STATE_DEFAULT);
    ui_refresh_mastery();
}

void ui_refresh_mastery(void)
{
    if (!s_mastered_lbl) return;
    char buf[64];
    int m = mastered_today();
    snprintf(buf, sizeof(buf), "今日已掌握 %d / %d", m, s_content.card_count);
    lv_label_set_text(s_mastered_lbl, buf);
}

static void on_got(lv_event_t *e)
{
    (void)e;
    if (!s_loaded || !s_content.card_count) return;
    const card_t *c = &s_content.cards[s_idx];
    if (study_store_mark_mastered(c->id)) {
        ESP_LOGI(TAG, "mastered %s (%s)", c->id, s_content.date);
        content_post_progress(s_content.date, c->id);
    }
    /* Advance to the next card not yet mastered, wrapping around. */
    for (int step = 1; step <= s_content.card_count; ++step) {
        int next = (s_idx + step) % s_content.card_count;
        if (!study_store_is_mastered(s_content.cards[next].id)) {
            s_idx = next;
            break;
        }
    }
    render_card();
}

static void on_prev(lv_event_t *e)
{
    (void)e;
    if (s_content.card_count) {
        s_idx = (s_idx - 1 + s_content.card_count) % s_content.card_count;
        render_card();
    }
}

static void on_next(lv_event_t *e)
{
    (void)e;
    if (s_content.card_count) {
        s_idx = (s_idx + 1) % s_content.card_count;
        render_card();
    }
}

static void on_open_settings(lv_event_t *e)
{
    (void)e;
    ui_open_settings();
}

void ui_set_status(const char *text)
{
    if (s_status) lv_label_set_text(s_status, text);
}

void ui_set_content(const daily_content_t *c)
{
    s_content = *c;
    s_loaded = true;
    s_idx = 0;
    for (int i = 0; i < s_content.card_count; ++i) {
        if (!study_store_is_mastered(s_content.cards[i].id)) { s_idx = i; break; }
    }
    render_card();
}

void ui_tick(const struct tm *now)
{
    if (!s_days || !now) return;
    long left = seconds_to_gaokao(now);
    long days = left / 86400;
    char buf[64];
    snprintf(buf, sizeof(buf), "%ld", days);
    lv_label_set_text(s_days, buf);

    /* Progress from 2026-12-22 to 2027-06-07 = 168 days. */
    struct tm start = { .tm_year = 2026 - 1900, .tm_mon = 11, .tm_mday = 22 };
    long total = (long)((mktime(&(struct tm){ .tm_year = GAOKAO_YEAR - 1900,
                                               .tm_mon = GAOKAO_MONTH - 1,
                                               .tm_mday = GAOKAO_DAY }) - mktime(&start)) / 86400);
    long passed = total - days;
    if (passed < 0) passed = 0;
    if (passed > total) passed = total;
    lv_bar_set_value(s_bar, (int)(passed * 100 / (total > 0 ? total : 1)), LV_ANIM_OFF);
}

/* ---------------- Settings screen ---------------- */

static void on_kb_event(lv_event_t *e)
{
    lv_obj_t *kb = lv_event_get_target_obj(e);
    lv_obj_t *ta = lv_keyboard_get_textarea(kb);
    lv_event_code_t code = lv_event_get_code(e);
    if (code == LV_EVENT_READY || code == LV_EVENT_CANCEL) {
        if (ta == s_ssid_ta || ta == s_pass_ta) {
            wifi_mgr_connect(lv_textarea_get_text(s_ssid_ta), lv_textarea_get_text(s_pass_ta));
        } else if (ta == s_url_ta) {
            study_store_set_url(lv_textarea_get_text(s_url_ta));
            extern void app_request_reload(void);
            app_request_reload();
        } else if (ta == s_token_ta) {
            study_store_set_token(lv_textarea_get_text(s_token_ta));
            extern void app_request_reload(void);
            app_request_reload();
        }
        if (s_cfg_status) lv_label_set_text(s_cfg_status, "已保存，正在重新获取今日内容…");
        lv_obj_add_flag(kb, LV_OBJ_FLAG_HIDDEN);
    }
}

static void focus_ta(lv_obj_t *ta)
{
    static lv_obj_t *kb = NULL;
    if (!kb) {
        kb = lv_keyboard_create(s_settings);
        lv_obj_set_size(kb, W, 210);
        lv_obj_set_pos(kb, 0, H - 210);
        lv_obj_add_event_cb(kb, on_kb_event, LV_EVENT_ALL, NULL);
    }
    lv_keyboard_set_textarea(kb, ta);
    lv_obj_remove_flag(kb, LV_OBJ_FLAG_HIDDEN);
}

static void on_ta_focus(lv_event_t *e)
{
    lv_obj_t *ta = lv_event_get_target_obj(e);
    focus_ta(ta);
}

static void on_back(lv_event_t *e)
{
    (void)e;
    lv_screen_load(s_main);
}

static void on_reload(lv_event_t *e)
{
    (void)e;
    if (s_cfg_status) lv_label_set_text(s_cfg_status, "正在重新获取…");
    extern void app_request_reload(void);
    app_request_reload();
    lv_screen_load(s_main);
}

static void on_clear_progress(lv_event_t *e)
{
    (void)e;
    study_store_clear_progress();
    ui_refresh_mastery();
    render_card();
    if (s_cfg_status) lv_label_set_text(s_cfg_status, "已清除全部掌握记录");
}

static void on_sync_time(lv_event_t *e)
{
    (void)e;
    if (s_cfg_status) lv_label_set_text(s_cfg_status,
        wifi_mgr_time_synced() ? "时间已由网络校准" : "等待网络校时…");
}

static lv_obj_t *make_textarea(lv_obj_t *parent, const char *txt, int x, int y, int w)
{
    lv_obj_t *ta = lv_textarea_create(parent);
    lv_obj_set_pos(ta, x, y);
    lv_obj_set_size(ta, w, 46);
    lv_textarea_set_one_line(ta, true);
    lv_textarea_set_text(ta, txt ? txt : "");
    set_font(ta, &lv_font_cjk_20);
    lv_obj_set_style_bg_color(ta, lv_color_hex(0x0E2144), LV_PART_MAIN | LV_STATE_DEFAULT);
    lv_obj_set_style_text_color(ta, lv_color_hex(C_WHITE), LV_PART_MAIN | LV_STATE_DEFAULT);
    lv_obj_add_event_cb(ta, on_ta_focus, LV_EVENT_FOCUSED, NULL);
    return ta;
}

static void build_settings(void)
{
    s_settings = lv_obj_create(NULL);
    lv_obj_set_style_bg_color(s_settings, lv_color_hex(C_BG), LV_PART_MAIN | LV_STATE_DEFAULT);
    lv_obj_remove_flag(s_settings, LV_OBJ_FLAG_SCROLLABLE);

    make_label(s_settings, "设置 · 网络与内容源", &lv_font_cjk_28, C_GOLD, 40, 12, 600);
    char buf[160];
    study_store_get_ssid(buf, sizeof(buf));
    make_label(s_settings, "WiFi 名称（SSID）", &lv_font_cjk_20, C_MUTED, 40, 56, 400);
    s_ssid_ta = make_textarea(s_settings, buf, 40, 82, 460);

    study_store_get_pass(buf, sizeof(buf));
    make_label(s_settings, "WiFi 密码", &lv_font_cjk_20, C_MUTED, 40, 138, 400);
    s_pass_ta = make_textarea(s_settings, buf, 40, 164, 460);
    lv_textarea_set_password_mode(s_pass_ta, false);   /* visible so you can check typos */

    study_store_get_url(buf, sizeof(buf));
    make_label(s_settings, "内容网址（留空则用内置题库）", &lv_font_cjk_20, C_MUTED, 40, 220, 700);
    s_url_ta = make_textarea(s_settings, buf, 40, 246, 940);

    study_store_get_token(buf, sizeof(buf));
    make_label(s_settings, "访问令牌 Token（与服务端一致；留空则不校验）",
               &lv_font_cjk_20, C_MUTED, 40, 302, 900);
    s_token_ta = make_textarea(s_settings, buf, 40, 328, 940);

    s_cfg_status = make_label(s_settings, "点输入框可弹出屏幕键盘；完成后按勾保存",
                              &lv_font_cjk_20, C_MUTED, 40, 392, 940);

    make_button(s_settings, "重新获取", 40, 440, 180, 56, C_BLUE, on_reload);
    make_button(s_settings, "校准时间", 240, 440, 180, 56, C_BLUE, on_sync_time);
    make_button(s_settings, "清除记录", 440, 440, 180, 56, C_RED, on_clear_progress);
    make_button(s_settings, "返回", 760, 440, 220, 56, C_BLUE, on_back);
}

esp_err_t ui_init(void)
{
    s_main = lv_obj_create(NULL);
    lv_obj_set_style_bg_color(s_main, lv_color_hex(C_BG), LV_PART_MAIN | LV_STATE_DEFAULT);
    lv_obj_remove_flag(s_main, LV_OBJ_FLAG_SCROLLABLE);

    /* Header: title near top, generous gap to its bottom edge (the divider line) */
    lv_obj_t *hdr = lv_obj_create(s_main);
    lv_obj_set_pos(hdr, 0, 0);
    lv_obj_set_size(hdr, W, 70);
    lv_obj_set_style_bg_color(hdr, lv_color_hex(C_HEADER), LV_PART_MAIN | LV_STATE_DEFAULT);
    lv_obj_set_style_border_width(hdr, 0, LV_PART_MAIN | LV_STATE_DEFAULT);
    lv_obj_set_style_radius(hdr, 0, LV_PART_MAIN | LV_STATE_DEFAULT);
    make_label(hdr, "2027 高考倒计时 · 每日精读", &lv_font_cjk_28, C_GOLD, 28, 8, 620);
    s_status = make_label(hdr, "启动中…", &lv_font_cjk_20, C_MUTED, 680, 12, 320);
    lv_obj_set_style_text_align(s_status, LV_TEXT_ALIGN_RIGHT, LV_PART_MAIN | LV_STATE_DEFAULT);

    /* Countdown band: small caption left, day count + unit centered */
    make_label(s_main, "距离 2027 年 6 月 7 日高考还有",
               &lv_font_cjk_20, C_MUTED, 40, 128, 560);

    lv_obj_t *cd_center = lv_obj_create(s_main);
    lv_obj_set_pos(cd_center, 0, 86);
    lv_obj_set_size(cd_center, W, 96);
    lv_obj_set_style_bg_opa(cd_center, LV_OPA_TRANSP, LV_PART_MAIN | LV_STATE_DEFAULT);
    lv_obj_set_style_border_width(cd_center, 0, LV_PART_MAIN | LV_STATE_DEFAULT);
    lv_obj_set_style_pad_all(cd_center, 0, LV_PART_MAIN | LV_STATE_DEFAULT);
    lv_obj_set_style_radius(cd_center, 0, LV_PART_MAIN | LV_STATE_DEFAULT);
    lv_obj_remove_flag(cd_center, LV_OBJ_FLAG_SCROLLABLE);
    lv_obj_set_flex_flow(cd_center, LV_FLEX_FLOW_ROW);
    lv_obj_set_flex_align(cd_center, LV_FLEX_ALIGN_CENTER, LV_FLEX_ALIGN_CENTER, LV_FLEX_ALIGN_CENTER);

    s_days = lv_label_create(cd_center);
    lv_label_set_text(s_days, "---");
    set_font(s_days, &lv_font_big_80);
    lv_obj_set_style_text_color(s_days, lv_color_hex(C_WHITE), LV_PART_MAIN | LV_STATE_DEFAULT);
    lv_obj_t *day_unit = lv_label_create(cd_center);
    lv_label_set_text(day_unit, "天");
    set_font(day_unit, &lv_font_cjk_28);
    lv_obj_set_style_text_color(day_unit, lv_color_hex(C_GOLD), LV_PART_MAIN | LV_STATE_DEFAULT);
    lv_obj_set_style_pad_left(day_unit, 8, LV_PART_MAIN | LV_STATE_DEFAULT);

    s_bar = lv_bar_create(s_main);
    lv_obj_set_pos(s_bar, 40, 182);
    lv_obj_set_size(s_bar, W - 80, 10);
    lv_obj_set_style_bg_color(s_bar, lv_color_hex(0x223A66), LV_PART_MAIN | LV_STATE_DEFAULT);
    lv_obj_set_style_bg_color(s_bar, lv_color_hex(C_GOLD), LV_PART_INDICATOR | LV_STATE_DEFAULT);
    lv_bar_set_range(s_bar, 0, 100);

    /* Study card */
    lv_obj_t *card = lv_obj_create(s_main);
    lv_obj_set_pos(card, 40, 204);
    lv_obj_set_size(card, W - 80, 292);
    lv_obj_set_style_bg_color(card, lv_color_hex(C_CARD), LV_PART_MAIN | LV_STATE_DEFAULT);
    lv_obj_set_style_radius(card, 16, LV_PART_MAIN | LV_STATE_DEFAULT);
    lv_obj_set_style_border_width(card, 0, LV_PART_MAIN | LV_STATE_DEFAULT);

    s_badge = make_label(card, "今日精读", &lv_font_cjk_20, C_GOLD, 24, 10, 500);
    s_counter = make_label(card, "0 / 0", &lv_font_cjk_20, C_MUTED, 800, 10, 150);
    lv_obj_set_style_text_align(s_counter, LV_TEXT_ALIGN_RIGHT, LV_PART_MAIN | LV_STATE_DEFAULT);

    s_front = make_label(card, "", &lv_font_cjk_28, C_WHITE, 24, 42, 900);
    s_phonetic = make_label(card, "", &lv_font_cjk_20, C_MUTED, 24, 84, 900);
    s_meaning = make_label(card, "", &lv_font_cjk_20, C_GOLD, 24, 118, 900);
    s_extra = make_label(card, "", &lv_font_cjk_20, C_MUTED, 24, 170, 900);
    s_tip = make_label(card, "", &lv_font_cjk_20, 0x7FB2FF, 24, 224, 900);

    /* Action bar */
    s_mastered_lbl = make_label(s_main, "今日已掌握 0 / 0", &lv_font_cjk_20, C_MUTED, 40, 504, 320);
    make_button(s_main, "上一张", 40, 532, 150, 52, C_BLUE, on_prev);
    s_got_btn = make_button(s_main, "会了 ✓", 210, 524, 300, 64, C_GREEN, on_got);
    s_got_lbl = lv_obj_get_child(s_got_btn, 0);
    set_font(s_got_lbl, &lv_font_cjk_28);
    make_button(s_main, "下一张", 530, 532, 150, 52, C_BLUE, on_next);
    make_button(s_main, "设置", 834, 532, 150, 52, C_HEADER, on_open_settings);

    build_settings();
    lv_screen_load(s_main);
    ESP_LOGI(TAG, "UI ready");
    return ESP_OK;
}

void ui_open_settings(void)
{
    char buf[160];
    study_store_get_ssid(buf, sizeof(buf));
    lv_textarea_set_text(s_ssid_ta, buf);
    study_store_get_pass(buf, sizeof(buf));
    lv_textarea_set_text(s_pass_ta, buf);
    study_store_get_url(buf, sizeof(buf));
    lv_textarea_set_text(s_url_ta, buf);
    lv_screen_load(s_settings);
}
