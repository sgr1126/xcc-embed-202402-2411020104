/**
  ******************************************************************************
  * @file    app_time.c
  * @brief   1 ms application counter, incremented from the TIM6 interrupt.
  ******************************************************************************
  */
#include "app_time.h"

/* A 32-bit aligned word is read and written atomically on Cortex-M4, so the
   main loop needs no critical section to read it. */
static volatile uint32_t s_millis;

void App_Time_Init(void)
{
  s_millis = 0U;
}

void App_Time_Tick(void)
{
  s_millis++;
}

uint32_t App_Time_Millis(void)
{
  return s_millis;
}
