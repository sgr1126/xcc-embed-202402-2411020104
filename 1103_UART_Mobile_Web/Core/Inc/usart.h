/**
  ******************************************************************************
  * @file    usart.h
  * @brief   USART1 (PA9 TX / PA10 RX, 115200 8N1) configuration header.
  ******************************************************************************
  */
#ifndef __USART_H
#define __USART_H

#ifdef __cplusplus
extern "C" {
#endif

#include "main.h"

extern UART_HandleTypeDef huart1;

/** @brief USART1 asynchronous 115200 8N1, RX interrupt enabled. */
void MX_USART1_UART_Init(void);

#ifdef __cplusplus
}
#endif

#endif /* __USART_H */
