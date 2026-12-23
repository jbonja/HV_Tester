# Operating Process

**Confirmed by legacy SME, Dec 23, 2026.**

This note records the operating process confirmed with the legacy subject-matter expert, and the auto-ramp rules now implemented in the Python controller (`src/hv_tester_gui/services/run_controller.py`). Hardware markings remain tagged separately in the other `docs/system/` notes.

Where the implemented software is stricter than the SME description, the software rule below supersedes the SME wording.

## Dual roles

A tank run does two jobs at the same time.

1. **Curing / conditioning.** Each DUT in the Fluorinert bath is cured or conditioned by passing controlled current through it. The shared Bertan `835-50P-FL` supply sets the tank voltage. Each station’s `CGH-5 499M 1%` chain is the per-station ballast that limits and shares that current. See [bertan-835-50p-fl.md](bertan-835-50p-fl.md) and [interface-cabinet.md](interface-cabinet.md).
2. **Discharge / breakdown monitoring.** The same stations are watched for discharge or breakdown events. Those events are the **counts** shown for each station.

The eight stations share one high-voltage ramp. A count on one DUT is therefore a plant-wide event, not a private event for that station alone.

## SME-confirmed global ramp pause

If **even one DUT** trips or registers counts:

1. The system **pauses the HV ramp for all DUTs**.
2. The supply **holds at the current voltage**.
3. The hold continues **until the counts disappear**.
4. Ramping then **resumes toward the maximum voltage**.

The pause is global because every station is on the same Bertan output. Holding the present voltage gives the active DUT time to stop discharging before the ramp continues.

## Implemented pause trigger

Any new count on any active station immediately sets a global `paused` flag.

- One count pauses the ramp.
- The trip uses the registered count itself. Quiet Threshold, counts per minute, a rolling window, and other rate calculations do not control pause.
- While `paused` is set, the controller holds the present voltage for every station.

Quiet Threshold and Quiet Period remain on the screen and in the `.dat` file for legacy compatibility. They do not control pause or resume.

This implemented rule matches the SME pause-on-counts intent and is stricter than the previous Python controller, which paused only after a station’s counts-per-minute rate reached Quiet Threshold.

## Implemented resume

The `paused` flag clears only after zero new counts across **all** active stations for **10 consecutive seconds**.

- The controller uses a hard timer, not a computed quiet property.
- Any new count on any active station resets that 10-second timer.
- Only after the flag clears does the ramp step up one voltage increment, or continue an increment that was already in progress.

The SME description said ramping resumes when the counts disappear. The software supersedes that wording with the stricter 10-second zero-count timer.

## Implemented final hold

The software default hold is **15 minutes** at the ending voltage.

A count during the hold:

1. Sets `paused`.
2. Freezes the hold countdown at its current elapsed time.
3. Leaves the run eligible to pass after the counts clear.
4. Leaves the hold timer at the frozen elapsed time.

When counts clear under the same 10-second zero-count rule, the countdown resumes from where it stopped. The saved hold duration is the unpaused elapsed hold time.

The SME description required a clean hold and left freeze-versus-reset unspecified. The software freezes and later resumes. That implemented hold rule supersedes a reading that would keep the countdown running through a hold-period count, and it also supersedes a reading that would fail or restart the hold on the first hold-period count.

## Pass criterion

**SME confirmation:** the run, and the part, **passes** if it reaches the maximum voltage and completes the hold cleanly.

**Implemented software evaluation:** the controller records pass/fail when the run ends.

- **PASS:** the run reaches the ending (maximum) voltage and the full hold duration completes without interruption from unresolved counts.
- **FAIL:** the operator stops the run early, the run errors, or the hold never completes because counts remain unresolved.

A count during the ramp or the hold does not by itself fail the run. If the 10-second clear timer later expires and the full hold then completes, the run can still pass. The result is stored as `m_result` and shown on the status bar and in the completion dialog.

The previous controller finished the hold and showed Cycle complete without evaluating pass/fail. The implemented controller now evaluates that result.

## What this note does not settle

The SME process and the implemented software rules do not replace the remaining continuity and calibration checks in [open-field-checks.md](open-field-checks.md). The pre-fix comparison of the earlier quiet-threshold controller with the SME process is retained, dated, in [controller-audit.md](controller-audit.md).
