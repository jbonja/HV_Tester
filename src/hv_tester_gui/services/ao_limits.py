"""Clamp and refuse unsafe analog-output commands."""

from __future__ import annotations

from hv_tester_gui.constants import (
    AO_FULL_SCALE_V,
    AO_MIN_V,
    AO_SAFE_LIMIT_V,
    DEFAULT_CAL_HV,
)


class AoLimitError(RuntimeError):
    """The commanded analog output is outside the allowed range."""


def apply_ao_limits(volts: float, *, engineering_override: bool = False) -> float:
    """Return a DAC voltage in the 0-10 V range, or refuse it.

    Values below 0 V are clamped to 0 V. Values above 10 V are clamped
    to 10 V. After clamping, anything above the safe limit (about 25 kV
    at calHV 8333) is refused unless the engineering override is set.
    """

    try:
        value = float(volts)
    except (TypeError, ValueError) as exc:
        raise AoLimitError("AO voltage must be numeric") from exc

    if value < AO_MIN_V:
        value = AO_MIN_V
    if value > AO_FULL_SCALE_V:
        value = AO_FULL_SCALE_V

    if value > AO_SAFE_LIMIT_V and not engineering_override:
        approx_kv = AO_SAFE_LIMIT_V * DEFAULT_CAL_HV / 1000.0
        raise AoLimitError(
            f"Refusing AO command of {value:.3f} V, which is above "
            f"{AO_SAFE_LIMIT_V:.1f} V (about {approx_kv:.0f} kV at "
            f"calHV {DEFAULT_CAL_HV:.0f}). Enable the engineering AO "
            "override to command a higher setpoint."
        )
    return value
