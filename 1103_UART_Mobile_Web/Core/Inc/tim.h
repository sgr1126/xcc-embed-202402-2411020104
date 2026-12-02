/**
  ******************************************************************************
  * @file    tim.h
  * @brief   TIM6 (1 Hz software clock) and TIM7 (1 kHz digit scan) headers.
  ******************************************************************************
  */
#ifndef __TIM_H
#define __TIM_H

#ifdef __cplusplus
extern "C" {
#endif

#include "main.h"

extern TIM_HandleTypeDef htim6;
extern TIM_HandleTypeDef htim7;

/**
  * @brief  TIM6: APB1 timer clock 84 MHz / (8399+1) / (9999+1) = 1 Hz.
  */
void MX_TIM6_Init(void);

/**
  * @brief  TIM7: APB1 timer clock 84 MHz / (83+1) / (999+1) = 1 kHz.
  */
void MX_TIM7_Init(void);

#ifdef __cplusplus
}
#endif

#endif /* __TIM_H */
