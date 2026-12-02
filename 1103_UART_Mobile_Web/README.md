# 1103_UART_Mobile_Web

DHT11 → STM32F407ZET6 → USB 串口 → 电脑网关 → 手机浏览器。本目录是第 7 次实验
（串口到网页网关）的完整交付：CubeMX/CubeIDE 固件工程、Python 上位机、网页、
自动化测试、实验报告与证据。

## 目录

| 路径 | 内容 |
| --- | --- |
| `1103_UART_Mobile_Web.ioc` | CubeMX 工程（HSE 8 MHz、SYSCLK 168 MHz、USART1、TIM6/7、FSMC、PC13） |
| `Core/` | 应用代码：`app_proto` 协议、`app_link` 链路、`app_clock`、`app_ui`、`dht11`、`lcd`、`seg` |
| `Drivers/` | STM32F4 HAL 与 CMSIS |
| `Makefile` | 命令行构建（与 CubeIDE Debug 同选项），`tools/build_firmware.ps1` 一键执行 |
| `build/` | 已编译产物：`.elf` `.hex` `.bin` `.map` |
| `host/` | 上位机：串口/网关/HTTP/网页，见 `host/README.md` |
| `tests/` | 44 项 Python 自动化测试（协议、缓存、HTTP、端到端） |
| `docs/protocol.md` | 上下行协议规范（含 0xFF 标记与旧版二进制 ACK 的取舍） |
| `docs/Lab7_Report.md` | 实验报告（含 T1–T10 验收表、排错案例、评分对照） |
| `evidence/` | 模拟模式端到端证据、构建日志说明 |
| `tools/` | 构建脚本、证据采集、CMSIS-DAP 烧写 |

## 三步跑起来（无开发板也能验证）

```powershell
# 1. 编译固件（0 error / 0 warning）
powershell -ExecutionPolicy Bypass -File tools\build_firmware.ps1

# 2. 启动网关（软件模拟；接实板时改成 --serial COMx）
python host\gateway.py --simulate
#    接上板子后会自动用电脑时间校时（默认每 60 s 一次），LCD 几秒内就显示当前时间

# 3. 浏览器打开
#    本机 http://127.0.0.1:8765/   手机 http://172.20.10.6:8765/（当前热点地址）
```

上板前先跑一次自检，它会列出 COM 口、热点地址、防火墙判定和手机应访问的 URL：

```powershell
powershell -ExecutionPolicy Bypass -File tools\preflight.ps1
```

`--simulate` 产生的一切数据在页面顶部与 API 的 `simulated` 字段中都会标明
「软件模拟」，不能当作实板测量结果。

## 常见问题

| 现象 | 处理 |
| --- | --- |
| 屏幕画面上下颠倒 / 文字倒着 | 面板扫描方向不对：网页"屏幕方向"里依次点 `0·0x28`、`1·0x68`、`2·0xA8`、`3·0xE8`，哪个正了就记下编号告诉我，我写死成默认值（`Core/Inc/lcd.h` 的 `LCD_ROTATION_DEFAULT`） |
| 手机打不开 `http://<电脑IP>:8765/` | 先跑 `tools\preflight.ps1` 看防火墙判定；再确认手机和电脑在同一热点、电脑用的是热点网卡地址 |
| 找不到 COM 口 | 换数据线/换 USB 口；`tools\preflight.ps1` 会列出系统识别的串口与设备名 |
| 连上却没有数据 | 用 `--verbose` 看是否收到 `BOOT`/`ENV`；只有 `ACK` 没有 `ENV` 说明传感器侧失败（看 LCD 的 `DHT11:` 状态） |

## 验证状态（如实标注）

| 项目 | 状态 |
| --- | --- |
| 固件编译 | ✅ 0 error / 0 warning（GCC 14.3.1，FLASH 38.1 KB / RAM 2.5 KB） |
| 上位机自动化测试 | ✅ 44 项通过（协议、缓存、HTTP、端到端、错位重同步） |
| 端到端数据链路 | ✅ 通过真实端口 8765/8766/9000 验证（模拟数据源） |
| 局域网通路 | ✅ 热点地址 `172.20.10.6:8765` 可访问、`8766` 确认仅回环；手机真机访问待测 |
| 屏幕方向 | ✅ 默认 `0x68` 实板显示正立；四个方向可在线切换 |
| 实板烧写与 DHT11 实测 | ✅ 已通过：COM3 上收到真实 `ENV`、自动校时 `TIME,OK,APPLIED`、非法日期被拒（见 `evidence/board_*`） |

## 关键设计一句话

上行为 ASCII 行（`ENV` / `ERR` / `ACK` / `TIME`），下行为七字节日期时间；
校时前先发**单个 `0xFF` 标记**让开发板丢弃半帧、恢复组包边界，再发真实日期；
网页每秒读缓存，只有收到 `TIME,<n>,OK,APPLIED` 才算校时成功，HTTP 202 只表示排队。
