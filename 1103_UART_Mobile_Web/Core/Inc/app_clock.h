/**
  ******************************************************************************
  * @file    app_clock.h
  * @brief   Software clock kept by TIM6 (1 Hz), set by the 7-byte UART frame.
  *
  * The base version deliberately does NOT use the RTC: the clock is rebuilt at
  * every reset, the date does not roll over at midnight and it does not
  * survive a power cut.  All three limits are documented in the report.
  ******************************************************************************
  */
#ifndef __APP_CLOCK_H
#define __APP_CLOCK_H

#ifdef __cplusplus
extern "C" {
#endif

#include <stdint.h>
#include "app_proto.h"

typedef struct
{
  uint8_t year;   /* 0..99, meaning 2000..2099 */
  uint8_t month;  /* 1..12 */
  uint8_t day;    /* 1..31, checked against month and leap year */
  uint8_t week;   /* 1..7, Monday..Sunday (input field only) */
  uint8_t hour;   /* 0..23 */
  uint8_t min;    /* 0..59 */
  uint8_t sec;    /* 0..59 */
} AppClock;

extern volatile AppClock g_clock;
extern volatile uint8_t g_date_fresh;   /* set when a frame was applied */

/** @brief Reset to the documented power-on value (2026-01-01 Thursday 00:00:00). */
void Clock_Init(void);

/** @brief One second tick, called from the TIM6 interrupt. */
void Clock_IncSecond(void);

/** @brief Copy a consistent snapshot (TIM6 interrupt is masked while copying). */
void Clock_Get(AppClock *out);

/**
  * @brief Validate and, when valid, apply one complete 7-byte frame.
  * @note  Validation is delegated to Proto_Validate so the board and the host
  *        unit tests share one rule set.  All seven fields are written with
  *        the TIM6 interrupt masked, so the 1 Hz tick can never observe a
  *        half-updated date.
  * @retval PROTO_FRAME_OK when applied, otherwise the first failing field.
  */
ProtoFrameResult Clock_ApplyPacket(const uint8_t *frame);

/** @brief "Monday" .. "Sunday"; index is week-1, caller must validate 1..7. */
const char *Clock_WeekName(uint8_t week);

/**
  * @brief User time adjustment from PE0/PE1/PE2.
  * @param field 0 = hour, 1 = minute, 2 = second.
  */
void Clock_Adjust(uint8_t field);

#ifdef __cplusplus
}
#endif

#endif /* __APP_CLOCK_H */
