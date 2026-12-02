/**
  ******************************************************************************
  * @file    lcd.c
  * @brief   ILI9341 320x240 TFT driver on FSMC NE4.
  *
  * Address map (see MX_FSMC_Init / .ioc):
  *   NE4 base 0x6C000000 : command register (A6 low)
  *   NE4 base + 0x80     : data register    (A6 high, 16-bit bus => 0x40 * 2)
  *
  * The panel is a 2.8" 240x320 ILI9341 module used in landscape (MV set),
  * matching the course board and the Chapter 11 reference layout.
  ******************************************************************************
  */
#include "main.h"
#include "lcd.h"
#include "lcdfont.h"

#define LCD_CMD_ADDR   ((volatile uint16_t *)0x6C000000UL)
#define LCD_DATA_ADDR  ((volatile uint16_t *)0x6C000080UL)

/* Landscape MADCTL values, see lcd.h. */
static const uint8_t k_madctl[LCD_ROTATION_COUNT] =
{
  0x28U, 0x68U, 0xA8U, 0xE8U
};

static uint8_t s_rotation = LCD_ROTATION_DEFAULT;

void LCD_SetRotation(uint8_t index)
{
  if (index >= LCD_ROTATION_COUNT)
  {
    return;
  }
  s_rotation = index;
  *LCD_CMD_ADDR = 0x36U;
  *LCD_DATA_ADDR = k_madctl[s_rotation];
}

uint8_t LCD_Rotation(void)
{
  return s_rotation;
}

static void LCD_WriteCmd(uint8_t cmd)
{
  *LCD_CMD_ADDR = cmd;
}

static void LCD_WriteData(uint16_t data)
{
  *LCD_DATA_ADDR = data;
}

static void LCD_SetWindow(uint16_t x0, uint16_t y0, uint16_t x1, uint16_t y1)
{
  LCD_WriteCmd(0x2A);
  LCD_WriteData((uint16_t)(x0 >> 8));
  LCD_WriteData((uint16_t)(x0 & 0xFFU));
  LCD_WriteData((uint16_t)(x1 >> 8));
  LCD_WriteData((uint16_t)(x1 & 0xFFU));

  LCD_WriteCmd(0x2B);
  LCD_WriteData((uint16_t)(y0 >> 8));
  LCD_WriteData((uint16_t)(y0 & 0xFFU));
  LCD_WriteData((uint16_t)(y1 >> 8));
  LCD_WriteData((uint16_t)(y1 & 0xFFU));

  LCD_WriteCmd(0x2C);
}

static void LCD_SendCmdData(uint8_t cmd, const uint8_t *pdat, uint8_t len)
{
  LCD_WriteCmd(cmd);
  for (uint8_t i = 0; i < len; i++)
  {
    LCD_WriteData(pdat[i]);
  }
}

void LCD_Init(void)
{
  HAL_Delay(50);

  LCD_SendCmdData(0xCF, (const uint8_t[]){0x00, 0xC1, 0x30}, 3);
  LCD_SendCmdData(0xED, (const uint8_t[]){0x64, 0x03, 0x12, 0x81}, 4);
  LCD_SendCmdData(0xE8, (const uint8_t[]){0x85, 0x10, 0x7A}, 3);
  LCD_SendCmdData(0xCB, (const uint8_t[]){0x39, 0x2C, 0x00, 0x34, 0x02}, 5);
  LCD_SendCmdData(0xF7, (const uint8_t[]){0x20}, 1);
  LCD_SendCmdData(0xEA, (const uint8_t[]){0x00, 0x00}, 2);
  LCD_SendCmdData(0xC0, (const uint8_t[]){0x1B}, 1);
  LCD_SendCmdData(0xC1, (const uint8_t[]){0x01}, 1);
  LCD_SendCmdData(0xC5, (const uint8_t[]){0x30, 0x30}, 2);
  LCD_SendCmdData(0xC7, (const uint8_t[]){0xB7}, 1);
  LCD_SendCmdData(0x36, (const uint8_t[]){k_madctl[s_rotation]}, 1); /* landscape */
  LCD_SendCmdData(0x3A, (const uint8_t[]){0x55}, 1);   /* 16 bit / pixel */
  LCD_SendCmdData(0xB1, (const uint8_t[]){0x00, 0x1A}, 2);
  LCD_SendCmdData(0xB6, (const uint8_t[]){0x0A, 0xA2}, 2);
  LCD_SendCmdData(0xF2, (const uint8_t[]){0x00}, 1);
  LCD_SendCmdData(0x26, (const uint8_t[]){0x01}, 1);
  LCD_SendCmdData(0xE0, (const uint8_t[]){0x0F, 0x2A, 0x28, 0x08, 0x0E, 0x08,
                                          0x54, 0xA9, 0x43, 0x0A, 0x0F, 0x00,
                                          0x00, 0x00, 0x00}, 15);
  LCD_SendCmdData(0xE1, (const uint8_t[]){0x00, 0x15, 0x17, 0x07, 0x11, 0x06,
                                          0x2B, 0x56, 0x3C, 0x05, 0x10, 0x0F,
                                          0x3F, 0x3F, 0x0F}, 15);
  LCD_WriteCmd(0x11);          /* sleep out */
  HAL_Delay(120);
  LCD_WriteCmd(0x29);          /* display on */
}

void LCD_Clear(uint16_t color)
{
  LCD_Fill(0, 0, LCD_WIDTH - 1U, LCD_HEIGHT - 1U, color);
}

void LCD_Fill(uint16_t x0, uint16_t y0, uint16_t x1, uint16_t y1, uint16_t color)
{
  if (x0 >= LCD_WIDTH || y0 >= LCD_HEIGHT)
  {
    return;
  }
  if (x1 >= LCD_WIDTH)
  {
    x1 = LCD_WIDTH - 1U;
  }
  if (y1 >= LCD_HEIGHT)
  {
    y1 = LCD_HEIGHT - 1U;
  }
  if (x1 < x0 || y1 < y0)
  {
    return;
  }

  LCD_SetWindow(x0, y0, x1, y1);
  uint32_t pixels = (uint32_t)(x1 - x0 + 1U) * (uint32_t)(y1 - y0 + 1U);
  while (pixels-- > 0U)
  {
    LCD_WriteData(color);
  }
}

uint16_t LCD_CharWidth(uint8_t size)
{
  switch (size)
  {
    case 24U: return 12U;
    case 32U: return 16U;
    default:  return 8U;
  }
}

void LCD_ShowChar(uint16_t x, uint16_t y, char ch, uint8_t size,
                  uint16_t fc, uint16_t bc)
{
  const uint8_t *glyph;
  uint8_t w;
  uint8_t h;

  if (ch < ' ' || ch > '~')
  {
    ch = ' ';
  }
  uint8_t idx = (uint8_t)(ch - ' ');

  switch (size)
  {
    case 24U:
      glyph = font12x24[idx];
      w = 12U;
      h = 24U;
      break;
    case 32U:
      glyph = font16x32[idx];
      w = 16U;
      h = 32U;
      break;
    default:
      glyph = font8x16[idx];
      w = 8U;
      h = 16U;
      break;
  }

  if ((uint32_t)x + w > LCD_WIDTH || (uint32_t)y + h > LCD_HEIGHT)
  {
    return;
  }

  LCD_SetWindow(x, y, (uint16_t)(x + w - 1U), (uint16_t)(y + h - 1U));
  uint8_t stride = (uint8_t)((w + 7U) / 8U);
  for (uint8_t row = 0; row < h; row++)
  {
    for (uint8_t col = 0; col < w; col++)
    {
      uint8_t bits = glyph[row * stride + col / 8U];
      LCD_WriteData((bits & (0x80U >> (col % 8U))) ? fc : bc);
    }
  }
}

void LCD_ShowString(uint16_t x, uint16_t y, const char *str, uint8_t size,
                    uint16_t fc, uint16_t bc)
{
  uint16_t cw = LCD_CharWidth(size);
  while (*str != '\0')
  {
    LCD_ShowChar(x, y, *str, size, fc, bc);
    x = (uint16_t)(x + cw);
    str++;
  }
}

void LCD_ShowNum(uint16_t x, uint16_t y, uint32_t num, uint8_t len,
                 uint8_t size, uint16_t fc, uint16_t bc)
{
  char buf[11];
  if (len > 10U)
  {
    len = 10U;
  }
  for (uint8_t i = 0; i < len; i++)
  {
    buf[len - 1U - i] = (char)('0' + (num % 10U));
    num /= 10U;
  }
  buf[len] = '\0';
  LCD_ShowString(x, y, buf, size, fc, bc);
}
