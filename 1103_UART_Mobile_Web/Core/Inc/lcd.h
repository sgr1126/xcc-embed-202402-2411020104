/**
  ******************************************************************************
  * @file    lcd.h
  * @brief   ILI9341 320x240 TFT driver on FSMC NE4 (A6 selects command/data).
  *
  * The panel is wired to FSMC bank 4: NE4 = PG12, A6 = PF12, 16-bit data bus.
  * All coordinates are in landscape orientation: (0,0) top-left, x to the
  * right, y downwards, LCD_Width() = 320, LCD_Height() = 240.
  ******************************************************************************
  */
#ifndef __LCD_H
#define __LCD_H

#ifdef __cplusplus
extern "C" {
#endif

#include <stdint.h>

/* Panel geometry ----------------------------------------------------------*/
#define LCD_WIDTH   320U
#define LCD_HEIGHT  240U

/**
  * @brief  Landscape scan directions (command 0x36), to be picked on hardware.
  *
  * All four produce 320x240 landscape; they differ only by mirroring, so on a
  * given panel exactly one reads upright:
  *
  *   0: 0x28  MV | BGR
  *   1: 0x68  MV | MX | BGR
  *   2: 0xA8  MV | MY | BGR
  *   3: 0xE8  MV | MX | MY | BGR      (180 degrees from index 0)
  *
  * The 2026-12-01 board photo, compared against four flips of the same LCD
  * crop, showed a pure vertical mirror, which rules out indices 0 and 3.
  * Index 1 is the build default; it can also be changed at run time from the
  * page ("screen direction" buttons) without reflashing.
  */
#define LCD_ROTATION_COUNT  4U

#ifndef LCD_ROTATION_DEFAULT
#define LCD_ROTATION_DEFAULT  1U
#endif

/** @brief Re-program MADCTL only; the caller must repaint the screen. */
void LCD_SetRotation(uint8_t index);

/** @brief Current rotation index, 0..LCD_ROTATION_COUNT-1. */
uint8_t LCD_Rotation(void);

/* RGB565 colours ----------------------------------------------------------*/
#define LCD_WHITE   0xFFFFU
#define LCD_BLACK   0x0000U
#define LCD_BLUE    0x001FU
#define LCD_RED     0xF800U
#define LCD_GREEN   0x07E0U
#define LCD_YELLOW  0xFFE0U
#define LCD_CYAN    0x07FFU
#define LCD_GREY    0x8410U

/**
  * @brief  Power-up sequence and panel orientation.
  * @note   Must be called after MX_FSMC_Init().
  */
void LCD_Init(void);

/** @brief Fill the whole screen with one colour. */
void LCD_Clear(uint16_t color);

/**
  * @brief  Fill a rectangle, both corners INCLUDED.
  * @note   Coordinates are clipped to the panel; x1/y1 outside the panel are
  *         clamped to LCD_WIDTH-1 / LCD_HEIGHT-1.  This is documented because
  *         the course Chapter 11 driver used an end-exclusive LCD_Fill().
  */
void LCD_Fill(uint16_t x0, uint16_t y0, uint16_t x1, uint16_t y1, uint16_t color);

/**
  * @brief  Draw one ASCII character with an opaque background.
  * @param  size character height in pixels: 16, 24 or 32.
  */
void LCD_ShowChar(uint16_t x, uint16_t y, char ch, uint8_t size,
                  uint16_t fc, uint16_t bc);

/**
  * @brief  Draw a NUL-terminated ASCII string.
  * @param  size character height in pixels: 16, 24 or 32.
  */
void LCD_ShowString(uint16_t x, uint16_t y, const char *str, uint8_t size,
                    uint16_t fc, uint16_t bc);

/**
  * @brief  Draw an unsigned number, right aligned, zero padded to @p len digits.
  */
void LCD_ShowNum(uint16_t x, uint16_t y, uint32_t num, uint8_t len,
                 uint8_t size, uint16_t fc, uint16_t bc);

/** @brief Pixel width of one character for the given font size. */
uint16_t LCD_CharWidth(uint8_t size);

#ifdef __cplusplus
}
#endif

#endif /* __LCD_H */
