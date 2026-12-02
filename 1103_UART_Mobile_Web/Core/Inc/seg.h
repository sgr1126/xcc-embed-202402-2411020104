/**
  ******************************************************************************
  * @file    seg.h
  * @brief   6-digit 7-segment display latched on FSMC NE3, scanned by TIM7.
  ******************************************************************************
  */
#ifndef __SEG_H
#define __SEG_H

#ifdef __cplusplus
extern "C" {
#endif

#include <stdint.h>

/**
  * @brief  Refresh one digit position; called from the TIM7 interrupt (1 kHz).
  * @note   Six calls make one complete 6-digit frame, i.e. ~166 Hz refresh.
  */
void Seg_Scan(void);

#ifdef __cplusplus
}
#endif

#endif /* __SEG_H */
