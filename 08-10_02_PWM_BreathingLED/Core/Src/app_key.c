/**
  ******************************************************************************
  * @file    app_key.c
  * @brief   EXTI candidate flag plus a 1 ms debounce state machine.
  *
  * The interrupt only records that an edge happened.  All timing decisions are
  * made in App_Key_Task(), which runs in the main loop and is paced by the TIM6
  * millisecond counter, so no delay is ever executed inside an ISR.
  ******************************************************************************
  */
#include "main.h"
#include "app_key.h"
#include "app_config.h"
#include "app_time.h"

/* Debounce phases. */
#define KEY_PHASE_IDLE       0U
#define KEY_PHASE_PRESS      1U
#define KEY_PHASE_HELD       2U
#define KEY_PHASE_RELEASE    3U

/* Give up waiting for a stable level after this long (bounce or noise). */
#define KEY_GIVE_UP_MS       (4U * APP_KEY_DEBOUNCE_MS)

static volatile uint8_t  s_edge_pending;   /* written by EXTI, taken by loop */
static volatile uint8_t  s_press_events;   /* confirmed presses, taken by app  */

static uint8_t  s_phase;
static uint8_t  s_stable_ms;               /* consecutive samples of one level */
static uint32_t s_phase_ms;                /* phase entry time                 */
static uint32_t s_last_sample_ms;
static uint32_t s_press_count;

/* ------------------------------------------------------------------------- */
/* Interrupt side                                                            */
/* ------------------------------------------------------------------------- */

void HAL_GPIO_EXTI_Callback(uint16_t GPIO_Pin)
{
  if (GPIO_Pin == GPIO_PIN_0)
  {
    /* One flag means "at least one candidate edge"; the count is not needed
       because a second edge inside 20 ms is bounce by definition. */
    s_edge_pending = 1U;
  }
}

/* ------------------------------------------------------------------------- */
/* Main loop side                                                            */
/* ------------------------------------------------------------------------- */

/** @brief Atomically take and clear the candidate-edge flag. */
static uint8_t Key_TakeEdge(void)
{
  uint8_t taken = 0U;

  __disable_irq();
  if (s_edge_pending != 0U)
  {
    s_edge_pending = 0U;
    taken = 1U;
  }
  __enable_irq();

  return taken;
}

void App_Key_Init(void)
{
  s_edge_pending = 0U;
  s_press_events = 0U;
  s_phase = KEY_PHASE_IDLE;
  s_stable_ms = 0U;
  s_phase_ms = App_Time_Millis();
  s_last_sample_ms = s_phase_ms;
  s_press_count = 0U;
}

void App_Key_Task(void)
{
  uint32_t now = App_Time_Millis();
  uint8_t  pressed;

  /* Sample exactly once per millisecond; a faster loop is simply ignored. */
  if (now == s_last_sample_ms)
  {
    return;
  }
  s_last_sample_ms = now;

  pressed = (HAL_GPIO_ReadPin(GPIOE, GPIO_PIN_0) == GPIO_PIN_RESET) ? 1U : 0U;

  switch (s_phase)
  {
    case KEY_PHASE_IDLE:
      if (Key_TakeEdge() != 0U)
      {
        s_phase = KEY_PHASE_PRESS;
        s_stable_ms = 0U;
        s_phase_ms = now;
      }
      break;

    case KEY_PHASE_PRESS:
      if (pressed != 0U)
      {
        s_stable_ms++;
        if (s_stable_ms >= APP_KEY_DEBOUNCE_MS)
        {
          s_press_count++;
          __disable_irq();
          s_press_events++;
          __enable_irq();
          s_phase = KEY_PHASE_HELD;
          s_stable_ms = 0U;
        }
      }
      else
      {
        s_stable_ms = 0U;
        if ((uint32_t)(now - s_phase_ms) > KEY_GIVE_UP_MS)
        {
          s_phase = KEY_PHASE_IDLE;   /* a glitch, not a press */
        }
      }
      break;

    case KEY_PHASE_HELD:
      /* One press is reported already; wait for the contact to open again. */
      if (pressed == 0U)
      {
        s_phase = KEY_PHASE_RELEASE;
        s_stable_ms = 0U;
        s_phase_ms = now;
      }
      break;

    case KEY_PHASE_RELEASE:
    default:
      if (pressed == 0U)
      {
        s_stable_ms++;
        if (s_stable_ms >= APP_KEY_DEBOUNCE_MS)
        {
          s_phase = KEY_PHASE_IDLE;   /* ready for the next press */
          s_stable_ms = 0U;
        }
      }
      else
      {
        s_stable_ms = 0U;
        if ((uint32_t)(now - s_phase_ms) > KEY_GIVE_UP_MS)
        {
          s_phase = KEY_PHASE_HELD;   /* still held after all */
        }
      }
      break;
  }
}

uint8_t App_Key_TakePress(void)
{
  uint8_t taken = 0U;

  __disable_irq();
  if (s_press_events != 0U)
  {
    s_press_events--;
    taken = 1U;
  }
  __enable_irq();

  return taken;
}

uint32_t App_Key_PressCount(void)
{
  return s_press_count;
}
