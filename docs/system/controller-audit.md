# Python Controller Audit Against the SME Process

**Pre-fix audit, Dec 23, 2026.** This note records the quiet-threshold controller as it stood before the implemented pause/hold/pass-fail change. Current behavior is in [operating-process.md](operating-process.md).

This audit compares `src/hv_tester_gui/services/run_controller.py` with the process in [operating-process.md](operating-process.md). Runtime code was not changed.

**Confirmed by legacy SME, Dec 23, 2026:** pause the ramp for every DUT when any one DUT registers counts, hold the present voltage until those counts disappear, then resume toward maximum voltage. The run passes if it reaches maximum voltage and completes the hold cleanly.

The legacy Win95 sources named in [../legacy_reference.md](../legacy_reference.md) are not in this checkout. The comparison below is against the Python controller, its GUI defaults, and a FakeDaq simulation of that controller.

## Summary

The Python auto-ramp controller **does not match** the SME pause rule.

It does pause a ramp for every scanned station, and it does hold the present setpoint while a station is classified noisy. It resumes after the quiet condition clears. The mismatch is the trip definition: the controller pauses on a **counts-per-minute quiet threshold**, not on **any registered count**. During the final hold, a count is recorded and the hold timer keeps running. The software does not fail the run or reset the hold when a count arrives.

## Ramp pause: any count versus quiet threshold

`RunController._step_unlocked` scans the active stations and sets `loop_quiet` false when any scanned station returns noisy.

`_observe_sample` marks a station noisy only when:

```text
counts_per_min[station] >= Quiet Threshold
```

GUI defaults:

| Control | Default |
|---|---|
| Quiet Threshold (cnt/min) | 2.5 |
| Quiet Period (s) | 10 |
| Period Length (s) | 600 |
| Voltage Increment | 500 |
| Increase Rate (V/s) | 100 |

A completed pulse adds `1 / period_min` to that station’s counts-per-minute. With the default 600 s period, one count adds **0.1**. One count therefore stays far below 2.5 cnt/min.

FakeDaq simulation, default thresholds, start 10 kV, end 23 kV:

| Event | Result |
|---|---|
| One count on station 2 during the ramp | Counts become 1. Quiet stays YES. Setpoint stays at the current step. |
| Repeated counts on that same station | Quiet becomes NO at **33 counts**, when counts/min reaches about 2.55. |
| After that burst stops | Setpoint holds at 10.5 kV while the rate decays and the quiet period runs, then ramping resumes. |

So one DUT can register counts and the ramp continues for every DUT. The SME rule is a pause on the first count. The Python rule is a pause only after the station rate reaches Quiet Threshold.

The noisy test also runs **before** the new count is added on that sample. The count is visible to the quiet test on the following sample.

## Hold at the present voltage, then resume

When a station is noisy and the present setpoint is still below the current destination, `_advance_ramp_unlocked` stops increasing the setpoint. That is a hold at the current voltage for every station, because there is one analog setpoint.

When the present setpoint has already reached the current destination, the controller waits for Quiet Period seconds of continuous quiet, then raises the destination by Voltage Increment and ramps again.

That resume path is close to “wait until the trip condition clears, then continue toward maximum voltage,” with two differences from the SME wording:

- The trip condition is the quiet-threshold rate, not the disappearance of counts.
- After the rate falls back under Quiet Threshold, the default 10 s Quiet Period still has to elapse before the next voltage increment.

In the simulation, after the 33-count burst the rate fell from about 2.62 to about 2.45 within 2 s, and the setpoint started rising again about 11 s after the burst stopped.

## Final hold

When the setpoint reaches End Voltage, the controller enters `HOLDING` and starts the hold timer. Default Hold (min) is 15.

During that hold:

- Station samples are still counted and saved.
- A count does **not** pause the hold timer.
- A count does **not** reset the hold timer.
- A count does **not** fail the run or drop the output.
- When the hold duration elapses, the controller zeros the output, marks the run complete, and the GUI shows Cycle complete.

A FakeDaq hold run that received one count during the hold still completed at 900 s, saved that count, and returned the output to 0 V.

The SME pass rule is that the run reaches maximum voltage and completes the hold cleanly. The Python controller completes the hold and records counts. It does not decide pass or fail from those counts, and it does not treat a hold-period count as a reason to extend or restart the hold.

## Other edge cases

- Only **active stations** are scanned. Default active stations are 8, matching the tank. A count on a channel above the active-station count is not seen and cannot pause the ramp.
- Quiet Threshold **0** makes `counts_per_min >= 0` true even with no counts, so the ramp never advances.
- Engineering mode can select the Hysteresis + Area detector. That changes how a pulse becomes a count. The ramp still pauses only on the quiet-threshold rate.
- If Starting Voltage is already at or above End Voltage, the controller skips the ramp and starts the hold immediately.
- Stop, error, completion, and close still force the analog output to 0 V. Those safety paths are separate from the SME pause rule.

## Follow-up if the SME rule is to be implemented

A later code change would need to decide, explicitly:

1. Whether any new count on any active station pauses the ramp, or whether the legacy quiet-threshold rule stays.
2. Whether “counts disappear” means the instantaneous count activity stops, or the counts-per-minute rate falls under Quiet Threshold.
3. Whether a count during the 15-minute hold pauses, resets, or fails the hold, or is only logged.
4. Whether Cycle complete remains an unconditional hold finish, or becomes a pass/fail result.

Until that decision, treat the Python controller as a quiet-threshold ramp with a timed final hold, and treat the SME statements as the confirmed plant process.
