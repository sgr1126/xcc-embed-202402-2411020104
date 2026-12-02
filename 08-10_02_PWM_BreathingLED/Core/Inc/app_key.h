/**
  ******************************************************************************
  * @file    app_key.h
  * @brief   K1 on PE0: EXTI captures the falling edge, the main loop debounces.
  *
  * Division of labour required by the lab:
  *   EXTI0 ISR  -> set one "candidate edge" flag, nothing else
  *   main loop  -> sample PE0 once per 1 ms tick, confirm 20 ms low (press)
  *                 and 20 ms high (release), then publish one press event
  ******************************************************************************
  */
#ifndef __APP_KEY_H
#define __APP_KEY_H

#ifdef __cplusplus
extern "C" {
#endif

#include <stdint.h>

/** @brief Clear the state; the EXTI line itself is configured by MX_GPIO_Init. */
void App_Key_Init(void);

/**
  * @brief Debounce state machine, call continuously from the main loop.
  * @note  It advances at most once per millisecond, so calling it in a tight
  *        loop costs one comparison and never blocks.
  */
void App_Key_Task(void);

/**
  * @brief Take one confirmed press.
  * @retval 1 when a press was pending, 0 otherwise.  Each physical press that
  *         passed the 20 ms test is reported exactly once.
  */
uint8_t App_Key_TakePress(void);

/** @brief Diagnostics: presses confirmed since reset. */
uint32_t App_Key_PressCount(void);

#ifdef __cplusplus
}
#endif

#endif /* __APP_KEY_H */
