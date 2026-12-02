/**
  ******************************************************************************
  * @file    seg.c
  * @brief   TIM7 driven multiplexing of the six on-board 7-segment digits.
  *
  * A single 16-bit write to NE3 loads both the digit select (high byte, one
  * active-low line) and the segment pattern (low byte), as on the course board.
  * The displayed value is HHMMSS taken from the software clock.
  ******************************************************************************
  */
#include "main.h"
#include "seg.h"
#include "app_clock.h"

#define SEG_NE3  ((volatile uint16_t *)0x68000000UL)

/* Common-anode patterns for 0..9 (0 = segment on). */
static const uint8_t k_seg_code[10] =
{
  0xC0U, 0xF9U, 0xA4U, 0xB0U, 0x99U, 0x92U, 0x82U, 0xF8U, 0x80U, 0x90U
};

/* Digit select, active low, left to right. */
static const uint8_t k_digit_sel[6] =
{
  0xFEU, 0xFDU, 0xFBU, 0xF7U, 0xEFU, 0xDFU
};

void Seg_Scan(void)
{
  static uint8_t pos;
  uint8_t value;
  uint8_t hour  = g_clock.hour;
  uint8_t min   = g_clock.min;
  uint8_t sec   = g_clock.sec;

  switch (pos)
  {
    case 0U:  value = (uint8_t)(hour / 10U); break;
    case 1U:  value = (uint8_t)(hour % 10U); break;
    case 2U:  value = (uint8_t)(min / 10U);  break;
    case 3U:  value = (uint8_t)(min % 10U);  break;
    case 4U:  value = (uint8_t)(sec / 10U);  break;
    default:  value = (uint8_t)(sec % 10U);  break;
  }

  *SEG_NE3 = (uint16_t)(((uint16_t)k_digit_sel[pos] << 8) | k_seg_code[value]);
  pos = (uint8_t)((pos + 1U) % 6U);
}
