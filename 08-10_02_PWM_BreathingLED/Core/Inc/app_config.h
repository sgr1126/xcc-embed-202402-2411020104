/**
  ******************************************************************************
  * @file    app_config.h
  * @brief   Every tunable of the LED effect in one place.
  *
  * The lab asks for two breathing speeds: about 2 s (basic) and about 4 s
  * (validation), while PWM frequency and the 0..800 compare range stay the
  * same.  Only the step per 5 ms is changed, so the PWM timer is untouched:
  *
  *   period 2000 ms -> half 1000 ms -> 200 steps of 5 ms -> step 4
  *   period 4000 ms -> half 2000 ms -> 400 steps of 5 ms -> step 2
  *
  * Override at build time with -DAPP_BREATH_PERIOD_MS=4000 (the Makefile
  * target "make BREATH_MS=4000" does exactly this).
  ******************************************************************************
  */
#ifndef __APP_CONFIG_H
#define __APP_CONFIG_H

/* PWM: TIM10_CH1, 168 MHz / (20+1) / (799+1) = 10 kHz, compare range 0..800 */
#define APP_PWM_MAX              800U

/* Blink: toggle between 0 and APP_PWM_MAX every 500 ms -> 1 s full period */
#define APP_BLINK_HALF_MS        500U

/* Breathing: one compare update every 5 ms */
#define APP_BREATH_INTERVAL_MS   5U

/* Full breathing period, 2000 ms (basic) or 4000 ms (validation) */
#ifndef APP_BREATH_PERIOD_MS
#define APP_BREATH_PERIOD_MS     2000U
#endif

/* Compare step derived from the period: 800 * 5 ms / (period / 2) */
#define APP_BREATH_STEP \
  ((uint16_t)((APP_PWM_MAX * APP_BREATH_INTERVAL_MS) / (APP_BREATH_PERIOD_MS / 2U)))

/* Only the two periods required by the lab are meaningful, and the derived
   step is pinned at compile time so a wrong parameter cannot slip through:
   2 s -> 4 counts every 5 ms, 4 s -> 2 counts every 5 ms. */
#if (APP_BREATH_PERIOD_MS == 2000U)
_Static_assert(APP_BREATH_STEP == 4U, "2 s breathing must step by 4 per 5 ms");
#elif (APP_BREATH_PERIOD_MS == 4000U)
_Static_assert(APP_BREATH_STEP == 2U, "4 s breathing must step by 2 per 5 ms");
#else
#error "APP_BREATH_PERIOD_MS must be 2000 or 4000 (2 s basic, 4 s validation)"
#endif

/* Key: K1 on PE0, pressed = low, 20 ms of stable level confirms the state */
#define APP_KEY_DEBOUNCE_MS      20U

/**
  * @brief Diagnostic build switch.
  *
  * 0   = normal lab build: power-on steady, K1 switches the mode.
  * >0  = demo build: the mode advances by itself every APP_DEMO_AUTOCYCLE_MS,
  *       so 常亮 / 闪烁 / 呼吸 can be checked even when the key row (P8 2-3)
  *       is not wired yet.  K1 keeps working in this build as well.
  *
  * Build with:  tools\build_firmware.ps1 -Variant demo
  */
#ifndef APP_DEMO_AUTOCYCLE_MS
#define APP_DEMO_AUTOCYCLE_MS    0U
#endif

#endif /* __APP_CONFIG_H */
