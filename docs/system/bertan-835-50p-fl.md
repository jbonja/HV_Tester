# Bertan 835-50P-FL High-Voltage Supply

Source photographs: [photos/01_bertan_835_50p_fl_rear_panel.jpg](photos/01_bertan_835_50p_fl_rear_panel.jpg), [photos/02_bertan_db25_perfboard_adapter.jpg](photos/02_bertan_db25_perfboard_adapter.jpg).

## Nameplate

**Verified, Dec 23, 2026 photo inspection**

| Item | Marking |
|---|---|
| Manufacturer | BERTAN, Hicksville, New York, U.S.A. |
| Model | `835-50P-FL` |
| Serial | `S/N 3003` |
| Output | `+50KV .006A` (+50 kV, 6 mA, 300 W) |
| Input ratings printed on the chassis | `115V, 6.3A S/B` and `230V, 3.15A S/B` |
| Line inlet | IEC receptacle with cord installed |
| Chassis ground | `GND` stud with a blue ring terminal |
| Status lamp | Red `POWER ON` indicator |
| Visible chassis stickers | Yellow high-voltage warning triangle; red notice label whose text is not fully legible |

The rear panel prints both 115 V and 230 V input ratings. Confirm the selected line voltage and the installed cord before energizing.

Rated output current is 6 mA. The eight tank stations share this supply through the cabinet HV feed. Per-station current limits are a remaining field check.

## Chassis DB-25 I/O pinout

**Verified, Dec 23, 2026 photo inspection.** These names are printed on this chassis. Use this table for this supply.

| Pin | Printed function | Pin | Printed function |
|---:|---|---:|---|
| 1 | Vout PRGM INPUT (+) | 14 | Iout PRGM INPUT (+) |
| 2 | Vout PRGM INPUT (-) | 15 | Iout PRGM INPUT (-) |
| 3 | Vout PRGM OUTPUT | 16 | Iout PRGM OUTPUT |
| 4 | Vout MONITOR | 17 | Iout MONITOR |
| 5 | COM (Vmon & V+5) (RET) | 18 | COM (Imon RETURN) |
| 6 | +5Vdc REF OUTPUT | 19 | ANALOG COMMON |
| 7 | N.C. | 20 | N.C. |
| 8 | N.C. | 21 | N.C. |
| 9 | N.C. | 22 | N.C. |
| 10 | LOGIC COMMON | 23 | N.C. |
| 11 | ENABLE INPUT | 24 | POL STATUS POS/NEG |
| 12 | REMOTE ENABLE OUT | 25 | N.C. |
| 13 | V/I MODE OUTPUT | | |

The chassis print does not state:

- whether Vout MONITOR is 0–5 V or 0–10 V for 0–50 kV
- whether Vout PRGM INPUT is 0–5 V or 0–10 V for full scale
- ENABLE INPUT polarity
- POL STATUS sense

Those items are remaining field checks.

## Published reference

A Spellman 800-series manual covering Series 825 and 835 lists, as family specifications:

- voltage monitor 0 to 5 Vdc for 0 to maximum output
- current monitor 0 to +5 Vdc for 0 to maximum current
- a TTL enable that must be pulled low to allow HV
- 115/230 Vac input, switch selectable

Those figures are published family data. They were not measured on S/N `3003`. Measure this unit’s Vout MONITOR, program full-scale, and ENABLE INPUT polarity before using them for calibration or interlock work. Use the pin names printed on this chassis.

## Custom DB-25 perfboard adapter

**Verified, Dec 23, 2026 photo inspection**

A small custom perfboard is soldered and plugged onto the Bertan DB-25 I/O connector. Visible parts and wires:

- a three-lead component marked `852`, recorded during the inspection as a diode
- two smaller axial diodes
- a blue axial resistor
- green, red, and black hookup wires
- the adapter sits immediately beside the chassis `GND` stud and the `POWER ON` lamp

The photograph shows the adapter hardware. Exact DB-25 pin use, resistor value, and diode types remain field checks. Wire colors alone do not establish ENABLE, program, or monitor connections.

## Relationship to cabinet `Vi` / `Vo`

The cabinet PC interface has coax boots labeled `Vi` and `Vo`. Continuity from those boots to Bertan pins 1–6, 11, 17, or 19 remains a field check.
