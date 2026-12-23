# Operating Process

**Confirmed by legacy SME, Dec 23, 2026.**

This note records the operating process confirmed with the legacy subject-matter expert. Hardware markings remain tagged separately in the other `docs/system/` notes.

## Dual roles

A tank run does two jobs at the same time.

1. **Curing / conditioning.** Each DUT in the Fluorinert bath is cured or conditioned by passing controlled current through it. The shared Bertan `835-50P-FL` supply sets the tank voltage. Each station’s `CGH-5 499M 1%` chain is the per-station ballast that limits and shares that current. See [bertan-835-50p-fl.md](bertan-835-50p-fl.md) and [interface-cabinet.md](interface-cabinet.md).
2. **Discharge / breakdown monitoring.** The same stations are watched for discharge or breakdown events. Those events are the **counts** shown for each station.

The eight stations share one high-voltage ramp. A count on one DUT is therefore a plant-wide event, not a private event for that station alone.

## Global ramp pause

If **even one DUT** trips or registers counts:

1. The system **pauses the HV ramp for all DUTs**.
2. The supply **holds at the current voltage**.
3. The hold continues **until the counts disappear**.
4. Ramping then **resumes toward the maximum voltage**.

The pause is global because every station is on the same Bertan output. Holding the present voltage gives the active DUT time to stop discharging before the ramp continues.

## Pass criterion

The run, and the part, **passes** if it reaches the maximum voltage and completes the hold cleanly.

The current software default hold is **15 minutes** at the ending voltage. That hold duration is a software and work-instruction default. The SME confirmation is the pass rule: reach maximum voltage, then complete the hold cleanly.

## What this confirmation does not settle

The SME process describes intended plant behavior. It does not replace the remaining continuity and calibration checks in [open-field-checks.md](open-field-checks.md). It also does not by itself prove that the current Python controller implements every clause. That comparison is in [controller-audit.md](controller-audit.md).
