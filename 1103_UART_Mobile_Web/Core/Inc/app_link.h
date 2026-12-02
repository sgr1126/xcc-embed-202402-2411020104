/**
  ******************************************************************************
  * @file    app_link.h
  * @brief   USART1 link: byte acknowledge, 7-byte frame assembly, text upload.
  *
  * Hardware: USART1 (PA9 TX / PA10 RX) through the on-board USB bridge,
  * 115200 8N1, no flow control, RX in interrupt mode.
  *
  * Design rule: transmission is fire-and-forget.  A missing PC, a closed
  * gateway or a full queue must never stall the LCD, the DHT11 sampling or
  * the key handling, so every transmit uses a short timeout and its result is
  * ignored on purpose.
  ******************************************************************************
  */
#ifndef __APP_LINK_H
#define __APP_LINK_H

#ifdef __cplusplus
extern "C" {
#endif

#include <stdint.h>
#include "app_proto.h"

typedef struct
{
  uint32_t rx_bytes;    /* bytes received from the PC            */
  uint32_t tx_lines;    /* text lines sent to the PC              */
  uint32_t env_lines;   /* valid samples published                */
  uint32_t err_lines;   /* failed samples published               */
  uint32_t time_ok;     /* frames applied                         */
  uint32_t time_bad;    /* frames rejected (probe included)       */
  uint32_t probes;      /* all-0xFF probe frames seen             */
  uint32_t overflows;   /* bytes dropped by the RX queue          */
  uint8_t  ack;         /* running acknowledge counter            */
  ProtoFrameResult last_result;
} AppLinkStats;

/** @brief Reset the link, announce the firmware and arm reception. */
void App_Link_Init(void);

/** @brief Drain the RX queue: one ACK line and one frame step per byte. */
void App_Link_Task(void);

/** @brief Publish ENV/ERR when a new DHT11 result is available. */
void App_Link_SampleTask(void);

/** @brief Consistent snapshot for the LCD. */
void App_Link_GetStats(AppLinkStats *out);

/** @brief Byte sink called from the USART1 interrupt. */
void App_Link_RxIRQ(uint8_t byte);

#ifdef __cplusplus
}
#endif

#endif /* __APP_LINK_H */
