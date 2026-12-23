# Open Field Checks

These items were **not** established by the December 23, 2026 photo inspection. Complete them with the Bertan supply off, discharged, and locked out, except for any later low-energy calibration step that a qualified person has approved.

Software defaults used for comparison: Calibrate HV **8333**, 8 stations on **AI0–AI7**, HV monitor on **AI8**.

## Maintenance before HV operation

- [ ] Identify the intended landing point of the loose black wire with the blue ring terminal under Shelf 1 (`09_shelf1_loose_ground_ring_terminal.jpg`). Reconnect or deliberately isolate it, and record the result.
- [ ] Confirm cabinet chassis ground, Bertan `GND` stud, and tank/cage bonds.
- [ ] Confirm the selected Bertan line voltage matches the installed supply. The chassis prints both 115 V and 230 V ratings.
- [ ] Confirm Fluorinert FC-40 level and that the tank lid/divider is closed on its interlock switch.

## Continuity

- [ ] Map each cabinet rear D-sub pin to a station coax, shield, and return.
- [ ] Map each of the 8 physical stations to AI0–AI7.
- [ ] Trace cabinet `Vi` and `Vo` to their source nodes (Bertan DB-25, Shelf 1 auxiliary block, or another point).
- [ ] Trace each Bertan DB-25 pin used by the custom perfboard adapter, including the `852` device, the two smaller diodes, and the blue resistor.
- [ ] Trace Bertan ENABLE INPUT, LOGIC COMMON, and REMOTE ENABLE OUT to the tank interlock and/or LM311 board.
- [ ] Trace the LM311 `HV INPUT`, `LED OUTPUT`, `GND`, and `+5Vdc` terminals.
- [ ] Trace each tank bulkhead RG8A/U cable to a station or HV feed.
- [ ] Confirm whether each station CGH-5 chain is four 499 MΩ resistors in series, and which corona ball the tank lead uses.
- [ ] Confirm how `RN65D 2322F`, the small axial resistor, the ceramic capacitor, the red `9927` disc, and the yellow capacitor are wired on each station block.
- [ ] Confirm the Shelf 1 `2.5M` / `1.5KE` block connections and the gray cable destination.
- [ ] Decode the small station-block axial resistor and the ceramic capacitor values if they affect sense scaling.
- [ ] Identify the red `9927` disc as a varistor or a capacitor, and record its value.
- [ ] Read the full `1.5KE` standoff-voltage suffix.

## Calibration and scaling

- [ ] Measure Bertan Vout MONITOR full scale on this unit: 0–5 V, 0–10 V, or another range. The chassis print does not state the range.
- [ ] Measure Bertan Vout PRGM INPUT full scale on this unit.
- [ ] Measure DC voltage on `Vo` and `Vi` at a known low HV setpoint, after an approved ramp plan.
- [ ] Compare those voltages with DAQ AI8 and with Present Voltage = AI volts × 8333.
- [ ] Confirm whether 50 kV is intended to produce 6.000 V at the monitor input that Calibrate HV 8333 assumes.
- [ ] Confirm the DAQ AO command that reaches Bertan Vout PRGM INPUT, including any adapter attenuation.
- [ ] Confirm ENABLE INPUT polarity on this chassis. Do not copy polarity from a later 800-series manual without measuring.

## Interlock

- [ ] Confirm the lid microswitch changes state when the lid/divider opens.
- [ ] Confirm the cage LED and the LM311 `LED OUTPUT` follow the intended state.
- [ ] Confirm HV cannot be enabled with the interlock open.

## Record

| Date | Person | Supply locked out (Y/N) | Checks completed | Result | Notes |
|---|---|---|---|---|---|
|  |  |  |  |  |  |
