/**
  ******************************************************************************
  * @file    dht11.c
  * @brief   DHT11 capture on PC13 using EXTI edges plus DWT cycle counter.
  *
  * Frame layout reported by the sensor: humidity integer, humidity decimal,
  * temperature integer, temperature decimal with bit7 as sign, checksum.
  * Only a frame whose low-8-bit sum matches is published in dht11.raw.
  *
  * Timing: at least 2.1 s between two attempts, 20 ms start pulse, at most
  * 10 ms to collect the 41 high pulses (1 response + 40 data bits).
  ******************************************************************************
  */
#include "dht11.h"

volatile DHT11_State dht11;

static volatile uint32_t s_pulses[41];
static volatile uint32_t s_rise;
static volatile uint8_t  s_count;
static volatile uint8_t  s_armed;
static volatile uint8_t  s_saw_rise;
static volatile uint8_t  s_saw_low;
static uint8_t  s_phase;
static uint32_t s_stamp;

/* Cortex-M4 bit-band alias of GPIOC ODR bit 13 (open drain, high = release). */
#define DQ_OUT (*(volatile uint32_t *)(0x42000000UL + \
               ((GPIOC_BASE + 0x14UL - 0x40000000UL) * 32UL) + 13UL * 4UL))

#define DHT11_PERIOD_MS   2100U
#define DHT11_START_MS      20U
#define DHT11_CAPTURE_MS    10U

void DHT11_Init(void)
{
  GPIO_InitTypeDef g = {0};

  __HAL_RCC_GPIOC_CLK_ENABLE();
  __HAL_RCC_SYSCFG_CLK_ENABLE();

  CoreDebug->DEMCR |= CoreDebug_DEMCR_TRCENA_Msk;
  DWT->CYCCNT = 0U;
  DWT->CTRL |= DWT_CTRL_CYCCNTENA_Msk;

  DQ_OUT = 1U;
  g.Pin   = GPIO_PIN_13;
  g.Mode  = GPIO_MODE_OUTPUT_OD;
  g.Pull  = GPIO_NOPULL;
  g.Speed = GPIO_SPEED_FREQ_LOW;
  HAL_GPIO_Init(GPIOC, &g);

  HAL_NVIC_SetPriority(EXTI15_10_IRQn, 1U, 0U);
  HAL_NVIC_EnableIRQ(EXTI15_10_IRQn);

  s_stamp = HAL_GetTick();
}

void DHT11_EdgeIRQ(void)
{
  uint32_t now = DWT->CYCCNT;

  if (!s_armed)
  {
    return;
  }
  if ((GPIOC->IDR & GPIO_PIN_13) != 0U)
  {
    if (s_saw_low)
    {
      s_rise = now;
      s_saw_rise = 1U;
    }
  }
  else
  {
    s_saw_low = 1U;
    if (s_saw_rise && s_count < 41U)
    {
      s_pulses[s_count++] = now - s_rise;   /* high pulse width in cycles */
      s_saw_rise = 0U;
    }
  }
}

void DHT11_Task(void)
{
  uint32_t now = HAL_GetTick();

  if (s_phase == 0U)
  {
    if ((uint32_t)(now - s_stamp) < DHT11_PERIOD_MS)
    {
      return;
    }
    GPIO_InitTypeDef g = {0};
    EXTI->IMR &= ~GPIO_PIN_13;
    s_armed = 0U;
    DQ_OUT = 0U;                              /* start pulse */
    g.Pin   = GPIO_PIN_13;
    g.Mode  = GPIO_MODE_OUTPUT_OD;
    g.Speed = GPIO_SPEED_FREQ_LOW;
    HAL_GPIO_Init(GPIOC, &g);
    s_stamp = now;
    s_phase = 1U;
    dht11.attempts++;
    return;
  }

  if (s_phase == 1U)
  {
    if ((uint32_t)(now - s_stamp) < DHT11_START_MS)
    {
      return;
    }
    GPIO_InitTypeDef g = {0};
    s_count = 0U;
    s_saw_low = 0U;
    s_saw_rise = 0U;
    s_armed = 1U;
    g.Pin   = GPIO_PIN_13;
    g.Mode  = GPIO_MODE_IT_RISING_FALLING;
    g.Pull  = GPIO_NOPULL;
    __HAL_GPIO_EXTI_CLEAR_IT(GPIO_PIN_13);
    HAL_GPIO_Init(GPIOC, &g);                 /* input mode releases the line */
    DQ_OUT = 1U;
    s_stamp = now;
    s_phase = 2U;
    return;
  }

  if (s_count < 41U && (uint32_t)(now - s_stamp) < DHT11_CAPTURE_MS)
  {
    return;
  }

  s_armed = 0U;
  EXTI->IMR &= ~GPIO_PIN_13;

  uint8_t raw[5] = {0};
  uint8_t status = 1U;

  if (s_count == 41U)
  {
    status = 0U;
    for (uint32_t i = 0; i < 40U; i++)
    {
      uint32_t us = s_pulses[i + 1U] / (SystemCoreClock / 1000000UL);
      if (us < 15U || us > 100U)
      {
        status = 2U;
      }
      raw[i / 8U] = (uint8_t)((raw[i / 8U] << 1) | (us > 48U ? 1U : 0U));
    }
    if ((uint8_t)(raw[0] + raw[1] + raw[2] + raw[3]) != raw[4])
    {
      status = 3U;
    }
  }

  if (status == 0U)
  {
    for (uint32_t i = 0; i < 5U; i++)
    {
      dht11.raw[i] = raw[i];
    }
    dht11.valid = 1U;
    dht11.successes++;
  }
  else
  {
    dht11.failures++;
  }
  dht11.status = status;
  s_stamp = HAL_GetTick();
  s_phase = 0U;
}

int16_t DHT11_TemperatureX10(void)
{
  int16_t t10 = (int16_t)(dht11.raw[2] * 10U + (dht11.raw[3] & 0x7FU));
  if ((dht11.raw[3] & 0x80U) != 0U)
  {
    t10 = (int16_t)(-t10);
  }
  return t10;
}

uint16_t DHT11_HumidityX10(void)
{
  return (uint16_t)(dht11.raw[0] * 10U + dht11.raw[1]);
}
