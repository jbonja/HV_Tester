# Tank, Interlocks, and Bath Fluid

## Dielectric bath

**Verified, Dec 23, 2026 photo inspection** from `14_fluorinert_fc40_label.jpg`

The curing tank uses **3M Fluorinert FC-40** Electronic Liquid.

| Label field | Value |
|---|---|
| Product | 3M Fluorinert FC-40 Electronic Liquid |
| Catalog | `98-0212-4914-3` |
| Additional label number | `7100139567` |
| Net contents | 44 lb / 20 kg |
| Date mark | `07/19` |
| Lot | `LOT 20067` |
| Unit | `Unit 0100` |

**Published reference** (3M FC-40 typical data, 25 °C, not a lot certificate): dielectric strength 46 kV across a 0.1 inch gap, dielectric constant 1.9 at 1 kHz, volume resistivity 4.0 × 10^15 ohm·cm. Use the lot certificate for any specification decision.

A controlled-copy process sheet is posted on the tank wall (`OH-700-01-B`, dated 20-Apr-07). The December 23 photograph of that sheet is not used here as a verified procedure.

## Tank bulkhead cables

**Verified, Dec 23, 2026 photo inspection** from `13_tank_bulkhead_coax_cables.jpg`

The tank wall has cord-grip bulkhead pass-throughs. Photograph 13 shows **twelve** grips in three rows of four:

- **eleven** black cables, several marked **Alpha Wire P/N 9008A RG8A/U**
- **one** gray cable, recorded during the visit as the interlock/LED cable

A cable-to-station map remains a field check.

## Lid interlock

**Verified, Dec 23, 2026 photo inspection** from `12_tank_lid_interlock_microswitch.jpg`

A mechanical microswitch is mounted on the perforated tank enclosure lid/divider. The visit recorded a hooded LED indicator on top of the cage, paired with this switch. The photograph shows the switch, its actuator, and a gray cable with white, green, and red/orange conductors.

The photograph does not show whether the switch is wired normally open or normally closed, or whether it drops Bertan ENABLE INPUT, the LM311 board, or both.

## LM311N indicator board

**Verified, Dec 23, 2026 photo inspection** from `11_lm311n_interlock_led_board.jpg`

A small perfboard enclosure at the bottom of the cabinet contains:

- an **LM311N** voltage comparator; the inspection recorded date code `9237`
- masking-tape terminal labels: **`HV INPUT`**, **`LED OUTPUT`**, **`GND`**, **`+5Vdc`**

The board is consistent with an HV-present or interlock indicator. The photographs do not show the trip threshold, the LED destination, or the connection to the tank microswitch. Those connections are remaining field checks.

## Interlock checks before HV operation

With the supply off and discharged:

1. Confirm the lid switch changes state when the lid or divider is opened and closed.
2. Trace the gray cable from the tank to the LM311 board and to the Bertan ENABLE INPUT, if that is the as-built path.
3. Confirm the cage LED follows the intended safe/unsafe state.
4. Confirm the Bertan output stays off when the interlock is open.

Do not treat the December 23 photographs as proof that the interlock currently inhibits HV.
