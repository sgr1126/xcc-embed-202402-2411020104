/**
  ******************************************************************************
  * @file    app_ui.c
  * @brief   Screen layout and change driven refresh.
  ******************************************************************************
  */
#include "main.h"
#include "app_ui.h"
#include "app_clock.h"
#include "app_link.h"
#include "dht11.h"
#include "seg.h"
#include "lcd.h"

#define UI_BG_TOP     LCD_WHITE
#define UI_BG_BOTTOM  LCD_BLUE
#define UI_TITLE_FG   LCD_BLUE
#define UI_TITLE_BG   LCD_WHITE
#define UI_TIME_FG    LCD_RED
#define UI_TIME_BG    LCD_GREEN
#define UI_DATE_FG    LCD_BLUE
#define UI_DATE_BG    LCD_WHITE
#define UI_BODY_FG    LCD_WHITE
#define UI_BODY_BG    LCD_BLUE

#define UI_TITLE_TEXT "DHT11 Net Gateway"

#define UI_DATE_Y     100U
#define UI_DATE_H     16U

static void UI_TwoDigits(char *dst, uint8_t value)
{
  dst[0] = (char)('0' + value / 10U);
  dst[1] = (char)('0' + value % 10U);
}

static uint16_t UI_TextWidth(const char *s, uint8_t size)
{
  uint16_t n = 0U;
  while (*s++ != '\0')
  {
    n++;
  }
  return (uint16_t)(n * LCD_CharWidth(size));
}

static void UI_Centered(uint16_t y, const char *s, uint8_t size,
                        uint16_t fc, uint16_t bc)
{
  uint16_t w = UI_TextWidth(s, size);
  uint16_t x = (w < LCD_WIDTH) ? (uint16_t)((LCD_WIDTH - w) / 2U) : 0U;
  LCD_ShowString(x, y, s, size, fc, bc);
}

static void UI_DrawTitle(void)
{
  UI_Centered(24U, UI_TITLE_TEXT, 16U, UI_TITLE_FG, UI_TITLE_BG);
}

static void UI_DrawTime(const AppClock *c)
{
  char buf[9];
  UI_TwoDigits(&buf[0], c->hour);
  buf[2] = ':';
  UI_TwoDigits(&buf[3], c->min);
  buf[5] = ':';
  UI_TwoDigits(&buf[6], c->sec);
  buf[8] = '\0';

  LCD_Fill(80U, 64U, (uint16_t)(80U + 8U * 16U - 1U), 95U, UI_TIME_BG);
  LCD_ShowString(80U, 64U, buf, 32U, UI_TIME_FG, UI_TIME_BG);
}

static void UI_DrawDate(const AppClock *c)
{
  char buf[24];
  uint16_t full_year = (uint16_t)(2000U + c->year);
  const char *name = Clock_WeekName(c->week);

  buf[0] = (char)('0' + (full_year / 1000U) % 10U);
  buf[1] = (char)('0' + (full_year / 100U) % 10U);
  buf[2] = (char)('0' + (full_year / 10U) % 10U);
  buf[3] = (char)('0' + full_year % 10U);
  buf[4]  = '-';
  UI_TwoDigits(&buf[5], c->month);
  buf[7]  = '-';
  UI_TwoDigits(&buf[8], c->day);

  uint8_t i = 10U;
  buf[i++] = ' ';
  while (*name != '\0' && i < 22U)
  {
    buf[i++] = *name++;
  }
  buf[i] = '\0';

  /* Clear the whole row first: Wednesday -> Monday must not leave "nesday". */
  LCD_Fill(0U, UI_DATE_Y, LCD_WIDTH - 1U, (uint16_t)(UI_DATE_Y + UI_DATE_H - 1U),
           UI_DATE_BG);
  UI_Centered(UI_DATE_Y, buf, 16U, UI_DATE_FG, UI_DATE_BG);
}

static const char *UI_StatusText(void)
{
  if (dht11.status == 0U)
  {
    return (dht11.valid != 0U) ? "OK" : "WAIT";
  }
  switch (dht11.status)
  {
    case 1U:  return "TIMEOUT";
    case 2U:  return "PULSE";
    case 3U:  return "CHECKSUM";
    default:  return "ERROR";
  }
}

static uint8_t UI_AppendUInt(char *dst, uint8_t i, uint16_t value)
{
  char tmp[5];
  uint8_t n = 0U;

  if (value == 0U)
  {
    dst[i++] = '0';
    return i;
  }
  while (value > 0U && n < 5U)
  {
    tmp[n++] = (char)('0' + value % 10U);
    value /= 10U;
  }
  while (n > 0U)
  {
    dst[i++] = tmp[--n];
  }
  return i;
}

static void UI_DrawDht(void)
{
  char buf[24];
  int16_t t10 = DHT11_TemperatureX10();
  uint16_t t_abs = (uint16_t)((t10 < 0) ? -t10 : t10);
  uint16_t h10 = DHT11_HumidityX10();
  uint8_t i = 0U;

  buf[i++] = 'T'; buf[i++] = 'e'; buf[i++] = 'm'; buf[i++] = 'p';
  buf[i++] = ':'; buf[i++] = ' ';
  if (t10 < 0)
  {
    buf[i++] = '-';
  }
  i = UI_AppendUInt(buf, i, (uint16_t)(t_abs / 10U));
  buf[i++] = '.';
  buf[i++] = (char)('0' + t_abs % 10U);
  buf[i++] = ' ';
  buf[i++] = 'C';
  buf[i] = '\0';
  LCD_ShowString(16U, 120U, buf, 24U, UI_BODY_FG, UI_BODY_BG);

  i = 0U;
  buf[i++] = 'H'; buf[i++] = 'u'; buf[i++] = 'm'; buf[i++] = 'i';
  buf[i++] = ':'; buf[i++] = ' ';
  i = UI_AppendUInt(buf, i, (uint16_t)(h10 / 10U));
  buf[i++] = '.';
  buf[i++] = (char)('0' + h10 % 10U);
  buf[i++] = ' ';
  buf[i++] = '%';
  buf[i++] = 'R';
  buf[i++] = 'H';
  buf[i] = '\0';
  LCD_ShowString(16U, 144U, buf, 24U, UI_BODY_FG, UI_BODY_BG);

  /* Status line, padded so a shorter text overwrites the previous one. */
  i = 0U;
  buf[i++] = 'D'; buf[i++] = 'H'; buf[i++] = 'T'; buf[i++] = '1'; buf[i++] = '1';
  buf[i++] = ':'; buf[i++] = ' ';
  const char *status = UI_StatusText();
  while (*status != '\0' && i < 20U)
  {
    buf[i++] = *status++;
  }
  while (i < 20U)
  {
    buf[i++] = ' ';
  }
  buf[i] = '\0';
  LCD_ShowString(16U, 208U, buf, 16U, UI_BODY_FG, UI_BODY_BG);
}

static const char *UI_LinkResult(const AppLinkStats *st)
{
  switch (st->last_result)
  {
    case PROTO_FRAME_OK:        return "OK";
    case PROTO_FRAME_PROBE:     return "PROBE";
    default:                    return "BAD";
  }
}

/* One compact line under the sensor readings: upload count, received bytes
   and the result of the last 7-byte frame.  It is the only on-screen proof
   that the USB link is alive while the PC gateway runs. */
static void UI_DrawLink(void)
{
  AppLinkStats st;
  char buf[32];
  uint8_t i = 0U;

  App_Link_GetStats(&st);

  buf[i++] = 'U'; buf[i++] = 'P';  buf[i++] = ' ';
  i = UI_AppendUInt(buf, i, (uint16_t)(st.env_lines & 0xFFFFU));
  buf[i++] = ' '; buf[i++] = 'D'; buf[i++] = 'N'; buf[i++] = ' ';
  i = UI_AppendUInt(buf, i, (uint16_t)(st.rx_bytes & 0xFFFFU));
  buf[i++] = ' '; buf[i++] = 'A'; buf[i++] = ' ';
  i = UI_AppendUInt(buf, i, (uint16_t)st.ack);
  buf[i++] = ' ';
  const char *res = UI_LinkResult(&st);
  while ((*res != '\0') && (i < 28U))
  {
    buf[i++] = *res++;
  }
  while (i < 28U)
  {
    buf[i++] = ' ';
  }
  buf[i] = '\0';
  LCD_ShowString(16U, 180U, buf, 16U, UI_BODY_FG, UI_BODY_BG);
}

void UI_Init(void)
{
  LCD_Clear(UI_BG_TOP);
  LCD_Fill(0U, 120U, LCD_WIDTH - 1U, LCD_HEIGHT - 1U, UI_BG_BOTTOM);

  UI_DrawTitle();

  AppClock c;
  Clock_Get(&c);
  g_date_fresh = 0U;
  UI_DrawTime(&c);
  UI_DrawDate(&c);
  UI_DrawDht();
  UI_DrawLink();
}

void UI_Task(void)
{
  static uint8_t h, m, s;
  static uint8_t day, month, week, year;
  static uint32_t dht_seq;
  static uint8_t initialised;

  AppClock c;
  Clock_Get(&c);

  if (initialised == 0U)
  {
    h = c.hour; m = c.min; s = c.sec;
    day = c.day; month = c.month; week = c.week; year = c.year;
    dht_seq = dht11.successes + dht11.failures;
    initialised = 1U;
    return;
  }

  if (c.hour != h || c.min != m || c.sec != s)
  {
    h = c.hour; m = c.min; s = c.sec;
    UI_DrawTime(&c);
  }

  if (c.day != day || c.month != month || c.week != week || c.year != year ||
      g_date_fresh != 0U)
  {
    day = c.day; month = c.month; week = c.week; year = c.year;
    g_date_fresh = 0U;
    UI_DrawDate(&c);
  }

  uint32_t seq = dht11.successes + dht11.failures;
  if (seq != dht_seq)
  {
    dht_seq = seq;
    UI_DrawDht();
  }

  /* The link line also shows the last frame result, so it is redrawn when a
     new sample is published or when the PC sent something. */
  static uint32_t link_env, link_rx, link_ok, link_bad;
  AppLinkStats st;
  App_Link_GetStats(&st);
  if ((st.env_lines != link_env) || (st.rx_bytes != link_rx) ||
      (st.time_ok != link_ok) || (st.time_bad != link_bad))
  {
    link_env = st.env_lines;
    link_rx  = st.rx_bytes;
    link_ok  = st.time_ok;
    link_bad = st.time_bad;
    UI_DrawLink();
  }
}
