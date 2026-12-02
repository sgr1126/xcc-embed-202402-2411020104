/**
  ******************************************************************************
  * @file    app_led.h
  * @brief   Three LED effects on TIM10_CH1 (PF6, active low).
  *
  *   mode 0 steady  : CCR1 = 800, fully on
  *   mode 1 blink   : CCR1 toggles 800 <-> 0 every 500 ms (1 s period)
  *   mode 2 breathe : CCR1 moves 0 -> 800 -> 0, one step every 5 ms
  *
  * Compare value 800 is larger than ARR and therefore always active; with
  * OCPolarity = LOW "active" drives PF6 low, and the LED is low-active, so a
  * larger CCR1 means a brighter LED.
  ******************************************************************************
  */
#ifndef __APP_LED_H
#define __APP_LED_H

#ifdef __cplusplus
extern "C" {
#endif

#include <stdint.h>

typedef enum
{
  APP_LED_STEADY = 0,
  APP_LED_BLINK,
  APP_LED_BREATH,
  APP_LED_MODE_COUNT
} AppLedMode;

/** @brief Start PWM and enter the power-on mode (steady). */
void App_Led_Init(void);

/**
  * @brief Advance the effect, call continuously from the main loop.
  * @note  Never blocks: it only compares the millisecond counter and writes
  *        CCR1 when the mode schedule says so.
  */
void App_Led_Task(void);

/** @brief Switch to the next mode and restart its phase cleanly. */
void App_Led_NextMode(void);

AppLedMode App_Led_GetMode(void);

/** @brief Current compare value, for tests and for the debugger. */
uint16_t App_Led_GetCompare(void);

/** @brief "STEADY", "BLINK" or "BREATH". */
const char *App_Led_GetModeName(void);

#ifdef __cplusplus
}
#endif

#endif /* __APP_LED_H */
