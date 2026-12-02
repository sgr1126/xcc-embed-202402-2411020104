# host —— 上位机（串口 → HTTP → 手机）

纯标准库即可运行；装了 pyserial 会自动优先使用，没装则走内置 Win32 串口后端。

## 启动

```powershell
python gateway.py --list-ports                 # 看有哪些 COM 口
python gateway.py --serial COM7                # 接实板
python gateway.py --simulate                   # 无板演示（数据标为模拟）
python gateway.py --tcp 192.168.137.20:9100    # 远端/透传桥
```

常用参数：

| 参数 | 默认 | 说明 |
| --- | --- | --- |
| `--port` | 8765 | 主 HTTP，绑定 `0.0.0.0`，手机用这个 |
| `--loopback-port` | 8766 | 仅 `127.0.0.1`，本机自检；`0` 关闭 |
| `--stream-port` | 9000 | 只读原始行流（telnet 观察 ACK/TIME） |
| `--history` | 180 | 内存中保留的样本数 |
| `--auto-sync` | 60 | 自动校时间隔（秒），`0` 关闭；串口打开后 1 s 内先校一次 |
| `--verbose` | 关 | 打印每一行协议 |

## HTTP 接口

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/` | 页面 |
| GET | `/api/data` | 最新样本 + 状态 + 历史 + 校时状态（`Cache-Control: no-store`） |
| POST | `/api/sync` | 排队校时，**202** 仅表示已排队 |
| POST | `/api/rotate` | 切换 LCD 扫描方向，body `{"index":0..3}`（现场标定用） |
| GET | `/api/sync` | 当前校时状态快照 |
| GET | `/api/health` | 轻量健康检查 |

`/api/data` 关键字段：

```json
{
  "simulated": false,
  "device": {"connected": true, "port": "serial:COM7", "reconnects": 0},
  "sample": {"seq": 12, "t": 26.5, "h": 58.0, "device_clock": "16:20:05", "recv_time": "16:20:07"},
  "status": {"state": "OK", "age_s": 1.2, "stale_after_s": 7.0, "error": null},
  "history": [{"t": 26.5, "h": 58.0, "ts": 1796114331.5}],
  "sync": {"state": "confirmed", "request_id": 1, "ack": 8, "detail": "TIME confirmed by the board"}
}
```

`status.state`：`OK` / `ERROR` / `STALE` / `DISCONNECTED` / `NO_DATA`。
`sync.state`：`idle` / `queued` / `wait_probe` / `wait_frame` / `confirmed` / `failed`。

## 行为约定

- 串口读取在单独线程，HTTP 只读内存，浏览器请求永远不碰串口。
- 断线后每 1–3 s 重连；断开期间状态为 `DISCONNECTED`，不显示"正常"。
- 传感器失败保留旧值并标记 `ERROR`；超过 7 s 无有效样本转 `STALE`。
- 历史最多 180 点，仅内存，重启清空。
- 校时只有收到 `TIME,<n>,OK,APPLIED` 才算成功；202、HTTP 200 都不算。

## 测试

```powershell
cd ..
python -m unittest discover -s tests -v
```

## 文件

| 文件 | 作用 |
| --- | --- |
| `gateway.py` | 命令行入口，装配所有部件 |
| `protocol.py` | 行解析、七字节编码、校时状态机 |
| `store.py` | 缓存与状态推导 |
| `transport.py` | pyserial / Win32 / TCP 三种字节通道 |
| `link.py` | 串口线程、分发、重连 |
| `webapi.py` | HTTP 服务与 9000 行流 |
| `simdevice.py` | 设备模拟器（同协议） |
| `static/index.html` | 页面 |
