"""Recompute every number the lab asks for, from the configured parameters.

    python tools/calc_timing.py

It prints the TIM6 tick, the PWM frequency and period, the effective duty for
the four compare values, and the breathing period for the 2 s and 4 s settings.
The constants mirror Core/Inc/app_config.h and the CubeMX configuration; the
firmware additionally pins the breathing step with a compile-time static
assert, so a wrong parameter cannot build.
"""

from __future__ import annotations

TIM6_CLK = 84_000_000          # APB1 timer clock, 42 MHz x 2
TIM6_PSC = 83
TIM6_ARR = 999

TIM10_CLK = 168_000_000        # APB2 timer clock, 84 MHz x 2
TIM10_PSC = 20
TIM10_ARR = 799

PWM_MAX = 800                  # compare range, CCR1 = 0..800
BREATH_INTERVAL_MS = 5
BLINK_HALF_MS = 500


def main() -> None:
    tick_s = (TIM6_PSC + 1) * (TIM6_ARR + 1) / TIM6_CLK
    pwm_hz = TIM10_CLK / ((TIM10_PSC + 1) * (TIM10_ARR + 1))
    pwm_s = 1.0 / pwm_hz

    print("== TIM6: 1 ms application tick ==")
    print("  input clock      : %.0f Hz" % TIM6_CLK)
    print("  (PSC+1)*(ARR+1)  : %d * %d = %d" %
          (TIM6_PSC + 1, TIM6_ARR + 1, (TIM6_PSC + 1) * (TIM6_ARR + 1)))
    print("  period           : %.6f s = %.3f ms" % (tick_s, tick_s * 1000))
    assert abs(tick_s * 1000 - 1.0) < 1e-9, "TIM6 must tick every 1 ms"

    print()
    print("== TIM10_CH1: PWM ==")
    print("  input clock      : %.0f Hz" % TIM10_CLK)
    print("  divider          : %d * %d = %d" %
          (TIM10_PSC + 1, TIM10_ARR + 1, (TIM10_PSC + 1) * (TIM10_ARR + 1)))
    print("  frequency        : %.0f Hz" % pwm_hz)
    print("  period           : %.1f us" % (pwm_s * 1e6))
    assert abs(pwm_hz - 10_000) < 1e-6, "PWM must be 10 kHz"

    print()
    print("== effective duty, CCR1 / (ARR+1) = CCR1 / 800 ==")
    print("  CCR1   low-duty   LED")
    for ccr, note in ((0, "off"), (200, "dim"), (400, "half"), (800, "full on")):
        duty = ccr / (TIM10_ARR + 1)
        print("  %4d   %6.1f %%   %s" % (ccr, duty * 100, note))
    print("  OCPolarity = LOW + PWM1: the pin is low while CNT < CCR1,")
    print("  and the LED is low-active, so a larger CCR1 is brighter.")
    print("  Scope high-level duty = 1 - low-level duty.")

    print()
    print("== blink ==")
    print("  toggle every %d ms -> full period %d ms (%.1f s)" %
          (BLINK_HALF_MS, 2 * BLINK_HALF_MS, 2 * BLINK_HALF_MS / 1000))

    print()
    print("== breathing ==")
    for period_ms in (2000, 4000):
        half_ms = period_ms // 2
        steps = half_ms // BREATH_INTERVAL_MS
        step = PWM_MAX // steps
        print("  period %d ms -> half %d ms -> %d steps of %d ms -> step %d" %
              (period_ms, half_ms, steps, BREATH_INTERVAL_MS, step))
        actual = 2 * steps * BREATH_INTERVAL_MS
        print("     recomputed period: %d ms" % actual)
        assert actual == period_ms, "step/timebase must reproduce the period"
    print("  PWM frequency and the 0..800 range are identical for both,")
    print("  only the compare step changes: 4 (2 s) and 2 (4 s).")


if __name__ == "__main__":
    main()
