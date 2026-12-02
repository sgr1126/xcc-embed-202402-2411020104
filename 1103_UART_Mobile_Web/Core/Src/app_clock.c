/**
  ******************************************************************************
  * @file    app_clock.c
  * @brief   Software clock: TIM6 tick, frame application, key adjustment.
  ******************************************************************************
  */
#include "main.h"
#include "app_clock.h"

volatile AppClock g_clock;
volatile uint8_t g_date_fresh;

static const char *const k_week_names[7] =
{
  "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"
};

void Clock_Init(void)
{
  g_clock.year  = 26;
  g_clock.month = 1;
  g_clock.day   = 1;
  g_clock.week  = 4;      /* 2026-01-01 is a Thursday */
  g_clock.hour  = 0;
  g_clock.min   = 0;
  g_clock.sec   = 0;
  g_date_fresh  = 1;
}

void Clock_IncSecond(void)
{
  if (++g_clock.sec >= 60U)
  {
    g_clock.sec = 0;
    if (++g_clock.min >= 60U)
    {
      g_clock.min = 0;
      if (++g_clock.hour >= 24U)
      {
        /* Base version: the date is not advanced at midnight. */
        g_clock.hour = 0;
      }
    }
  }
}

void Clock_Get(AppClock *out)
{
  HAL_NVIC_DisableIRQ(TIM6_DAC_IRQn);
  *out = g_clock;
  HAL_NVIC_EnableIRQ(TIM6_DAC_IRQn);
}

ProtoFrameResult Clock_ApplyPacket(const uint8_t *frame)
{
  ProtoFrameResult result = Proto_Validate(frame);

  if (result != PROTO_FRAME_OK)
  {
    /* Nothing is written on rejection: the running clock stays untouched. */
    return result;
  }

  /* Commit all seven fields with the 1 Hz tick masked. */
  HAL_NVIC_DisableIRQ(TIM6_DAC_IRQn);
  g_clock.year  = frame[0];
  g_clock.month = frame[1];
  g_clock.day   = frame[2];
  g_clock.week  = frame[3];
  g_clock.hour  = frame[4];
  g_clock.min   = frame[5];
  g_clock.sec   = frame[6];
  HAL_NVIC_EnableIRQ(TIM6_DAC_IRQn);

  g_date_fresh = 1U;
  return PROTO_FRAME_OK;
}

const char *Clock_WeekName(uint8_t week)
{
  if (week < 1U || week > 7U)
  {
    return "?";
  }
  return k_week_names[week - 1U];
}

void Clock_Adjust(uint8_t field)
{
  HAL_NVIC_DisableIRQ(TIM6_DAC_IRQn);
  switch (field)
  {
    case 0U:
      g_clock.hour = (uint8_t)((g_clock.hour + 1U) % 24U);
      break;
    case 1U:
      g_clock.min = (uint8_t)((g_clock.min + 1U) % 60U);
      break;
    default:
      g_clock.sec = (uint8_t)((g_clock.sec + 1U) % 60U);
      break;
  }
  HAL_NVIC_EnableIRQ(TIM6_DAC_IRQn);
}
