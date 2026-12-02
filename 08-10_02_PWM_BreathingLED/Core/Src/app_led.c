/**
  ******************************************************************************
  * @file    app_led.c
  * @brief   Steady / blink / breathe on TIM10_CH1, all time driven.
  ******************************************************************************
  */
#include "main.h"
#include "app_led.h"
#include "app_config.h"
#include "app_time.h"
#include "tim.h"

static AppLedMode s_mode;
static uint16_t   s_compare;
static uint8_t    s_breath_up;
static uint32_t   s_last_step_ms;
static uint8_t    s_blink_on;

/** @brief Write CCR1; 800 is allowed even though ARR is 799 (always active). */
static void Led_WriteCompare(uint16_t value)
{
  s_compare = value;
  __HAL_TIM_SET_COMPARE(&htim10, TIM_CHANNEL_1, value);
}

/** @brief Reset brightness, direction and timing base for the new mode. */
static void Led_EnterMode(AppLedMode mode)
{
  uint32_t now = App_Time_Millis();

  s_mode = mode;
  s_last_step_ms = now;

  switch (mode)
  {
    case APP_LED_BLINK:
      s_blink_on = 1U;
      Led_WriteCompare(APP_PWM_MAX);      /* start lit, then toggle */
      break;

    case APP_LED_BREATH:
      s_breath_up = 1U;
      Led_WriteCompare(0U);               /* start dark and rise */
      break;

    case APP_LED_STEADY:
    default:
      Led_WriteCompare(APP_PWM_MAX);
      break;
  }
}

void App_Led_Init(void)
{
  s_breath_up = 1U;
  s_blink_on = 1U;
  s_compare = 0U;

  (void)HAL_TIM_PWM_Start(&htim10, TIM_CHANNEL_1);

  Led_EnterMode(APP_LED_STEADY);
}

void App_Led_Task(void)
{
  uint32_t now = App_Time_Millis();
  uint32_t elapsed = (uint32_t)(now - s_last_step_ms);

  switch (s_mode)
  {
    case APP_LED_BLINK:
      if (elapsed >= APP_BLINK_HALF_MS)
      {
        s_last_step_ms = now;
        s_blink_on = (s_blink_on != 0U) ? 0U : 1U;
        Led_WriteCompare((s_blink_on != 0U) ? APP_PWM_MAX : 0U);
      }
      break;

    case APP_LED_BREATH:
      if (elapsed >= APP_BREATH_INTERVAL_MS)
      {
        /* Keep the 5 ms rhythm even if the loop was late by a little. */
        s_last_step_ms = now;

        if (s_breath_up != 0U)
        {
          if ((uint16_t)(s_compare + APP_BREATH_STEP) >= APP_PWM_MAX)
          {
            Led_WriteCompare(APP_PWM_MAX);
            s_breath_up = 0U;
          }
          else
          {
            Led_WriteCompare((uint16_t)(s_compare + APP_BREATH_STEP));
          }
        }
        else
        {
          if (s_compare <= APP_BREATH_STEP)
          {
            Led_WriteCompare(0U);
            s_breath_up = 1U;
          }
          else
          {
            Led_WriteCompare((uint16_t)(s_compare - APP_BREATH_STEP));
          }
        }
      }
      break;

    case APP_LED_STEADY:
    default:
      /* Nothing to do: CCR1 stays at APP_PWM_MAX. */
      break;
  }
}

void App_Led_NextMode(void)
{
  AppLedMode next = (AppLedMode)((s_mode + 1U) % APP_LED_MODE_COUNT);
  Led_EnterMode(next);
}

AppLedMode App_Led_GetMode(void)
{
  return s_mode;
}

uint16_t App_Led_GetCompare(void)
{
  return s_compare;
}

const char *App_Led_GetModeName(void)
{
  switch (s_mode)
  {
    case APP_LED_BLINK:  return "BLINK";
    case APP_LED_BREATH: return "BREATH";
    default:             return "STEADY";
  }
}
