# HV Curing Tank System Documentation

This folder records the physical hardware of the Incom HV curing tank and its interface cabinet. It is the system reference for the tester GUI, the MCC USB DAQ, and the high-voltage plant.

`docs/system/` did not exist in the repository before the December 23, 2026 site visit. These notes are the first system hardware record. Existing files under `docs/` remain the software, legacy-migration, and bench-worksheet references.

## How to read these notes

Every hardware statement is tagged by evidence class:

| Tag | Meaning |
|---|---|
| **Verified, Dec 23, 2026 photo inspection** | Read from a site-visit photograph of a nameplate, marking, label, or visible connection. |
| **Confirmed by legacy SME, Dec 23, 2026** | Operating process confirmed with the legacy subject-matter expert on that date. |
| **Published reference** | Taken from a manufacturer datasheet or a later series manual. Useful context. Not a measurement on this unit. |
| **Software default** | A value the current application uses. Independent of whether the plant wiring has been traced. |
| **Remaining field check** | Continuity, calibration, or a connection that the photographs do not establish. |

Do not treat a candidate divider calculation as a confirmed schematic. The photographs show parts and some visible leads. They do not prove every series or parallel connection.

## Documents

| File | Contents |
|---|---|
| [system-overview.md](system-overview.md) | Plant layout, software channel map, and how the cabinet, tank, and supply relate. |
| [operating-process.md](operating-process.md) | SME-confirmed dual-role curing and count-monitor process, plus the implemented pause, hold-freeze, and pass/fail rules. |
| [controller-audit.md](controller-audit.md) | Dated pre-fix comparison of the quiet-threshold controller with the SME process. |
| [bertan-835-50p-fl.md](bertan-835-50p-fl.md) | Bertan `835-50P-FL` nameplate, chassis DB-25 pinout, and the custom I/O adapter. |
| [interface-cabinet.md](interface-cabinet.md) | Yellow G10 shelves, station blocks, HV resistor chains, PC interface, and the Shelf 1 auxiliary block. |
| [tank-and-safety.md](tank-and-safety.md) | Tank bulkhead cables, lid interlock, LM311 indicator board, and Fluorinert FC-40. |
| [divider-candidates.md](divider-candidates.md) | Marked resistor values and candidate divider arithmetic, with the connections that remain unverified. |
| [inspection-2026-12-23.md](inspection-2026-12-23.md) | Photo log of the site visit. |
| [open-field-checks.md](open-field-checks.md) | Continuity, calibration, and maintenance items still required before treating the plant map as complete. |

Inspection photographs are stored in [photos/](photos/).

## Related repository documents

- [../../README.md](../../README.md) — application defaults, including Calibrate HV **8333**, 8 stations on AI0–AI7, and the HV monitor on AI8.
- [../user_manual.md](../user_manual.md) — operator workflow and the same software defaults.
- [../tb103_component_board_wiring_reference.md](../tb103_component_board_wiring_reference.md) — proposed TB-103 migration wiring. This is a migration worksheet, not a description of the cabinet inspected on December 23, 2026.
- [../new_board_setup_worksheet.md](../new_board_setup_worksheet.md) — bench traveler for a replacement interface board.
- [../../DEPLOYMENT_TEST_PLAN.md](../../DEPLOYMENT_TEST_PLAN.md) — de-energized AO bench checks with the HV supply disconnected.

## Safety

The Bertan supply is rated **+50 kV**. Cabinet shelves, tank bulkhead cables, and station blocks carry high voltage when the supply is enabled. Continuity and calibration work belongs with the supply off, discharged, and locked out, and only by a qualified person. The loose ring-terminal wire under Shelf 1 is an open maintenance item; see [open-field-checks.md](open-field-checks.md).
