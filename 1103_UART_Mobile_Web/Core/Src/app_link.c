/**
  ******************************************************************************
  * @file    app_link.c
  * @brief   USART1 ring buffer, per-byte ACK, frame assembly and upload.
  *
  * The old lab read a raw binary acknowledge counter on the PC side.  That no
  * longer works: the uplink is now a text stream, and a raw counter byte can
  * be 0x0D or 0x0A, which would forge a line boundary in the middle of a
  * counter value.  The counter is therefore sent as "ACK,<n>" and the host
  * never parses bare bytes; frame boundary recovery is done with the 0xFF
  * probe instead of the acknowledge counter.
  ******************************************************************************
  */
#include "main.h"
#include "app_link.h"
#include "app_clock.h"
#include "app_ui.h"
#include "dht11.h"
#include "lcd.h"

#define LINK_QUEUE_SIZE   256U
#define LINK_RX_BUDGET     64U
#define LINK_TX_TIMEOUT    50U

extern UART_HandleTypeDef huart1;

static uint8_t  s_queue[LINK_QUEUE_SIZE];
static volatile uint16_t s_head;
static volatile uint16_t s_tail;
static uint8_t  s_rx_byte;

static uint8_t  s_frame[PROTO_FRAME_LEN];
static uint8_t  s_pos;
static uint8_t  s_ack;
static uint32_t s_done;             /* DHT11 attempts already published */
static uint8_t  s_cmd_state;        /* 0 idle, 1 after escape, 2 after 'R' */

static volatile uint32_t s_rx_bytes;
static volatile uint32_t s_tx_lines;
static volatile uint32_t s_env_lines;
static volatile uint32_t s_err_lines;
static volatile uint32_t s_time_ok;
static volatile uint32_t s_time_bad;
static volatile uint32_t s_probes;
static volatile uint32_t s_overflows;
static volatile ProtoFrameResult s_last_result;

static void Link_Send(ProtoLine *line)
{
  if (line->len == 0U)
  {
    return;
  }
  /* Timeout failures are ignored: the local functions must keep running. */
  (void)HAL_UART_Transmit(&huart1, (uint8_t *)line->data, (uint16_t)line->len,
                          LINK_TX_TIMEOUT);
  s_tx_lines++;
}

static uint8_t Link_Dequeue(uint8_t *byte)
{
  if (s_tail == s_head)
  {
    return 0U;
  }
  *byte = s_queue[s_tail];
  s_tail = (uint16_t)((s_tail + 1U) % LINK_QUEUE_SIZE);
  return 1U;
}

void App_Link_RxIRQ(uint8_t byte)
{
  uint16_t next = (uint16_t)((s_head + 1U) % LINK_QUEUE_SIZE);

  if (next == s_tail)
  {
    s_overflows++;                 /* visible in the debugger, never silent */
    return;
  }
  s_queue[s_head] = byte;
  s_head = next;
}

static const char *Link_ErrorCode(uint8_t status)
{
  switch (status)
  {
    case 1U:  return "TIMEOUT";
    case 2U:  return "PULSE";
    case 3U:  return "CHECKSUM";
    default:  return "ERROR";
  }
}

static void Link_OnFrame(void)
{
  ProtoFrameResult result = Proto_Validate(s_frame);
  ProtoLine line;

  if (result == PROTO_FRAME_OK)
  {
    (void)Clock_ApplyPacket(s_frame);   /* validates again, writes once */
    s_time_ok++;
  }
  else
  {
    if (result == PROTO_FRAME_PROBE)
    {
      s_probes++;
    }
    s_time_bad++;                       /* the clock is left untouched */
  }

  s_last_result = result;
  Proto_BuildTime(&line, s_ack, result);
  Link_Send(&line);
}

void App_Link_Init(void)
{
  ProtoLine line;

  s_head = 0U;
  s_tail = 0U;
  s_pos = 0U;
  s_ack = 0U;
  s_cmd_state = 0U;
  s_done = dht11.successes + dht11.failures;

  s_rx_bytes = 0U;
  s_tx_lines = 0U;
  s_env_lines = 0U;
  s_err_lines = 0U;
  s_time_ok = 0U;
  s_time_bad = 0U;
  s_probes = 0U;
  s_overflows = 0U;
  s_last_result = PROTO_FRAME_OK;

  Proto_BuildBoot(&line, "STM32F407ZET6");
  Link_Send(&line);

  /* Tell the PC which scan direction is active, so the page can show it
     before anybody presses a direction button. */
  Proto_BuildRot(&line, LCD_Rotation());
  Link_Send(&line);

  (void)HAL_UART_Receive_IT(&huart1, &s_rx_byte, 1U);
}

void App_Link_Task(void)
{
  ProtoLine line;
  uint8_t budget = LINK_RX_BUDGET;
  uint8_t byte;

  while (budget > 0U)
  {
    budget--;
    if (Link_Dequeue(&byte) == 0U)
    {
      break;
    }

    s_rx_bytes++;
    s_ack++;
    Proto_BuildAck(&line, s_ack);
    Link_Send(&line);

    /* Diagnostic command: FE 'R' <0..3> selects the LCD scan direction.
       0xFE cannot begin a frame and is not the 0xFF probe, so the three
       paths stay independent. */
    if (byte == PROTO_CMD_ESCAPE)
    {
      s_cmd_state = 1U;
      continue;
    }
    if (s_cmd_state == 1U)
    {
      s_cmd_state = (byte == (uint8_t)PROTO_CMD_ROTATE) ? 2U : 0U;
      continue;
    }
    if (s_cmd_state == 2U)
    {
      s_cmd_state = 0U;
      if (byte < LCD_ROTATION_COUNT)
      {
        LCD_SetRotation(byte);
        UI_Init();                 /* repaint with the new scan direction */
        Proto_BuildRot(&line, LCD_Rotation());
        Link_Send(&line);
      }
      continue;
    }

    if (byte == PROTO_PROBE_BYTE)
    {
      /* 0xFF is not a legal value for any date field, so it can only be the
         host's out-of-band marker: drop the partially assembled frame so the
         next seven bytes start on a clean boundary.  This is what makes a
         receiver that holds 1..6 stray bytes recoverable at all. */
      s_pos = 0U;
      s_probes++;
      Proto_BuildTime(&line, s_ack, PROTO_FRAME_PROBE);
      Link_Send(&line);
      continue;
    }

    s_frame[s_pos] = byte;
    s_pos++;
    if (s_pos >= PROTO_FRAME_LEN)
    {
      s_pos = 0U;
      Link_OnFrame();
    }
  }
}

void App_Link_SampleTask(void)
{
  uint32_t done = dht11.successes + dht11.failures;
  ProtoLine line;

  if (done == s_done)
  {
    return;
  }
  s_done = done;

  if (dht11.status == 0U)
  {
    AppClock clock;
    ProtoClock stamp;

    Clock_Get(&clock);
    stamp.hour = clock.hour;
    stamp.min  = clock.min;
    stamp.sec  = clock.sec;

    Proto_BuildEnv(&line, dht11.attempts, DHT11_TemperatureX10(),
                   DHT11_HumidityX10(), &stamp);
    s_env_lines++;
  }
  else
  {
    Proto_BuildErr(&line, dht11.attempts, Link_ErrorCode(dht11.status));
    s_err_lines++;
  }
  Link_Send(&line);
}

void App_Link_GetStats(AppLinkStats *out)
{
  out->rx_bytes    = s_rx_bytes;
  out->tx_lines    = s_tx_lines;
  out->env_lines   = s_env_lines;
  out->err_lines   = s_err_lines;
  out->time_ok     = s_time_ok;
  out->time_bad    = s_time_bad;
  out->probes      = s_probes;
  out->overflows   = s_overflows;
  out->ack         = s_ack;
  out->last_result = s_last_result;
}

void HAL_UART_RxCpltCallback(UART_HandleTypeDef *huart)
{
  if (huart->Instance == USART1)
  {
    App_Link_RxIRQ(s_rx_byte);          /* queue only, no work in the ISR */
    (void)HAL_UART_Receive_IT(&huart1, &s_rx_byte, 1U);
  }
}

void HAL_UART_ErrorCallback(UART_HandleTypeDef *huart)
{
  if (huart->Instance == USART1)
  {
    /* Framing / noise / overrun: re-arm and keep the data path alive. */
    (void)HAL_UART_Receive_IT(&huart1, &s_rx_byte, 1U);
  }
}
