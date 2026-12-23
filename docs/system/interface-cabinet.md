# Interface Cabinet

The interface cabinet holds the yellow G10/FR4 shelves, the station sense networks, the Bertan supply, and the rear PC interface.

## Shelves and stations

**Verified, Dec 23, 2026 photo inspection**

- Shelves are yellow G10/FR4.
- Photograph `10_shelf_numbering_1r_2.jpg` shows the bottom rail marked `1R` and the shelf above marked `2` on masking tape.
- Photograph `07_shelf_hv_topology_two_stations.jpg` shows one shelf with two stations that share a central HV feed.
- Each photographed station uses a chain of blue high-voltage resistors separated by metal corona balls, then a front 4-position barrier terminal block.
- Translucent white HV leads leave the chains toward the tank bulkhead and land on corona balls along the chains.

The December 23 visit recorded four shelves, numbered 1 through 4, and eight stations. Shelf labels `3` and `4` are not in the attached photo set.

Station-to-DAQ numbering (which physical station is AI0, and so on) is a remaining field check.

## HV resistor chain

**Verified, Dec 23, 2026 photo inspection**

Photograph `04_hv_resistor_cgh5_499m_corona_ball.jpg` shows a blue axial resistor marked:

- `CGH-5`
- `499M 1%` (499 MΩ ±1%)
- date code `9949` (late 1999)

The same blue CGH-5 bodies appear throughout the shelf chains. Photograph 07 shows four blue resistors on each of the two station chains on that shelf. The lower left of photograph 04 also shows a station-block resistor marked `RN65D 2322F`.

**Confirmed by legacy SME, Dec 23, 2026.** These per-station `CGH-5 499M 1%` chains are the ballast paths that let the shared Bertan supply pass controlled current through each DUT during curing and conditioning. The photographs show the chains and the shared shelf feed. Continuity still has to confirm the exact series path and tank-lead tap.

**Published reference** for IRC/TT Electronics CGH-5: 5 W at 70 °C, 20 kV continuous working voltage, resistance range 300 kΩ to 2000 MΩ. Those ratings are datasheet values, not measurements on these parts. The marked 499 MΩ ±1% value is inside that published range.

If four 499 MΩ resistors were placed in series across 50 kV, each resistor would see 12.5 kV and about 0.31 W. That arithmetic is a rating check only. Continuity has not confirmed that each chain is four resistors in series from the HV feed to the station block, or where the tank lead taps the chain.

## Station barrier block, back side

**Verified, Dec 23, 2026 photo inspection** from `05_station_block_back_rn65d_2322f.jpg`

Visible on the back of a station 4-position barrier block:

- precision resistor marked `RN65D 2322F` (23.2 kΩ, ±1% F tolerance)
- a smaller axial resistor whose color bands were not decoded from the photograph
- a dipped ceramic capacitor whose value was not readable
- a lead from the blue CGH-5 chain and a translucent HV lead at the block

The photograph shows these parts at the block. It does not prove that the RN65D is the bottom leg of a divider from the CGH-5 chain to ground, or how the small resistor and capacitor are wired.

## Station barrier block, front side

**Verified, Dec 23, 2026 photo inspection** from `06_station_block_front_mov_cap_coax.jpg`

Visible on the front of a station block:

- a red disc; the inspection recorded the marking `9927`
- a yellow dipped capacitor
- a shielded black coax leaving the block toward the DAQ harness
- the coax shield and center conductor landed on the block

The red disc is consistent with a varistor/MOV or a ceramic disc capacitor. The `9927` marking is faint in the attached photograph. Part type and value remain field checks.

## Shelf 1 auxiliary block

**Verified, Dec 23, 2026 photo inspection** from `08_shelf1_right_block_2_5m_1_5ke_tvs.jpg` and `10_shelf_numbering_1r_2.jpg`

Shelf 1, the bottom shelf, has a third barrier block on the far right, separate from the two station blocks. That block carries:

- a resistor marked `2.5M` (2.5 MΩ)
- a device marked `1.5KE`, consistent with a 1.5KE-series TVS; the standoff-voltage suffix is not fully legible
- the `2.5M` resistor and the `1.5KE` device sit in parallel across the same pair of terminals
- a gray shielded cable landed on the block
- a hex standoff that may be a local ground or mounting point

The function of this auxiliary block (HV monitor divider, spare sense, or another circuit) is a remaining field check. Do not assign it to AI8 or to `Vo` until continuity is measured.

## Loose ground wire under Shelf 1

**Verified, Dec 23, 2026 photo inspection** from `09_shelf1_loose_ground_ring_terminal.jpg`

Under the right side of Shelf 1, a black wire with a blue ring terminal hangs **unconnected**. This is an inspection observation and a maintenance check. Identify the intended landing point and restore or deliberately isolate the wire before high-voltage operation. See [open-field-checks.md](open-field-checks.md).

## Rear PC interface

**Verified, Dec 23, 2026 photo inspection** from `03_cabinet_back_pc_interface_vi_vo_dsub.jpg`

The cabinet rear panel carries:

- a multi-pin D-sub station harness connector
- a chassis ground stud
- two coaxial BNC cables
- an IEC AC power inlet

The December 23 inspection recorded the upper boot as **`Vi`** and the lower boot as **`Vo`**. The attached photograph is heavily dusted. An enhanced crop of the boots is consistent with those two labels. Pin-to-station continuity on the D-sub, and the voltages on `Vi` and `Vo`, remain field checks.

## LM311 indicator board

The LM311N board at the bottom of the cabinet is described in [tank-and-safety.md](tank-and-safety.md).
