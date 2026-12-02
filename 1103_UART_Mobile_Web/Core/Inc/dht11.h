/**
  ******************************************************************************
  * @file    dht11.h
  * @brief   DHT11 on PC13: interrupt driven 40-bit capture (adapted from the
  *          course "support code" version of Chapter 17).
  *
  * The line is open drain with the board's 4.7 kOhm pull-up (R25).  The driver
  * switches the pin direction itself, so CubeMX must keep PC13 as a plain GPIO
  * output and must not assign it to the RTC.
  ******************************************************************************
  */
#ifndef __DHT11_H
#define __DHT11_H

#ifdef __cplusplus
extern "C" {
#endif

#include "main.h"

typedef struct
{
  uint32_t attempts;    /* start pulses issued              */
  uint32_t successes;   /* frames with a valid checksum     */
  uint32_t failures;    /* timeout, timing or checksum      */
  uint8_t  raw[5];      /* humidity int/dec, temp int/dec, sum */
  uint8_t  valid;       /* at least one good frame received */
  uint8_t  status;      /* 0 ok, 1 timeout, 2 pulse width, 3 sum */
} DHT11_State;

extern volatile DHT11_State dht11;

/** @brief Configure PC13, DWT cycle counter and EXTI line 13. */
void DHT11_Init(void);

/** @brief Cooperative state machine, call from the main loop. */
void DHT11_Task(void);

/** @brief Edge handler, called from EXTI15_10_IRQHandler. */
void DHT11_EdgeIRQ(void);

/** @brief Signed temperature in tenths of a degree, valid after a good frame. */
int16_t DHT11_TemperatureX10(void);

/** @brief Relative humidity in tenths of a percent, valid after a good frame. */
uint16_t DHT11_HumidityX10(void);

#ifdef __cplusplus
}
#endif

#endif /* __DHT11_H */
