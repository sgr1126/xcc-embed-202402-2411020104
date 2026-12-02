/**
  ******************************************************************************
  * @file    app_proto.h
  * @brief   Text line protocol between the board and the PC gateway.
  *
  * Uplink (board -> PC), ASCII, CRLF terminated, 64 bytes max:
  *
  *   BOOT,<proto>,<mcu>              once after reset
  *   ENV,<seq>,<t10>,<h10>,<hhmmss>  after every valid DHT11 sample
  *   ERR,<seq>,<code>                after every failed DHT11 sample
  *   ACK,<n>                         after every byte received from the PC
  *   TIME,<n>,<OK|INVALID>,<reason>  after a complete 7-byte frame
  *
  * Downlink (PC -> board), binary: exactly seven bytes
  *   year month day week hour minute second   (2000..2099, week 1..7)
  * Optionally preceded by a single 0xFF marker that makes the receiver drop
  * any partially assembled frame, so a receiver holding 1..6 stray bytes can
  * be realigned.  0xFF is used because it is not a legal value for any field;
  * 0x00 is legal (year 0 = 2000, hour/minute/second 0) and could be mistaken
  * for the first field of a real frame.
  *
  * This module contains no HAL calls and no stdio, so the exact same
  * validation and formatting code is compiled on the host for unit tests.
  ******************************************************************************
  */
#ifndef __APP_PROTO_H
#define __APP_PROTO_H

#ifdef __cplusplus
extern "C" {
#endif

#include <stdint.h>

#define PROTO_VERSION      2U
#define PROTO_FRAME_LEN    7U
#define PROTO_LINE_MAX     64U
#define PROTO_PROBE_BYTE   0xFFU

/* Diagnostic command prefix.  0xFE cannot start a valid frame (year <= 99)
   and is not the 0xFF probe marker, so the two paths cannot collide. */
#define PROTO_CMD_ESCAPE   0xFEU
#define PROTO_CMD_ROTATE   'R'

typedef struct
{
  uint8_t hour;
  uint8_t min;
  uint8_t sec;
} ProtoClock;

typedef enum
{
  PROTO_FRAME_OK = 0,
  PROTO_FRAME_PROBE,
  PROTO_FRAME_BAD_MONTH,
  PROTO_FRAME_BAD_DAY,
  PROTO_FRAME_BAD_WEEK,
  PROTO_FRAME_BAD_HOUR,
  PROTO_FRAME_BAD_MIN,
  PROTO_FRAME_BAD_SEC,
  PROTO_FRAME_BAD_YEAR
} ProtoFrameResult;

/** @brief Growable line buffer, never writes past data[PROTO_LINE_MAX-1]. */
typedef struct
{
  char     data[PROTO_LINE_MAX];
  uint16_t len;
} ProtoLine;

void Proto_LineInit(ProtoLine *line);
void Proto_PutChar(ProtoLine *line, char c);
void Proto_PutStr(ProtoLine *line, const char *s);
void Proto_PutU32(ProtoLine *line, uint32_t value);
void Proto_PutU32Pad(ProtoLine *line, uint32_t value, uint8_t width);
void Proto_PutI32(ProtoLine *line, int32_t value);
void Proto_LineEnd(ProtoLine *line);

void Proto_BuildBoot(ProtoLine *line, const char *mcu);
void Proto_BuildEnv(ProtoLine *line, uint32_t seq, int16_t t10,
                    uint16_t h10, const ProtoClock *clk);
void Proto_BuildErr(ProtoLine *line, uint32_t seq, const char *code);
void Proto_BuildAck(ProtoLine *line, uint8_t ack);
void Proto_BuildTime(ProtoLine *line, uint8_t ack, ProtoFrameResult result);
void Proto_BuildRot(ProtoLine *line, uint8_t index);

/** @brief True when all seven bytes equal PROTO_PROBE_BYTE. */
uint8_t Proto_IsProbe(const uint8_t *frame);

/** @brief True when year/month/day name a real date in 2000..2099. */
uint8_t Proto_IsDateValid(uint8_t year, uint8_t month, uint8_t day);

/** @brief Days in a month, leap years included. */
uint8_t Proto_MonthDays(uint8_t year, uint8_t month);

/**
  * @brief Single source of truth for frame validation.
  * @retval PROTO_FRAME_OK, PROTO_FRAME_PROBE or the first failing field.
  */
ProtoFrameResult Proto_Validate(const uint8_t *frame);

/** @brief "OK", "PROBE", "BAD_MONTH", ... for the TIME line. */
const char *Proto_ResultName(ProtoFrameResult result);

#ifdef __cplusplus
}
#endif

#endif /* __APP_PROTO_H */
