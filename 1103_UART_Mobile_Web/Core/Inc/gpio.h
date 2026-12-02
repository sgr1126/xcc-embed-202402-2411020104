/**
  ******************************************************************************
  * @file    gpio.h
  * @brief   GPIO configuration header.
  ******************************************************************************
  */
#ifndef __GPIO_H
#define __GPIO_H

#ifdef __cplusplus
extern "C" {
#endif

/** @brief Configure PE0/PE1/PE2 keys and the PC13 DHT11 line. */
void MX_GPIO_Init(void);

#ifdef __cplusplus
}
#endif

#endif /* __GPIO_H */
