# evidence —— 证据清单（务必区分"模拟"与"实板"）

## 这里有什么

| 文件 | 内容 | 数据来源 |
| --- | --- | --- |
| `sim_gateway.log` | 网关启动横幅：模式、串口后端、三个端口、IP | 真实进程输出 |
| `sim_api_data.json` | `/api/data` 完整响应（含 180 点历史上限、状态、同步状态） | 模拟器 |
| `sim_sync_flow.txt` | `POST /api/sync` 的 202 响应 + 最终 `confirmed`（ack=8） | 模拟器 |
| `sim_stream_9000.txt` | 9000 端口抓到的原始行：`ACK,1 → TIME,1,INVALID,PROBE → ACK,2..8 → TIME,8,OK,APPLIED` | 模拟器 |
| `sim_summary.txt` | 上述结果的摘要 | 模拟器 |
| `lan_hotspot_check.txt` | 用热点地址 `172.20.10.6` 访问 8765/8766/9000 的真实结果（含监听地址） | 真实网络，模拟数据 |
| `board_first_boot_rotated.png` | 实板首张照片：LCD 显示 `00:00:28`/`2026-01-01 Thursday`/`Temp 32.3C`/`Humi 84.0%RH`/`DHT11: OK`，数码管同步 `000028`；**画面 180° 倒置**（丝印是正的，排除拍摄方向） | 真实硬件，修复前 |
| `board_gateway.log` | 实板串口原始行：`ACK,1 → TIME,1,INVALID,PROBE → ACK,2..8 → TIME,8,OK,APPLIED`，随后每 2.1 s 一条 `ENV` | **真实硬件** |
| `board_selftest.txt` | `tools/board_selftest.py` 的完整输出：非法日期被拒（BAD_MONTH、时钟不跳）＋再次应用（OK/APPLIED，与电脑差 2 s） | **真实硬件** |
| `board_api_data.json` | 实板在线时的 `/api/data`：`simulated=false`、真实温湿度、`sync=confirmed` | **真实硬件** |

**这些文件全部来自 `SimulatedDevice`，不是 DHT11 的测量值。**
它们证明的是：串口解析、缓存、HTTP、校时握手、端口分工这条软件链路是通的。

> 注：`sim_*.log/txt` 与 `board_gateway.log` 里的启动横幅、注释写的是当时的工程名
> `Spark_DHT11_Web`；这些是历史抓包，未做改写，以免篡改证据。工程已于 2026-12-02
> 更名为 `1103_UART_Mobile_Web`，功能与协议完全不变。

## 如何重新生成

```powershell
cd 1103_UART_Mobile_Web
python tools/evidence_sim.py
```

脚本会启动真实的网关进程（真实端口 8765/8766/9000），用页面同款 API 驱动一遍，
结束后关闭进程并覆盖本目录文件。

## 实板证据需要补什么（当前为空）

接上开发板后，请补充以下内容，并把 `evidence/` 中的文件名保持英文：

| 建议文件名 | 内容 | 对应验收 |
| --- | --- | --- |
| `board_lcd.jpg` | LCD 显示时间、温湿度、`UP/DN/A` 行 | T1 |
| `board_env_serial.png` | 串口助手中的 `ENV` 行 | T2 |
| `pc_page.png` | 电脑浏览器页面（真实数值） | T3 |
| `phone_page.jpg` | 手机浏览器页面，地址栏可见 `http://<电脑IP>:8765` | T4 |
| `phone_sync.png` | 点击校时后页面显示"校时成功"、LCD 同步变化 | T5 |
| `bad_date.png` | 发送非法日期（如 13 月）后被拒绝，时钟未变 | T6 |
| `sensor_error.png` | 故障注入后页面"传感器异常"、保留旧值 | T7 |
| `stale.png` | 停止有效数据 7 s 后页面"数据过期" | T8 |
| `replug.png` | 拔插 USB 的断开与恢复 | T9 |
| `server_down.png` | 停止网关后页面的"服务不可用" | T10 |

每张图请在报告 §8 的表格中填入"实际/证据"列，未做的保持"未实测"，
不要用模拟通过替代实板验收。
