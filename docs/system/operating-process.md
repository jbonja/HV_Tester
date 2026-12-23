# Operating Process

This note records the auto-ramp operating process implemented in the Python controller (`src/hv_tester_gui/services/run_controller.py`).

A legacy SME confirmation on Dec 23, 2026 described the intended plant process: pause the shared HV ramp for every DUT when any one DUT registers counts, hold the present voltage until the counts disappear, then resume toward maximum voltage. The run passes if it reaches maximum voltage and completes the hold cleanly.

Where this implemented behavior is stricter than that SME description, the software rule below supersedes the SME wording.

## Dual roles

A tank run does two jobs at the same time.

1. **Curing / conditioning.** Each DUT is cured or conditioned at the shared tank voltage.
2. **Discharge / breakdown monitoring.** The same stations are watched for discharge or breakdown events. Those events are the **counts** shown for each station.

The active stations share one high-voltage ramp. A count on one DUT is a plant-wide event.

## Pause trigger

Any new count on any active station immediately sets a global `paused` flag.

- One count pauses the ramp.
- The trip does not use Quiet Threshold, counts per minute, a rolling window, or any other rate calculation.
- While `paused` is set, the controller holds the present voltage for every station.

Quiet Threshold and Quiet Period remain on the screen and in the `.dat` file for legacy compatibility. They do not control pause or resume.

This is the stricter implemented rule. The SME description said the ramp pauses when a DUT registers counts. The previous Python controller paused only after a station's counts-per-minute rate reached Quiet Threshold, so a single count did not pause. The software now pauses on the first count.

## Resume

The `paused` flag clears only after zero new counts across **all** active stations for **10 consecutive seconds**.

- The controller uses a hard timer, not a computed quiet property.
- Any new count on any active station resets that 10-second timer.
- Only after the flag clears does the ramp step up one voltage increment, or continue an increment that was already in progress.

The SME description said ramping resumes when the counts disappear. The software supersedes that wording with the stricter 10-second zero-count timer.

## Final hold

The default hold is **15 minutes** at the ending voltage.

A count during the hold:

1. Sets `paused`.
2. Freezes the hold countdown at its current elapsed time.
3. Does **not** fail the run.
4. Does **not** reset the hold timer to zero.

When counts clear under the same 10-second zero-count rule, the countdown resumes from where it stopped. The saved hold duration is the unpaused elapsed hold time.

The SME description required a clean hold but did not specify freeze-versus-reset. The software freezes and later resumes. That implemented hold rule supersedes a looser reading that would keep the countdown running, and it also supersedes a reading that would fail or restart the hold on the first hold-period count.

## Pass criterion

The software evaluates pass/fail when the run ends.

- **PASS:** the run reaches the ending (maximum) voltage and the full hold duration completes without interruption from unresolved counts.
- **FAIL:** the operator stops the run early, the run errors, or the hold never completes because counts remain unresolved.

A count during the ramp or the hold does not by itself fail the run. If the 10-second clear timer later expires and the full hold then completes, the run can still pass.

The previous controller finished the hold and showed Cycle complete without evaluating pass/fail. The implemented controller now records `m_result` as `PASS` or `FAIL` and shows that result on the status bar and in the completion dialog.
