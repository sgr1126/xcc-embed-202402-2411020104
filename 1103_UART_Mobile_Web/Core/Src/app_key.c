/**
  ******************************************************************************
  * @file    app_key.c
  * @brief   Key events from PE0/PE1/PE2 with main-loop debouncing.
  ******************************************************************************
  */
#include "main.h"
#include "app_key.h"
#include "app_clock.h"

#define APP_KEY_DEBOUNCE_MS  200U

volatile uint32_t g_key_presses;

static volatile uint8_t s_pending[3];
static uint32_t s_last_ms[3];

void App_Key_IRQ(uint8_t key)
{
  if (key < 3U)
  {
    s_pending[key] = 1U;
  }
}

void App_Key_Task(void)
{
  uint32_t now = HAL_GetTick();

  for (uint8_t i = 0; i < 3U; i++)
  {
    if (s_pending[i] == 0U)
    {
      continue;
    }
    if ((uint32_t)(now - s_last_ms[i]) < APP_KEY_DEBOUNCE_MS)
    {
      continue;
    }
    s_pending[i] = 0U;
    s_last_ms[i] = now;
    g_key_presses++;
    Clock_Adjust(i);
  }
}
