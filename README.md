# 2027 高考倒计时 · 每日精读（ESP32-P4-Nano + 7 寸触摸屏）

一块微雪 **ESP32-P4-Nano** 配 **W700BH018I-30Z 7 寸 MIPI 触摸屏**（1024×600，JD9165BA + GT911）做的桌面高考倒计时与每日学习卡片机：

- **倒计时**：常显距 2027-06-07 的大号天数，带总进度条；连上 WiFi 后自动 SNTP 校时。
- **每日内容**：按当天日期从网址 `GET /content/YYYY-MM-DD.json` 拉取 8 张精读卡（英语 2、语文 1、地理 1、数学 2、物理 1、化学 1），涵盖高频词、名句默写、文言实虚词、概念、公式、定理定律、化学方程式与解题规律。
- **会了**：点屏幕上的大号「会了 ✓」按钮，本地 NVS 记录掌握状态、异步 `POST /progress` 上报到服务器，并自动跳到下一张未掌握的卡。
- **离线可用**：固件内置全部 140 张卡（与线上每日轮换算法完全一致），没设网址或断网时照常使用。
- **设置页**：屏幕键盘输入 WiFi 名称/密码、内容网址、访问令牌 Token；也可串口命令配置。

> 私有仓库与线上部署：GitHub Pages 不能直接托管私有仓库，所以配套了零依赖的 `server/serve.py` + Web 管理后台，局域网和线上 VPS / Docker / Caddy HTTPS 均可直接使用。详见 `docs/服务端部署与管理后台.md`。

> 注意：Nano 板载 ESP32-C6 从机仅支持 **2.4 GHz WiFi**，SSID 不能填 `xxx_5G`。联网成功或 SNTP 校时完成、以及每天跨零点时，固件会自动重新拉取当天内容。

## 目录

| 路径 | 说明 |
|---|---|
| `firmware/` | ESP-IDF 6.1.1 独立固件工程（不依赖 386 模拟器） |
| `bank/` | 题库源数据，6 个 JSON 文件，共 140 张卡 |
| `content/` | 生成好的 168 份每日 JSON（2026-12-22 ~ 2027-06-07）+ `index.json` |
| `content/generate.py` | 从 `bank/` 重新生成每日 JSON 和固件内置题库 `content_builtin.h` |
| `server/` | 内容服务 + Web 管理后台（serve.py / store.py / auth.py / admin_ui.py / Dockerfile） |
| `docs/` | 硬件定值、接口协议、构建烧录、服务端部署与管理后台说明 |

## 快速开始

### 1. 启动内容服务（PC 上）

```bash
python server/serve.py --port 8765
```

终端会打印电脑的局域网 IP，例如 `http://192.168.1.23:8765`，以及管理后台 `http://192.168.1.23:8765/admin`（首次启动随机生成管理员密码并打印在控制台，也可用 `GAOKAO_ADMIN_PASSWORD` 环境变量指定）。手机/开发板需在同一个 WiFi 下。

### 2. 构建并烧录固件

```powershell
& "firmware\build.ps1"
```

完整三件套（新板必须烧全，不要只烧 app）：

```powershell
$py = "C:/Espressif/tools/python/v6.1.1/venv/Scripts/python.exe"
$b  = "D:/hardware/esp32p4nano/gaokao2027-p4/firmware/build"
& $py -m esptool --chip esp32p4 --port COM6 --baud 460800 --no-stub `
  --before default-reset --after hard-reset write-flash `
  --flash-mode dio --flash-freq 80m --flash-size 16MB `
  0x2000 "$b/bootloader/bootloader.bin" `
  0x8000 "$b/partition_table/partition-table.bin" `
  0x10000 "$b/gaokao2027.bin"
```

### 3. 配置 WiFi 与内容网址

**屏幕操作**：点右下角「设置」→ 输入 WiFi SSID/密码、内容网址、访问令牌 Token → 点输入框弹出屏幕键盘，按勾保存。

若服务端开启了设备访问令牌（后台「系统 → 设备访问令牌」生成，或 `GAOKAO_DEVICE_TOKEN` 指定），板子必须填入同一串令牌，否则读取内容和上报「会了」会返回 401；留空则不发送令牌头。

**串口操作**（115200）：

```text
wifi <ssid> <password>
url http://192.168.1.23:8765
token <服务端令牌>          # 单独输 token 可清除
status                      # 只显示 token=set / none，不回显明文
reload
time 2026-12-22 14:30:00
clear
help
```

配好后屏幕顶部状态栏显示 `WiFi · 校时OK · 网址`。

### 4. 修改题库

编辑 `bank/*.json`（字段：`id / subject / kind / front / phonetic / meaning / extra / tip`），然后：

```bash
python content/generate.py
python firmware/components/fonts/gen_fonts.py
```

第二步重新生成字库，确保新加的汉字能显示（现有字库覆盖当前题库与 UI 全部 1362 个字符 + 常用数理符号与音标）。再重新编译烧录即可。也可以直接用管理后台「题库管理」在线增删改并一键重新生成每日内容。

## 硬件定值（已实机验证）

| 项 | 值 |
|---|---|
| 屏 | W700BH018I-30Z / JD9165BA，1024×600 RGB565，2-lane MIPI-DSI |
| DPI / DSI | 48 MHz / 400 Mbps（带宽下限 384 Mbps； IDF 6.1 下 50/51 MHz 会触发 hfp 补偿出黑线） |
| 触摸 | GT911，I2C0，SDA=GPIO7 / SCL=GPIO8，400 kHz，0x5D 优先、0x14 备用 |
| 背光 | Nano 板载 I2C LDO 0x45 寄存器 0x96（I2C1，100 kHz） |
| WiFi | 板载 ESP32-C6 从机，esp_hosted SDIO |
| 复位 | GPIO23 |

详见 `docs/硬件与驱动.md`。
