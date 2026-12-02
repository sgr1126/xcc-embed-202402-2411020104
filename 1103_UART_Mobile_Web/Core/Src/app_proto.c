/**
  ******************************************************************************
  * @file    app_proto.c
  * @brief   Line formatting and 7-byte frame validation, no HAL, no stdio.
  ******************************************************************************
  */
#include "app_proto.h"

/* Longest line is "ENV,<10>,<-12>,<5>,<6>" plus CRLF = 42 bytes, so the buffer
   has to be comfortable.  Checked at compile time, not at run time. */
#if PROTO_LINE_MAX < 48
#error "PROTO_LINE_MAX is too small for the longest protocol line"
#endif
typedef char proto_frame_len_must_be_seven[(PROTO_FRAME_LEN == 7U) ? 1 : -1];

static const char k_digits[10] =
{
  '0', '1', '2', '3', '4', '5', '6', '7', '8', '9'
};

static const uint8_t k_month_days[12] =
{
  31U, 28U, 31U, 30U, 31U, 30U, 31U, 31U, 30U, 31U, 30U, 31U
};

void Proto_LineInit(ProtoLine *line)
{
  line->len = 0U;
  line->data[0] = '\0';
}

void Proto_PutChar(ProtoLine *line, char c)
{
  if (line->len < (PROTO_LINE_MAX - 1U))
  {
    line->data[line->len] = c;
    line->len++;
    line->data[line->len] = '\0';
  }
}

void Proto_PutStr(ProtoLine *line, const char *s)
{
  while (*s != '\0')
  {
    Proto_PutChar(line, *s);
    s++;
  }
}

void Proto_PutU32(ProtoLine *line, uint32_t value)
{
  char tmp[10];
  uint8_t n = 0U;

  if (value == 0U)
  {
    Proto_PutChar(line, '0');
    return;
  }
  while ((value > 0U) && (n < (uint8_t)sizeof(tmp)))
  {
    tmp[n] = k_digits[value % 10U];
    n++;
    value /= 10U;
  }
  while (n > 0U)
  {
    n--;
    Proto_PutChar(line, tmp[n]);
  }
}

void Proto_PutU32Pad(ProtoLine *line, uint32_t value, uint8_t width)
{
  char tmp[10];
  uint8_t n = 0U;

  while ((n < width) && (n < (uint8_t)sizeof(tmp)))
  {
    tmp[n] = k_digits[value % 10U];
    n++;
    value /= 10U;
  }
  while (n > 0U)
  {
    n--;
    Proto_PutChar(line, tmp[n]);
  }
}

void Proto_PutI32(ProtoLine *line, int32_t value)
{
  if (value < 0)
  {
    Proto_PutChar(line, '-');
    /* Negate in unsigned space so INT32_MIN does not overflow. */
    Proto_PutU32(line, (uint32_t)(-(value + 1)) + 1U);
  }
  else
  {
    Proto_PutU32(line, (uint32_t)value);
  }
}

void Proto_LineEnd(ProtoLine *line)
{
  Proto_PutChar(line, '\r');
  Proto_PutChar(line, '\n');
}

void Proto_BuildBoot(ProtoLine *line, const char *mcu)
{
  Proto_LineInit(line);
  Proto_PutStr(line, "BOOT,");
  Proto_PutU32(line, PROTO_VERSION);
  Proto_PutChar(line, ',');
  Proto_PutStr(line, mcu);
  Proto_LineEnd(line);
}

void Proto_BuildEnv(ProtoLine *line, uint32_t seq, int16_t t10,
                    uint16_t h10, const ProtoClock *clk)
{
  Proto_LineInit(line);
  Proto_PutStr(line, "ENV,");
  Proto_PutU32(line, seq);
  Proto_PutChar(line, ',');
  Proto_PutI32(line, (int32_t)t10);
  Proto_PutChar(line, ',');
  Proto_PutU32(line, (uint32_t)h10);
  Proto_PutChar(line, ',');
  Proto_PutU32Pad(line, ((uint32_t)clk->hour * 10000UL) +
                        ((uint32_t)clk->min * 100UL) +
                        (uint32_t)clk->sec, 6U);
  Proto_LineEnd(line);
}

void Proto_BuildErr(ProtoLine *line, uint32_t seq, const char *code)
{
  Proto_LineInit(line);
  Proto_PutStr(line, "ERR,");
  Proto_PutU32(line, seq);
  Proto_PutChar(line, ',');
  Proto_PutStr(line, code);
  Proto_LineEnd(line);
}

void Proto_BuildAck(ProtoLine *line, uint8_t ack)
{
  Proto_LineInit(line);
  Proto_PutStr(line, "ACK,");
  Proto_PutU32(line, (uint32_t)ack);
  Proto_LineEnd(line);
}

void Proto_BuildTime(ProtoLine *line, uint8_t ack, ProtoFrameResult result)
{
  Proto_LineInit(line);
  Proto_PutStr(line, "TIME,");
  Proto_PutU32(line, (uint32_t)ack);
  Proto_PutChar(line, ',');
  Proto_PutStr(line, (result == PROTO_FRAME_OK) ? "OK" : "INVALID");
  Proto_PutChar(line, ',');
  Proto_PutStr(line, (result == PROTO_FRAME_OK) ? "APPLIED"
                                                : Proto_ResultName(result));
  Proto_LineEnd(line);
}

void Proto_BuildRot(ProtoLine *line, uint8_t index)
{
  Proto_LineInit(line);
  Proto_PutStr(line, "ROT,");
  Proto_PutU32(line, (uint32_t)index);
  Proto_LineEnd(line);
}

uint8_t Proto_IsProbe(const uint8_t *frame){
  uint8_t i;
  for (i = 0U; i < PROTO_FRAME_LEN; i++)
  {
    if (frame[i] != PROTO_PROBE_BYTE)
    {
      return 0U;
    }
  }
  return 1U;
}

uint8_t Proto_MonthDays(uint8_t year, uint8_t month)
{
  uint16_t full_year;
  uint8_t days;

  if ((month < 1U) || (month > 12U))
  {
    return 0U;
  }
  days = k_month_days[month - 1U];
  if (month == 2U)
  {
    full_year = (uint16_t)(2000U + year);
    if ((((full_year % 4U) == 0U) && ((full_year % 100U) != 0U)) ||
        ((full_year % 400U) == 0U))
    {
      days = 29U;
    }
  }
  return days;
}

uint8_t Proto_IsDateValid(uint8_t year, uint8_t month, uint8_t day)
{
  uint8_t days;

  if (month < 1U)
  {
    return 0U;
  }
  days = Proto_MonthDays(year, month);
  if (days == 0U)
  {
    return 0U;
  }
  return ((day >= 1U) && (day <= days)) ? 1U : 0U;
}

ProtoFrameResult Proto_Validate(const uint8_t *frame)
{
  uint8_t year  = frame[0];
  uint8_t month = frame[1];
  uint8_t day   = frame[2];
  uint8_t week  = frame[3];
  uint8_t hour  = frame[4];
  uint8_t min   = frame[5];
  uint8_t sec   = frame[6];

  if (Proto_IsProbe(frame) != 0U)
  {
    return PROTO_FRAME_PROBE;
  }
  if (year > 99U)
  {
    return PROTO_FRAME_BAD_YEAR;
  }
  if ((month < 1U) || (month > 12U))
  {
    return PROTO_FRAME_BAD_MONTH;
  }
  if (Proto_IsDateValid(year, month, day) == 0U)
  {
    return PROTO_FRAME_BAD_DAY;
  }
  if ((week < 1U) || (week > 7U))
  {
    return PROTO_FRAME_BAD_WEEK;
  }
  if (hour > 23U)
  {
    return PROTO_FRAME_BAD_HOUR;
  }
  if (min > 59U)
  {
    return PROTO_FRAME_BAD_MIN;
  }
  if (sec > 59U)
  {
    return PROTO_FRAME_BAD_SEC;
  }
  return PROTO_FRAME_OK;
}

const char *Proto_ResultName(ProtoFrameResult result)
{
  switch (result)
  {
    case PROTO_FRAME_OK:        return "OK";
    case PROTO_FRAME_PROBE:     return "PROBE";
    case PROTO_FRAME_BAD_YEAR:  return "BAD_YEAR";
    case PROTO_FRAME_BAD_MONTH: return "BAD_MONTH";
    case PROTO_FRAME_BAD_DAY:   return "BAD_DAY";
    case PROTO_FRAME_BAD_WEEK:  return "BAD_WEEK";
    case PROTO_FRAME_BAD_HOUR:  return "BAD_HOUR";
    case PROTO_FRAME_BAD_MIN:   return "BAD_MIN";
    case PROTO_FRAME_BAD_SEC:   return "BAD_SEC";
    default:                    return "UNKNOWN";
  }
}
