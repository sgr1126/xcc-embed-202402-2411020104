/**
  ******************************************************************************
  * @file    app_key.h
  * @brief   PE0/PE1/PE2 time setting keys (falling edge EXTI, debounced in the
  *          main loop; the interrupt only records that something happened).
  ******************************************************************************
  */
#ifndef __APP_KEY_H
#define __APP_KEY_H

#ifdef __cplusplus
extern "C" {
#endif

#include <stdint.h>

#define APP_KEY_HOUR  0U
#define APP_KEY_MIN   1U
#define APP_KEY_SEC   2U

/** @brief Called from EXTI0/EXTI1/EXTI2 handlers with APP_KEY_xxx. */
void App_Key_IRQ(uint8_t key);

/** @brief Debounce and apply a pending key, call every main-loop pass. */
void App_Key_Task(void);

/** @brief Number of accepted key presses, useful in the debugger. */
extern volatile uint32_t g_key_presses;

#ifdef __cplusplus
}
#endif

#endif /* __APP_KEY_H */
