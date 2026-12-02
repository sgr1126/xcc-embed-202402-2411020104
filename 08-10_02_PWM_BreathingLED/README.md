# 08-10_02_PWM_BreathingLED

STM32F407ZET6 + HAL：K1（PE0）循环切换 **常亮 / 闪烁 / 呼吸** 三种灯效，
呼吸周期提供 **2 s（基础）** 与 **4 s（验证）** 两个可复现版本。

## 硬件连接

| 信号 | 引脚 | 说明 |
| --- | --- | --- |
| K1 | PE0 | 上拉输入，按下为低；P8 的 2、3 脚短接使该行接地（1 脚不接） |
| L7 | PF6 | TIM10_CH1，AF3，**低电平点亮** |
| 调试 | SWD | 板载 CMSIS-DAP，PA13/PA14 |

## 关键配置

| 外设 | 输入时钟 | PSC | ARR | 结果 |
| --- | --- | --- | --- | --- |
| TIM6 | 84 MHz（APB1 定时器） | 83 | 999 | 1 ms 应用节拍，更新中断 |
| TIM10_CH1 | 168 MHz（APB2 定时器） | 20 | 799 | **10 kHz** PWM，PWM1 + 低极性，CCR1 预装载 |
| EXTI0 | — | — | — | PE0 下降沿，优先级 5 |
| SysTick | 168 MHz | — | — | 保留给 HAL 时基 |

时钟树：HSE 8 MHz → PLLM 4 / PLLN 168 / PLLP 2 → SYSCLK 168 MHz，
AHB /1、APB1 /4（定时器 84 MHz）、APB2 /2（定时器 168 MHz）。

## 编译

```powershell
powershell -ExecutionPolicy Bypass -File tools\build_firmware.ps1            # 2 s 版本
powershell -ExecutionPolicy Bypass -File tools\build_firmware.ps1 -Variant 4s  # 4 s 版本
powershell -ExecutionPolicy Bypass -File tools\build_firmware.ps1 -Variant both
```

产物：

| 文件 | 呼吸周期 | 用途 |
| --- | --- | --- |
| `build/08-10_02_PWM_BreathingLED.hex` | 2 s | **交付版**：上电常亮，K1 切换 |
| `build/08-10_02_PWM_BreathingLED_4s.hex` | 4 s | 改速验证版 |
| `build/08-10_02_PWM_BreathingLED_demo.hex` | 2 s | **诊断版**：每 4 s 自动切换模式，无按键也能看全三种效果 |

```powershell
powershell -ExecutionPolicy Bypass -File tools\build_firmware.ps1 -Variant demo
```

CubeIDE 里也可以直接 Import 本目录后 Build/Run；`.ioc` 可用 CubeMX 打开核对。

## 下载与调试

| 文件 | 作用 |
| --- | --- |
| `08-10_02_PWM_BreathingLED Debug.launch` | CubeIDE 的调试/运行配置：下载 `Debug/08-10_02_PWM_BreathingLED.elf`、启动 OpenOCD |
| `08-10_02_PWM_BreathingLED Debug.cfg` | OpenOCD 配置：**CMSIS-DAP + SWD**、4 MHz、`reset_config none`（板桥无独立 SRST） |
| `tools/cmsis-dap.cfg` + `tools/flash_openocd.ps1` | 命令行烧写，带 `cmsis-dap quirk enable`，用于 CubeIDE 连不上时 |

- CubeIDE：`Run`（或 `Debug`）即可，用的是上面那对 `.launch/.cfg`；
- 命令行：`powershell -ExecutionPolicy Bypass -File tools\flash_openocd.ps1 -Variant 4s`，
  需要 `-OpenOcd` 与 `-Scripts` 指向完整 OpenOCD（CubeIDE 自带的那份没有 target 脚本）；
- 板子没有独立复位线，所以 `.cfg` 里用 `reset_config none`，复位由调试器发 `SYSRESETREQ`。


## 切换呼吸速度

只有一个参数：

```
Core/Inc/app_config.h:  APP_BREATH_PERIOD_MS   2000 或 4000
```

步长由它推导（`800 × 5 ms ÷ (周期/2)`）：2 s → **4**，4 s → **2**。
`app_config.h` 里有 `_Static_assert`，参数写错（或改成别的周期）**编译直接失败**，
不会出现"改了参数但效果没变"的隐性错误。

## 目录

| 路径 | 内容 |
| --- | --- |
| `08-10_02_PWM_BreathingLED.ioc` | CubeMX 工程（TIM6/TIM10/EXTI0/GPIO） |
| `Core/Src/app_key.c` | EXTI 候选标志 + 1 ms 采样、20 ms 消抖状态机 |
| `Core/Src/app_led.c` | 三种灯效与 CCR1 更新 |
| `Core/Src/app_time.c` | TIM6 提供的 1 ms 计数 |
| `Core/Src/main.c` | 初始化与主循环（取事件 → 切模式 → 更新灯效） |
| `docs/Report_PWM_BreathingLED.md` | 实验报告（含计算、测试表、思考题） |
| `08-10_02_PWM_BreathingLED Debug.launch` | CubeIDE 调试配置 |
| `08-10_02_PWM_BreathingLED Debug.cfg` | OpenOCD / CMSIS-DAP 配置 |
| `tools/calc_timing.py` | 参数计算器（可复算报告中的每个数字） |
| `tools/build_firmware.ps1` | 命令行构建 |
| `tools/flash_openocd.ps1` | 命令行烧写（可选） |

## 验证状态

| 项目 | 状态 |
| --- | --- |
| 编译（2 s / 4 s） | ✅ 0 error / 0 warning（GCC 14.3.1） |
| 呼吸步长推导 | ✅ 编译期 `_Static_assert` 固定为 4 / 2 |
| 参数计算 | ✅ `tools/calc_timing.py` 全部断言通过 |
| 上板实测（亮度、周期、按键） | ⬜ 待上板，报告 §7 已留出记录表 |
