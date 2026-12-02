/**
  ******************************************************************************
  * @file    app_time.h
  * @brief   1 ms application tick fed by the TIM6 update interrupt.
  *
  * HAL_GetTick()/SysTick keeps serving HAL_Delay() and the HAL timeouts, so the
  * application keeps its own counter and the two never fight over one source.
  ******************************************************************************
  */
#ifndef __APP_TIME_H
#define __APP_TIME_H

#ifdef __cplusplus
extern "C" {
#endif

#include <stdint.h>

/** @brief Reset the counter (call once before starting TIM6). */
void App_Time_Init(void);

/** @brief +1 ms, called from HAL_TIM_PeriodElapsedCallback(TIM6). */
void App_Time_Tick(void);

/** @brief Milliseconds since App_Time_Init(); wraps after ~49 days. */
uint32_t App_Time_Millis(void);

#ifdef __cplusplus
}
#endif

#endif /* __APP_TIME_H */
