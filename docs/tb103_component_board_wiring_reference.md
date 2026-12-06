# TB-103 + Component Board Wiring Reference

This document captures the recommended migration from legacy DT730 channel wiring to a TB-103 based setup with a separate component board.

## Scope

- Legacy channels CH1-CH8 from DT730 mapping workbook.
- New acquisition endpoint: TB-103 connected to USB-2627 or USB-2637.
- Physical topology: bulkhead connectors -> component board -> TB-103 screw terminals.

## Recommended Physical Topology

- Route each channel as a twisted pair: CHx_H and CHx_L.
- Place channel RC components on the component board, close to the TB-103 side.
- Use one analog ground bus on the component board and tie it to TB-103 analog ground at one point.
- Keep digital returns separate from analog returns until the approved reference point.

## Wiring Diagram

```mermaid
flowchart LR
    subgraph BH[Bulkhead Connectors]
        B1[CH1..CH8 inputs]
        SH[Shield / Chassis]
    end

    subgraph CB[Component Board]
        R1[Per-channel resistor]
        C1[Per-channel 800 pF capacitor]
        AG[Analog Ground Bus]
    end

    subgraph TB[TB-103 Screw Terminals]
        TPH[AIx_H terminals]
        TPL[AIx_L terminals]
        TAG[AGND]
    end

    subgraph DAQ[USB-2627 / USB-2637]
        AI[AI channels]
    end

    B1 --> R1
    B1 --> C1
    R1 --> TPH
    C1 --> TPL
    TPH --> AI
    TPL --> AI
    AG --> TAG
    SH --> AG
```

## Channel Mapping Table (From DT730 Workbook)

| Channel | Legacy H terminal | Legacy L terminal | Suggested TB-103 pair | Component between H-L | Notes |
|---|---:|---:|---|---|---|
| CH1 | 100 (AIN00_H) | 99 (AIN00_L) | AI0_H / AI0_L | 47 kOhm + 800 pF | Preserve values exactly |
| CH2 | 98 (AIN01_H) | 97 (AIN01_L) | AI1_H / AI1_L | 47 kOhm + 800 pF | Preserve values exactly |
| CH3 | 96 (AIN02_H) | 95 (AIN02_L) | AI2_H / AI2_L | 10 kOhm + 800 pF | Preserve values exactly |
| CH4 | 94 (AIN03_H) | 93 (AIN03_L) | AI3_H / AI3_L | 47 kOhm + 800 pF | Preserve values exactly |
| CH5 | 92 (AIN04_H) | 91 (AIN04_L) | AI4_H / AI4_L | 10 kOhm + 800 pF | Preserve values exactly |
| CH6 | 90 (AIN05_H) | 89 (AIN05_L) | AI5_H / AI5_L | 65 kOhm + 800 pF | Preserve values exactly |
| CH7 | 88 (AIN06_H) | 87 (AIN06_L) | AI6_H / AI6_L | 65 kOhm + 800 pF | Preserve values exactly |
| CH8 | 86 (AIN07_H) | 85 (AIN07_L) | AI7_H / AI7_L | 65 kOhm + 800 pF | Preserve values exactly |

## Why Resistor Differences Matter

These channels are not equivalent RC networks. With C = 800 pF:

- R = 10 kOhm -> tau ~= 8 us, fc ~= 19.9 kHz
- R = 47 kOhm -> tau ~= 37.6 us, fc ~= 4.23 kHz
- R = 65 kOhm -> tau ~= 52 us, fc ~= 3.06 kHz

Different values mean different loading and filtering. Keep each channel's original resistor value unless you intentionally redesign and re-validate behavior.

### Additional Workbook Cap Entries (Not CH1-CH8 Signal Paths)

- DAC0 path entry: 20 pF between terminal 34 and 36, and 800 pF to shield.
- AIN08 entry: 20 pF between terminal 83 and 84, and 800 pF to shield.

Retain these exactly if those paths are included in your migrated build.

## Build and Verification Checklist

- [ ] Continuity verified from bulkhead pin to component board to TB-103 terminal for each channel.
- [ ] Each channel resistor value verified against table (CH1-CH8).
- [ ] Each channel capacitor value verified as 800 pF (or documented replacement tolerance).
- [ ] No channel-to-channel shorts.
- [ ] AGND tie-point verified as single-point connection.
- [ ] Baseline noise logged with all channels connected and stimulus off.
- [ ] Per-channel response check logged against legacy behavior.

## Optional USB-2637 Expansion

- Keep CH1-CH8 on AI0-AI7 for compatibility.
- Use AI8+ for new measurements only after baseline validation is complete.
- Add expansion channels in groups and verify no disturbance to CH1-CH8.

## Harness Traveler (Pin-by-Pin)

Use this as the wiring traveler for build and QA signoff. The default rows reflect the mapped DB25 channel numbering from your workbook (DB25_1..DB25_8).

| Harness ID | Bulkhead connector | Bulkhead pin | Wire color | Component board net (in) | Component board elements | Component board net (out) | TB-103 terminal | DAQ channel role | Continuity | Notes |
|---|---|---:|---|---|---|---|---|---|---|---|
| H-CH1-H | DB25 | 1 |  | CH1_H_IN | R=47 kOhm, C=800 pF to CH1_L | CH1_H_OUT | AI0_H | CH1 high |  |  |
| H-CH1-L | DB25 | L bus |  | CH1_L_IN | paired return for CH1 | CH1_L_OUT | AI0_L | CH1 low |  |  |
| H-CH2-H | DB25 | 2 |  | CH2_H_IN | R=47 kOhm, C=800 pF to CH2_L | CH2_H_OUT | AI1_H | CH2 high |  |  |
| H-CH2-L | DB25 | L bus |  | CH2_L_IN | paired return for CH2 | CH2_L_OUT | AI1_L | CH2 low |  |  |
| H-CH3-H | DB25 | 3 |  | CH3_H_IN | R=10 kOhm, C=800 pF to CH3_L | CH3_H_OUT | AI2_H | CH3 high |  |  |
| H-CH3-L | DB25 | L bus |  | CH3_L_IN | paired return for CH3 | CH3_L_OUT | AI2_L | CH3 low |  |  |
| H-CH4-H | DB25 | 4 |  | CH4_H_IN | R=47 kOhm, C=800 pF to CH4_L | CH4_H_OUT | AI3_H | CH4 high |  |  |
| H-CH4-L | DB25 | L bus |  | CH4_L_IN | paired return for CH4 | CH4_L_OUT | AI3_L | CH4 low |  |  |
| H-CH5-H | DB25 | 5 |  | CH5_H_IN | R=10 kOhm, C=800 pF to CH5_L | CH5_H_OUT | AI4_H | CH5 high |  |  |
| H-CH5-L | DB25 | L bus |  | CH5_L_IN | paired return for CH5 | CH5_L_OUT | AI4_L | CH5 low |  |  |
| H-CH6-H | DB25 | 6 |  | CH6_H_IN | R=65 kOhm, C=800 pF to CH6_L | CH6_H_OUT | AI5_H | CH6 high |  |  |
| H-CH6-L | DB25 | L bus |  | CH6_L_IN | paired return for CH6 | CH6_L_OUT | AI5_L | CH6 low |  |  |
| H-CH7-H | DB25 | 7 |  | CH7_H_IN | R=65 kOhm, C=800 pF to CH7_L | CH7_H_OUT | AI6_H | CH7 high |  |  |
| H-CH7-L | DB25 | L bus |  | CH7_L_IN | paired return for CH7 | CH7_L_OUT | AI6_L | CH7 low |  |  |
| H-CH8-H | DB25 | 8 |  | CH8_H_IN | R=65 kOhm, C=800 pF to CH8_L | CH8_H_OUT | AI7_H | CH8 high |  |  |
| H-CH8-L | DB25 | L bus |  | CH8_L_IN | paired return for CH8 | CH8_L_OUT | AI7_L | CH8 low |  |  |
| H-AGND | Bulkhead shell or AGND pin |  |  | AGND_IN | single-point tie only | AGND_OUT | AGND | analog reference |  |  |
| H-SHIELD | Cable shield | shell |  | SHIELD_IN | terminate per grounding policy | SHIELD_OUT | chassis/AGND policy point | shield drain |  |  |

### Traveler Notes

- Replace `L bus` with the actual physical bulkhead return pin numbers once confirmed.
- Keep each channel as a true pair in the harness bundle (H with its matching L).
- Do not merge channel return conductors in the cable; merge only at the designed analog bus point on the component board.

## If No L Termination Exists at Bulkhead

If the bulkhead only presents one pin per channel and no per-channel low/return point, use one of these two approaches.

### Approach A: Keep Legacy Single-Ended Topology (Recommended Immediate Path)

- Treat each channel as signal-only from bulkhead to component board.
- Create channel low/reference on the component board from the analog ground bus (matching legacy behavior).
- Route short twisted pair from component board to TB-103 (`AIx_H` and `AIx_L`), where `AIx_L` is the board-defined reference node.
- Configure the DAQ input mode per board manual for single-ended or pseudo-differential behavior.

This does not create true remote differential sensing at the bulkhead, but it is valid and typically the closest match to legacy wiring.

### Approach B: Add Return Pins for True Pairing (Recommended Future Upgrade)

- Reassign spare DB25 pins as `CHx_L` returns.
- Bond each return pin to the source reference at the bulkhead/interface side.
- Run `CHx_H` + `CHx_L` as a true twisted pair to the component board.

### Noise Control When Using Approach A

- Use overall cable shield and terminate shield at one controlled point.
- Keep bulkhead-to-component-board run short.
- Keep analog ground as a single-point/star reference.
- Do not tie channel lows to chassis at multiple points.
