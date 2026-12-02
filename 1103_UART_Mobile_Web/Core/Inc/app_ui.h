/**
  ******************************************************************************
  * @file    app_ui.h
  * @brief   LCD layout and partial refresh policy for the monitor screen.
  *
  * Layout (320x240 landscape, from the lab manual table):
  *   y =  24, 16 px  "USART Clock + DHT11 Monitor"  blue on white, centred
  *   y =  64, 32 px  "HH:MM:SS"                     red on green, x = 80
  *   y = 100, 16 px  "YYYY-MM-DD Weekday"           blue on white, centred
  *   y = 120, 24 px  "Temp: 25.0 C"                 white on blue, x = 16
  *   y = 144, 24 px  "Humi: 60.0 %RH"               white on blue, x = 16
  *   y = 208, 16 px  "DHT11: OK"                    white on blue, x = 16
  ******************************************************************************
  */
#ifndef __APP_UI_H
#define __APP_UI_H

#ifdef __cplusplus
extern "C" {
#endif

/** @brief Paint the static parts once (title, halves, labels). */
void UI_Init(void);

/** @brief Refresh only the fields that changed; call from the main loop. */
void UI_Task(void);

#ifdef __cplusplus
}
#endif

#endif /* __APP_UI_H */
