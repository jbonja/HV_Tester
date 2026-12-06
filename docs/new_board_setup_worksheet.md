# New Board Setup Worksheet (Legacy Match)

Use this worksheet at the bench to replicate the legacy board wiring and verify the new board before HV operation.

## What We Know Already

- Legacy interface board is an 8-channel passive interface (Vin and Vout per channel).
- DT730 mapping workbook values for active channel paths use 800 pF capacitors with per-channel resistors.
- Additional mapped entries include 20 pF in specific non-CH1-CH8 paths (for example DAC0/AIN08 entries).
- Board sections include screw terminals, coax jacks, and a multi-pin harness connector.

## What Is Still Missing

- Exact per-channel pinout from legacy board to harness pins.
- Exact resistor values and positions per channel.
- Ground and shield tie-point details that must be preserved.

## A. Channel Mapping Table (Fill During Trace)

| CH | Legacy Terminal Label | Legacy Pin/Hole | Legacy Wire Color | New Board Terminal | New Pin/Hole | Continuity Pass (Y/N) | Notes |
|---|---|---|---|---|---|---|---|
| 1 |  |  |  |  |  |  |  |
| 2 |  |  |  |  |  |  |  |
| 3 |  |  |  |  |  |  |  |
| 4 |  |  |  |  |  |  |  |
| 5 |  |  |  |  |  |  |  |
| 6 |  |  |  |  |  |  |  |
| 7 |  |  |  |  |  |  |  |
| 8 |  |  |  |  |  |  |  |

## B. Vin and Vout Pairing Per Channel

| CH | Vin Source Connector | Vin Destination | Vout Source Connector | Vout Destination | Matched to Legacy (Y/N) | Notes |
|---|---|---|---|---|---|---|
| 1 |  |  |  |  |  |  |
| 2 |  |  |  |  |  |  |
| 3 |  |  |  |  |  |  |
| 4 |  |  |  |  |  |  |
| 5 |  |  |  |  |  |  |
| 6 |  |  |  |  |  |  |
| 7 |  |  |  |  |  |  |
| 8 |  |  |  |  |  |  |

## C. Component Replication Log (Per Channel)

| CH | Disc Cap Marking(s) | Cap Value(s) | Resistor Value(s) | Orientation/Placement Matched (Y/N) | Notes |
|---|---|---|---|---|---|
| 1 |  |  |  |  |  |
| 2 |  |  |  |  |  |
| 3 |  |  |  |  |  |
| 4 |  |  |  |  |  |
| 5 |  |  |  |  |  |
| 6 |  |  |  |  |  |
| 7 |  |  |  |  |  |
| 8 |  |  |  |  |  |

## D. Ground and Shield Topology

| Item | Legacy Tie Point | New Board Tie Point | Measured Ohms | Match (Y/N) | Notes |
|---|---|---|---|---|---|
| Coax shield to chassis |  |  |  |  |  |
| Signal ground to common bus |  |  |  |  |  |
| Connector ground pin(s) |  |  |  |  |  |
| Any drain/shield wire |  |  |  |  |  |

## E. Bring-Up and Verification Checklist

- [ ] Visual inspection complete (no wrong-value parts, no solder bridges).
- [ ] Continuity verified for all CH1-CH8 Vin and Vout paths.
- [ ] No shorts between adjacent channels.
- [ ] No shorts from signal lines to chassis unless intentional.
- [ ] Low-voltage injection test passes on each channel.
- [ ] Initial AO/AI loopback checks logged.
- [ ] HV ramp performed with current limit.
- [ ] Final pass/fail recorded for each channel.

## F. Bench Log

| Date | Technician | Meter/Scope Used | Supply Used | Current Limit | Result |
|---|---|---|---|---|---|
|  |  |  |  |  |  |

## G. Photo Capture List (Take These)

Take all photos with labels visible and one ruler reference in frame.

1. Full top-down legacy board photo (entire board in frame).
2. Full top-down new board photo (entire board in frame).
3. Each terminal block close-up (all markings readable).
4. Multi-pin connector close-up (pin numbers visible).
5. Coax/BNC jack side and top view (show cable destination).
6. Every resistor network cluster (color bands readable).
7. Every red disc capacitor cluster (markings readable: 533, 104, etc.).
8. Ground/chassis tie points and shield termination points.
9. Wire harness both ends in same shot sequence (A-end then B-end).

## H. Minimum Camera Rules for Useful Trace Photos

- Use highest resolution mode.
- Keep camera perpendicular to board for mapping shots.
- Add one angled shot only for depth/clearance.
- Avoid glare: diffuse light or off-axis light.
- Retake any shot where text is not legible at zoom.

## I. DT730 Table 34 Terminal Map (Manual Transcription)

Source: DT3000 Series User Manual, Table 34 (pages 134-137).

| Terminal | Single-Ended Signal | Differential/Pair Signal | Resistor(s) | Notes |
|---|---|---|---|---|
| 1 | Digital Ground |  | N/A |  |
| 2 | Digital Ground |  | N/A |  |
| 3 | UCLK_OUT |  | N/A |  |
| 4 | RESERVED |  | N/A |  |
| 5 | USER_GATE |  | N/A |  |
| 6 | EADTRIG/EDATRIG |  | N/A |  |
| 7 | USER_CLK1 |  | N/A |  |
| 8 | EADCLK1 |  | N/A |  |
| 9 | Digital Ground |  | N/A |  |
| 10 | Digital Ground |  | N/A |  |
| 11 | RESERVED |  | N/A |  |
| 12 | RESERVED |  | N/A |  |
| 13 | +5V_OUT |  | N/A |  |
| 14 | +5V_OUT |  | N/A |  |
| 15 | Digital Ground |  | N/A |  |
| 16 | Digital Ground |  | N/A |  |
| 17 | DIG_IOB3 |  | N/A |  |
| 18 | DIG_IOA3 |  | N/A |  |
| 19 | DIG_IOB2 |  | N/A |  |
| 20 | DIG_IOA2 |  | N/A |  |
| 21 | DIG_IOB1 |  | N/A |  |
| 22 | DIG_IOA1 |  | N/A |  |
| 23 | DIG_IOB0 |  | N/A |  |
| 24 | DIG_IOA0 |  | N/A |  |
| 25 | Digital Ground |  | N/A |  |
| 26 | Digital Ground |  | N/A |  |
| 27 | -15V_OUT |  | N/A |  |
| 28 | +15V_OUT |  | N/A |  |
| 29 | Analog Common |  | N/A |  |
| 30 | Analog Common |  | N/A |  |
| 31 | DAC1_GND |  | N/A |  |
| 32 | DAC1_OUT |  | N/A |  |
| 33 | DAC0_GND |  | N/A |  |
| 34 | DAC0_OUT |  | N/A |  |
| 35 | Amp Low |  | N/A | W1 can connect Amp Low to Analog Gnd |
| 36 | Analog Gnd |  | N/A |  |
| 37 | AIN63 | AIN31_L | R32, R64 |  |
| 38 | AIN55 | AIN31_H |  |  |
| 39 | AIN62 | AIN30_L | R31, R63 |  |
| 40 | AIN54 | AIN30_H |  |  |
| 41 | AIN61 | AIN29_L | R30, R62 |  |
| 42 | AIN53 | AIN29_H |  |  |
| 43 | AIN60 | AIN28_L | R29, R61 |  |
| 44 | AIN52 | AIN28_H |  |  |
| 45 | AIN59 | AIN27_L | R28, R60 |  |
| 46 | AIN51 | AIN27_H |  |  |
| 47 | AIN58 | AIN26_L | R27, R59 |  |
| 48 | AIN50 | AIN26_H |  |  |
| 49 | AIN57 | AIN25_L | R26, R58 |  |
| 50 | AIN49 | AIN25_H |  |  |
| 51 | AIN56 | AIN24_L | R25, R57 |  |
| 52 | AIN48 | AIN24_H |  |  |
| 53 | AIN47 | AIN23_L | R24, R56 |  |
| 54 | AIN39 | AIN23_H |  | Verify with printed manual (as listed) |
| 55 | AIN46 | AIN22_L | R23, R55 |  |
| 56 | AIN38 | AIN22_H |  |  |
| 57 | AIN45 | AIN21_L | R22, R54 |  |
| 58 | AIN37 | AIN21_H |  |  |
| 59 | AIN44 | AIN20_L | R21, R53 |  |
| 60 | AIN36 | AIN20_H |  |  |
| 61 | AIN43 | AIN19_L | R20, R52 |  |
| 62 | AIN35 | AIN19_H |  |  |
| 63 | AIN42 | AIN18_L | R19, R51 |  |
| 64 | AIN34 | AIN18_H |  |  |
| 65 | AIN41 | AIN17_L | R18, R50 |  |
| 66 | AIN33 | AIN17_H |  |  |
| 67 | AIN40 | AIN16_L | R17, R49 |  |
| 68 | AIN32 | AIN16_H |  |  |
| 69 | AIN31 | AIN15_L | R16, R48 |  |
| 70 | AIN23 | AIN15_H |  |  |
| 71 | AIN30 | AIN14_L | R15, R47 |  |
| 72 | AIN22 | AIN14_H |  |  |
| 73 | AIN29 | AIN13_L | R14, R46 |  |
| 74 | AIN21 | AIN13_H |  |  |
| 75 | AIN28 | AIN12_L | R13, R45 |  |
| 76 | AIN20 | AIN12_H |  |  |
| 77 | AIN27 | AIN11_L | R12, R44 |  |
| 78 | AIN19 | AIN11_H |  |  |
| 79 | AIN26 | AIN10_L | R11, R43 |  |
| 80 | AIN18 | AIN10_H |  |  |
| 81 | AIN25 | AIN09_L | R10, R42 |  |
| 82 | AIN17 | AIN09_H |  |  |
| 83 | AIN24 | AIN08_L | R9, R41 |  |
| 84 | AIN16 | AIN08_H |  |  |
| 85 | AIN15 | AIN07_L | R8, R40 |  |
| 86 | AIN07 | AIN07_H |  |  |
| 87 | AIN14 | AIN06_L | R7, R39 |  |
| 88 | AIN06 | AIN06_H |  |  |
| 89 | AIN13 | AIN05_L | R6, R38 |  |
| 90 | AIN05 | AIN05_H |  |  |
| 91 | AIN12 | AIN04_L | R5, R37 |  |
| 92 | AIN04 | AIN04_H |  |  |
| 93 | AIN11 | AIN03_L | R4, R36 |  |
| 94 | AIN03 | AIN03_H |  |  |
| 95 | AIN10 | AIN02_L | R3, R35 |  |
| 96 | AIN02 | AIN02_H |  |  |
| 97 | AIN09 | AIN01_L | R2, R34 |  |
| 98 | AIN01 | AIN01_H |  |  |
| 99 | AIN08 | AIN00_L | R1, R33 |  |
| 100 | AIN00 | AIN00_H |  |  |

Note from manual: screw terminal assignments match J1 connector pin numbers.

## J. DT730 to New DAQ Mapping (Fill for Final Migration)

Use this as the final one-to-one mapping sheet from legacy DT730 terminal points to the new DAQ hardware channels.

| DT730 Terminal | Legacy Signal | Legacy Function | New DAQ Device | New DAQ Connector/Terminal | New DAQ Channel | Range/Mode | Verified (Y/N) | Notes |
|---|---|---|---|---|---|---|---|---|
| 1 | Digital Ground | DGND |  |  |  |  |  |  |
| 2 | Digital Ground | DGND |  |  |  |  |  |  |
| 3 | UCLK_OUT | Counter/clock out |  |  |  |  |  |  |
| 4 | RESERVED | Reserved |  |  |  |  |  |  |
| 5 | USER_GATE | Gate input |  |  |  |  |  |  |
| 6 | EADTRIG/EDATRIG | External trigger |  |  |  |  |  |  |
| 7 | USER_CLK1 | User clock in |  |  |  |  |  |  |
| 8 | EADCLK1 | External sample clock |  |  |  |  |  |  |
| 9 | Digital Ground | DGND |  |  |  |  |  |  |
| 10 | Digital Ground | DGND |  |  |  |  |  |  |
| 13 | +5V_OUT | Aux +5V output |  |  |  |  |  |  |
| 14 | +5V_OUT | Aux +5V output |  |  |  |  |  |  |
| 15 | Digital Ground | DGND |  |  |  |  |  |  |
| 16 | Digital Ground | DGND |  |  |  |  |  |  |
| 17 | DIG_IOB3 | Digital I/O bank B bit 3 |  |  |  |  |  |  |
| 18 | DIG_IOA3 | Digital I/O bank A bit 3 |  |  |  |  |  |  |
| 19 | DIG_IOB2 | Digital I/O bank B bit 2 |  |  |  |  |  |  |
| 20 | DIG_IOA2 | Digital I/O bank A bit 2 |  |  |  |  |  |  |
| 21 | DIG_IOB1 | Digital I/O bank B bit 1 |  |  |  |  |  |  |
| 22 | DIG_IOA1 | Digital I/O bank A bit 1 |  |  |  |  |  |  |
| 23 | DIG_IOB0 | Digital I/O bank B bit 0 |  |  |  |  |  |  |
| 24 | DIG_IOA0 | Digital I/O bank A bit 0 |  |  |  |  |  |  |
| 25 | Digital Ground | DGND |  |  |  |  |  |  |
| 26 | Digital Ground | DGND |  |  |  |  |  |  |
| 27 | -15V_OUT | Aux -15V output |  |  |  |  |  |  |
| 28 | +15V_OUT | Aux +15V output |  |  |  |  |  |  |
| 29 | Analog Common | Analog common |  |  |  |  |  |  |
| 30 | Analog Common | Analog common |  |  |  |  |  |  |
| 31 | DAC1_GND | AO1 return |  |  |  |  |  |  |
| 32 | DAC1_OUT | AO1 output |  |  |  |  |  |  |
| 33 | DAC0_GND | AO0 return |  |  |  |  |  |  |
| 34 | DAC0_OUT | AO0 output |  |  |  |  |  |  |
| 35 | Amp Low | Amplifier low |  |  |  |  |  |  |
| 36 | Analog Gnd | AGND |  |  |  |  |  |  |
| 37 | AIN63 / AIN31_L | AI31 low |  |  |  |  |  |  |
| 38 | AIN55 / AIN31_H | AI31 high |  |  |  |  |  |  |
| 39 | AIN62 / AIN30_L | AI30 low |  |  |  |  |  |  |
| 40 | AIN54 / AIN30_H | AI30 high |  |  |  |  |  |  |
| 41 | AIN61 / AIN29_L | AI29 low |  |  |  |  |  |  |
| 42 | AIN53 / AIN29_H | AI29 high |  |  |  |  |  |  |
| 43 | AIN60 / AIN28_L | AI28 low |  |  |  |  |  |  |
| 44 | AIN52 / AIN28_H | AI28 high |  |  |  |  |  |  |
| 45 | AIN59 / AIN27_L | AI27 low |  |  |  |  |  |  |
| 46 | AIN51 / AIN27_H | AI27 high |  |  |  |  |  |  |
| 47 | AIN58 / AIN26_L | AI26 low |  |  |  |  |  |  |
| 48 | AIN50 / AIN26_H | AI26 high |  |  |  |  |  |  |
| 49 | AIN57 / AIN25_L | AI25 low |  |  |  |  |  |  |
| 50 | AIN49 / AIN25_H | AI25 high |  |  |  |  |  |  |
| 51 | AIN56 / AIN24_L | AI24 low |  |  |  |  |  |  |
| 52 | AIN48 / AIN24_H | AI24 high |  |  |  |  |  |  |
| 53 | AIN47 / AIN23_L | AI23 low |  |  |  |  |  |  |
| 54 | AIN39 / AIN23_H | AI23 high |  |  |  |  |  | Verify against manual print |
| 55 | AIN46 / AIN22_L | AI22 low |  |  |  |  |  |  |
| 56 | AIN38 / AIN22_H | AI22 high |  |  |  |  |  |  |
| 57 | AIN45 / AIN21_L | AI21 low |  |  |  |  |  |  |
| 58 | AIN37 / AIN21_H | AI21 high |  |  |  |  |  |  |
| 59 | AIN44 / AIN20_L | AI20 low |  |  |  |  |  |  |
| 60 | AIN36 / AIN20_H | AI20 high |  |  |  |  |  |  |
| 61 | AIN43 / AIN19_L | AI19 low |  |  |  |  |  |  |
| 62 | AIN35 / AIN19_H | AI19 high |  |  |  |  |  |  |
| 63 | AIN42 / AIN18_L | AI18 low |  |  |  |  |  |  |
| 64 | AIN34 / AIN18_H | AI18 high |  |  |  |  |  |  |
| 65 | AIN41 / AIN17_L | AI17 low |  |  |  |  |  |  |
| 66 | AIN33 / AIN17_H | AI17 high |  |  |  |  |  |  |
| 67 | AIN40 / AIN16_L | AI16 low |  |  |  |  |  |  |
| 68 | AIN32 / AIN16_H | AI16 high |  |  |  |  |  |  |
| 69 | AIN31 / AIN15_L | AI15 low |  |  |  |  |  |  |
| 70 | AIN23 / AIN15_H | AI15 high |  |  |  |  |  |  |
| 71 | AIN30 / AIN14_L | AI14 low |  |  |  |  |  |  |
| 72 | AIN22 / AIN14_H | AI14 high |  |  |  |  |  |  |
| 73 | AIN29 / AIN13_L | AI13 low |  |  |  |  |  |  |
| 74 | AIN21 / AIN13_H | AI13 high |  |  |  |  |  |  |
| 75 | AIN28 / AIN12_L | AI12 low |  |  |  |  |  |  |
| 76 | AIN20 / AIN12_H | AI12 high |  |  |  |  |  |  |
| 77 | AIN27 / AIN11_L | AI11 low |  |  |  |  |  |  |
| 78 | AIN19 / AIN11_H | AI11 high |  |  |  |  |  |  |
| 79 | AIN26 / AIN10_L | AI10 low |  |  |  |  |  |  |
| 80 | AIN18 / AIN10_H | AI10 high |  |  |  |  |  |  |
| 81 | AIN25 / AIN09_L | AI09 low |  |  |  |  |  |  |
| 82 | AIN17 / AIN09_H | AI09 high |  |  |  |  |  |  |
| 83 | AIN24 / AIN08_L | AI08 low |  |  |  |  |  |  |
| 84 | AIN16 / AIN08_H | AI08 high |  |  |  |  |  |  |
| 85 | AIN15 / AIN07_L | AI07 low |  |  |  |  |  |  |
| 86 | AIN07 / AIN07_H | AI07 high |  |  |  |  |  |  |
| 87 | AIN14 / AIN06_L | AI06 low |  |  |  |  |  |  |
| 88 | AIN06 / AIN06_H | AI06 high |  |  |  |  |  |  |
| 89 | AIN13 / AIN05_L | AI05 low |  |  |  |  |  |  |
| 90 | AIN05 / AIN05_H | AI05 high |  |  |  |  |  |  |
| 91 | AIN12 / AIN04_L | AI04 low |  |  |  |  |  |  |
| 92 | AIN04 / AIN04_H | AI04 high |  |  |  |  |  |  |
| 93 | AIN11 / AIN03_L | AI03 low |  |  |  |  |  |  |
| 94 | AIN03 / AIN03_H | AI03 high |  |  |  |  |  |  |
| 95 | AIN10 / AIN02_L | AI02 low |  |  |  |  |  |  |
| 96 | AIN02 / AIN02_H | AI02 high |  |  |  |  |  |  |
| 97 | AIN09 / AIN01_L | AI01 low |  |  |  |  |  |  |
| 98 | AIN01 / AIN01_H | AI01 high |  |  |  |  |  |  |
| 99 | AIN08 / AIN00_L | AI00 low |  |  |  |  |  |  |
| 100 | AIN00 / AIN00_H | AI00 high |  |  |  |  |  |  |

### Quick Fill Guidance

- For a single-ended new DAQ input: map the high signal to AIx and tie the corresponding low/return according to the new DAQ manual.
- For differential new DAQ input: map each H/L pair directly to AI+ and AI-.
- Keep digital and analog grounds separated exactly as required by the new DAQ manual, then join only at approved reference points.

## K. USB-2637 (Sister Board) Expansion Notes

Use this section when the replacement DAQ is USB-2637 with additional AI capacity.

### Channel Assignment Strategy

- Reserve low channel numbers for the legacy HV signals (for example AI0-AI7 or AI0-AI15) so software and test docs stay easy to compare.
- Put any new measurements enabled by USB-2637 on higher channel numbers.
- Keep one fixed naming scheme in code and labels, such as `HV_CH01`, `HV_CH02`, ... regardless of physical AI index.

### Unused Input Policy (USB-2637/TB-103)

- Unused analog inputs: do not leave floating; define them with a bias to analog ground per board manual guidance.
- Unused analog outputs: leave unconnected unless a load is intentionally required; do not hard-ground outputs.
- Unused digital I/O: set explicit direction and state in software (or apply pull-up/pull-down as required).

### USB-2637 Extra Input Allocation Table

| USB-2637 AI Channel | Purpose | Signal Source | Mode (SE/Diff) | Range | Used in Production (Y/N) | Notes |
|---|---|---|---|---|---|---|
| AI0 | Legacy mapped |  |  |  |  |  |
| AI1 | Legacy mapped |  |  |  |  |  |
| AI2 | Legacy mapped |  |  |  |  |  |
| AI3 | Legacy mapped |  |  |  |  |  |
| AI4 | Legacy mapped |  |  |  |  |  |
| AI5 | Legacy mapped |  |  |  |  |  |
| AI6 | Legacy mapped |  |  |  |  |  |
| AI7 | Legacy mapped |  |  |  |  |  |
| AI8+ | Optional expansion |  |  |  |  |  |

### Validation for Sister-Board Migration

- Verify legacy channels first with USB-2637 extra channels disabled.
- Capture baseline noise/offset on mapped legacy channels.
- Enable new channels one group at a time and verify they do not disturb legacy channel readings.
- Record final channel map used by software and save with report artifacts.

## L. Long-Term Reference

For future maintenance and rebuilds, use the dedicated reference:

- docs/tb103_component_board_wiring_reference.md
