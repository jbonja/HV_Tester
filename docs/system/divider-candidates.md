# Divider Candidates and Calibration Arithmetic

This note uses **marked** resistor values from the December 23, 2026 photographs. It does **not** assert a confirmed schematic. Continuity has not established which parts form the station sense divider or the HV monitor divider.

## Marked values

| Part | Marking | Value used here | Where seen |
|---|---|---|---|
| HV resistor | `CGH-5` `499M 1%` | 499 MΩ | Shelf chains |
| Station precision resistor | `RN65D 2322F` | 23.2 kΩ | Station block, back |
| Shelf 1 auxiliary resistor | `2.5M` | 2.5 MΩ | Shelf 1 right block |
| Shelf 1 auxiliary TVS | `1.5KE` | standoff voltage not fully legible | Same block, appears in parallel with `2.5M` |

Four CGH-5 resistors in series would be **1.996 GΩ**. Two in series would be **0.998 GΩ**.

## Software and supply scales

| Scale | High voltage per analog volt | Analog volts at 50 kV |
|---|---:|---:|
| Application Calibrate HV **8333** | 8333 V/V | **6.000 V** |
| 0–5 V monitor for 0–50 kV | 10,000 V/V | 5.000 V |
| 0–10 V monitor for 0–50 kV | 5,000 V/V | 10.000 V |

Calibrate HV 8333 matches a **6 V** full-scale monitor at 50 kV. It does not match a raw 0–5 V or 0–10 V Bertan monitor. The Bertan chassis does not print the monitor full-scale voltage. Measure Vout MONITOR, `Vo`, and AI8 before changing software calibration.

## Candidate arithmetic

These rows answer “what voltage would appear if these marked parts formed a simple two-resistor divider from 50 kV?” They are comparison cases only.

| Candidate top | Candidate bottom | Ratio | Volts at 50 kV | Implied V/V |
|---|---|---:|---:|---:|
| 4 × 499 MΩ (1.996 GΩ) | 23.2 kΩ | 1.162 × 10⁻⁵ | 0.581 V | 86,036 |
| 2 × 499 MΩ (0.998 GΩ) | 23.2 kΩ | 2.325 × 10⁻⁵ | 1.162 V | 43,018 |
| 4 × 499 MΩ | 2.5 MΩ | 1.251 × 10⁻³ | 62.55 V | 799 |
| 2 × 499 MΩ | 2.5 MΩ | 2.499 × 10⁻³ | 124.9 V | 400 |

None of those simple pairs produces 6.000 V at 50 kV, so none of them by itself explains Calibrate HV 8333.

Other comparison cases, still unverified:

- A 2.5 MΩ bottom leg would need about **20.83 GΩ** of top resistance to produce 6 V at 50 kV, about **25.00 GΩ** to produce 5 V, and about **12.50 GΩ** to produce 10 V.
- A 1.996 GΩ top (four 499 MΩ resistors) would need about **240 kΩ** bottom resistance to produce 6 V at 50 kV, about **200 kΩ** for 5 V, and about **399 kΩ** for 10 V. The marked 23.2 kΩ and 2.5 MΩ values are not those bottoms.

The station RN65D 23.2 kΩ parts and the Shelf 1 2.5 MΩ / 1.5KE block may belong to different circuits: station pulse or leakage sense, and a cabinet HV monitor. The photographs support that they are different assemblies. They do not assign either assembly to AI0–AI7 or AI8.

## Rating check for a four-resistor CGH-5 chain

If four 499 MΩ CGH-5 resistors were in series across 50 kV:

- chain current ≈ 25.1 µA
- voltage per resistor ≈ 12.5 kV
- dissipation per resistor ≈ 0.31 W

The CGH-5 published ratings are 20 kV and 5 W. This check does not prove the as-built chain is four series resistors from 50 kV to the sense node. The tank lead taps a corona ball along the chain, so the tank load and the sense network share the chain in a way that still needs a continuity trace.

## What to measure

1. Resistance from the Bertan HV output node to each station sense node, with the supply locked out and discharged.
2. Resistance from each station sense node to cabinet ground or analog common.
3. Resistance of the Shelf 1 `2.5M` / `1.5KE` network to the gray cable and to ground.
4. DC voltage on Bertan pin 4 (Vout MONITOR), cabinet `Vo`, and DAQ AI8 at a known low HV setpoint, after a qualified HV ramp plan is approved.
5. DC voltage on Bertan pins 1/2 (Vout PRGM INPUT) versus the DAQ AO command.

Record the results in [open-field-checks.md](open-field-checks.md).
