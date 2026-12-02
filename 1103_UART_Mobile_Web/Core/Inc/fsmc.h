/**
  ******************************************************************************
  * @file    fsmc.h
  * @brief   FSMC configuration header (LCD on bank 4, 7-segment latch on bank 3).
  ******************************************************************************
  */
#ifndef __FSMC_H
#define __FSMC_H

#ifdef __cplusplus
extern "C" {
#endif

#include "main.h"

extern SRAM_HandleTypeDef hsram3;   /* NE3 0x68000000 : 7-segment latch  */
extern SRAM_HandleTypeDef hsram4;   /* NE4 0x6C000000 : LCD command/data */

/**
  * @brief  Initialise both asynchronous 16-bit SRAM banks with the timing
  *         used by the course board (bank 3: fast latch, bank 4: ILI9341).
  */
void MX_FSMC_Init(void);

#ifdef __cplusplus
}
#endif

#endif /* __FSMC_H */
