# 第三方组件与字体说明

本项目代码以 MIT 许可证发布（见 `LICENSE`）。以下为构建/运行所依赖的第三方组件与资源，版权归各自作者所有。

## ESP-IDF 组件（由组件管理器自动拉取）

| 组件 | 许可证 |
|---|---|
| [ESP-IDF 6.1](https://github.com/espressif/esp-idf) | Apache-2.0 |
| [LVGL 9](https://github.com/lvgl/lvgl) | MIT |
| `espressif/esp_lvgl_port` | Apache-2.0 |
| `espressif/esp_lcd_touch_gt911`、`espressif/esp_lcd_touch` | Apache-2.0 |
| `espressif/esp_wifi_remote`、`espressif/esp_hosted`、`espressif/eppp_link`、`espressif/esp_serial_slave_link` | Apache-2.0 |
| `espressif/cjson` (cJSON) | MIT |

组件清单见 `firmware/main/idf_component.yml`，实际许可文本随组件下载在 `firmware/managed_components/` 下。

## 构建工具

- `lv_font_conv`（MIT）与 `opentype.js`（MIT）：仅用于离线生成字库 C 文件，不进入固件运行依赖。

## 字库资源（重要）

`firmware/components/fonts/lv_font_*.c` 由 `gen_fonts.py` 调用 `lv_font_conv` 从本机 Windows 系统字体转换生成：

- `simhei.ttf`（SimHei 黑体）：中文、ASCII、常用数理符号
- `segoeui.ttf`（Segoe UI）：IPA 音标、上下标
- `seguisym.ttf`（Segoe UI Symbol）：✓ 等符号

这些系统字体属于微软公司，**不随 MIT 许可证授权再分发**。仓库内附带生成的字库 C 文件是为了开箱即编译、方便个人学习与本地使用；若要将本项目用于商业分发或公开发布二进制产品，请自行替换为 SIL OFL / Apache 等开放许可字体（例如 Noto Sans SC + DejaVu Sans）后重新生成字库：

```bash
set GAOKAO_FONT_CJK=C:\path\to\NotoSansSC-Regular.ttf
set GAOKAO_FONT_LATIN=C:\path\to\DejaVuSans.ttf
set GAOKAO_FONT_SYMBOL=C:\path\to\DejaVuSans.ttf
python firmware/components/fonts/gen_fonts.py
```

（Linux/macOS 使用 `export` 设置同名环境变量。）

## 题库内容

`bank/` 与 `content/` 中的学习卡片为本项目原创整理，供个人学习使用。
