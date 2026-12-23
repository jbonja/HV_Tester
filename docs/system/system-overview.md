# System Overview

This note describes the Incom HV curing-tank tester as observed on December 23, 2026, and how that plant relates to the current software defaults.

## Plant pieces

| Piece | Role | Evidence |
|---|---|---|
| Bertan `835-50P-FL`, S/N `3003` | Positive high-voltage supply, rated `+50KV .006A` | Verified, Dec 23, 2026 photo inspection. See [bertan-835-50p-fl.md](bertan-835-50p-fl.md). |
| Interface cabinet | Four yellow G10/FR4 shelves, station sense networks, and the PC interface panel | Verified for the photographed shelves and blocks. See [interface-cabinet.md](interface-cabinet.md). |
| Curing tank | Dielectric bath with twelve bulkhead cord grips, Alpha `9008A RG8A/U` coax, and a lid interlock | Verified. See [tank-and-safety.md](tank-and-safety.md). |
| 3M Fluorinert FC-40 | Dielectric bath fluid | Verified from the drum label. |
| MCC USB DAQ (USB-2627 class in current software) | Analog I/O between the PC and the cabinet | Software default. The December 23 photographs do not show the DAQ board or TB-103 terminals. |

## Station count

The December 23 visit recorded **four** yellow shelves, numbered **1** at the bottom through **4** at the top, with **two stations per shelf** and **8 test stations** total.

Photograph `10_shelf_numbering_1r_2.jpg` shows the bottom rail marked `1R` and the next shelf marked `2`. Photograph `07_shelf_hv_topology_two_stations.jpg` shows one shelf with two station chains and two front barrier blocks. Labels `3` and `4` were recorded during the visit and are not in the attached photo set.

The application defaults match that station count: **8** active stations on **AI0–AI7**, with the HV monitor on **AI8**. Those are software defaults. The pin-to-station map from the cabinet D-sub to AI0–AI7 remains a remaining field check.

## Signal names used on the plant

The cabinet rear panel uses two coaxial boots labeled **`Vi`** (upper) and **`Vo`** (lower). Those labels are the plant names for the PC-interface coax pair. The photographs do not show which Bertan DB-25 pins, which DAQ channels, or which voltages those two cables carry.

The Bertan chassis prints **Vout MONITOR**, **Iout MONITOR**, **Vout PRGM INPUT**, and **Iout PRGM INPUT**. Whether `Vo` is the Bertan voltage monitor, a cabinet divider, or another node is a remaining field check.

## Operating process

**Confirmed by legacy SME, Dec 23, 2026.** The tank run has two roles at once: curing or conditioning each DUT with controlled current, and discharge/breakdown monitoring (“counts”) on every station. If any one DUT registers counts, the high-voltage ramp pauses for all DUTs at the current voltage until those counts disappear, then ramping resumes toward the maximum voltage. The run passes when it reaches that maximum and completes the hold cleanly. The implemented software rules, including the 10-second zero-count resume timer and hold freeze, are in [operating-process.md](operating-process.md). The dated pre-fix controller comparison is in [controller-audit.md](controller-audit.md).

## Software scaling

The application uses Calibrate HV **8333** volts of high voltage per volt of analog I/O:

- Analog setpoint = commanded HV / 8333
- Present Voltage = monitor AI volts × 8333

At 8333 V/V, 50 kV corresponds to **6.000 V** of monitor analog. A raw Bertan monitor of 0–5 V for 0–50 kV would be 10,000 V/V. A raw 0–10 V monitor would be 5,000 V/V. The chassis pinout does not print the monitor full-scale voltage. Matching `Vo`/`Vi`, the Bertan monitor, and Calibrate HV 8333 is a remaining bench check. See [divider-candidates.md](divider-candidates.md) and [open-field-checks.md](open-field-checks.md).

## What the December 23 visit did not change

Application runtime code, DAQ channel defaults, and Calibrate HV 8333 are unchanged. The TB-103 migration notes in `docs/` describe a proposed replacement interface, not the as-found cabinet.
