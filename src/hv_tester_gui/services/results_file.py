"""Legacy .dat results, including the fields the old Save path dropped."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from hv_tester_gui.constants import DEFAULT_CAL_HV, DEFAULT_HOLD_MINUTES, DISPLAY_ROWS


def _token(value: str, fallback: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9]+", "", (value or "").strip())
    return cleaned or fallback


@dataclass
class RunRecord:
    """One saved run. `end_voltage` is the commanded ending HV, never the cleared screen value."""

    low_threshold: float = 2.5
    up_threshold: float = 3.5
    period_s: int = 600
    q_period_s: int = 10
    volt_incr: float = 500.0
    rate_incr: float = 100.0
    q_thresh: float = 2.5
    start_voltage: float = 0.0
    end_voltage: float = 0.0
    achieved_voltage: float = 0.0
    cal_hv: float = DEFAULT_CAL_HV
    hold_minutes: float = DEFAULT_HOLD_MINUTES
    hold_duration_s: float = 0.0
    plate_id: str = ""
    part_number: str = ""
    block_number: str = ""
    quantity_tested: str = ""
    counts: list[int] = field(default_factory=lambda: [0] * DISPLAY_ROWS)
    id_strings: list[str] = field(default_factory=lambda: [""] * DISPLAY_ROWS)
    result: str = ""

    def suggested_filename(self, when: datetime | None = None) -> str:
        """Work-instruction name: PartNumber-BlockNumber-QuantityTested-Date."""

        moment = when or datetime.now()
        part = _token(self.part_number or self.plate_id, "Part")
        block = _token(self.block_number, "Block")
        quantity = _token(self.quantity_tested, "0")
        return f"{part}-{block}-{quantity}-{moment.strftime('%Y%m%d')}.dat"

    def render(self) -> str:
        counts = (list(self.counts) + [0] * DISPLAY_ROWS)[:DISPLAY_ROWS]
        ids = (list(self.id_strings) + [""] * DISPLAY_ROWS)[:DISPLAY_ROWS]
        lines = [
            "DO_NOT_CHANGE_ORDER_OF_VARIABLES",
            f"m_lowThreshold {self.low_threshold:.4f}",
            f"m_upThreshold {self.up_threshold:.4f}",
            f"m_period {int(self.period_s):d}",
            f"m_qPeriod {int(self.q_period_s):d}",
            f"m_voltIncr {self.volt_incr:.4f}",
            f"m_rateIncr {self.rate_incr:.4f}",
            f"m_qThresh {self.q_thresh:.4f}",
            f"m_startVoltage {self.start_voltage:.4f}",
            f"m_endVoltage {self.end_voltage:.4f}",
            f"m_calHV {self.cal_hv:.4f}",
            f"m_achievedVoltage {self.achieved_voltage:.4f}",
            f"m_holdMinutes {self.hold_minutes:.4f}",
            f"m_holdDuration {self.hold_duration_s:.4f}",
            f"m_result {self.result}",
            f"m_partNumber {self.part_number}",
            f"m_blockNumber {self.block_number}",
            f"m_quantityTested {self.quantity_tested}",
            f"PLATE ID: {self.plate_id}",
            "CH \tCOUNTS\tID STRING",
        ]
        lines.extend(f"{idx + 1}\t{int(counts[idx])}\t{ids[idx]}" for idx in range(DISPLAY_ROWS))
        return "\n".join(lines) + "\n"

    def write(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(self.render(), encoding="ascii", errors="ignore")

    def with_identity(
        self,
        *,
        id_strings: list[str] | None = None,
        plate_id: str | None = None,
        part_number: str | None = None,
        block_number: str | None = None,
        quantity_tested: str | None = None,
    ) -> "RunRecord":
        return RunRecord(
            low_threshold=self.low_threshold,
            up_threshold=self.up_threshold,
            period_s=self.period_s,
            q_period_s=self.q_period_s,
            volt_incr=self.volt_incr,
            rate_incr=self.rate_incr,
            q_thresh=self.q_thresh,
            start_voltage=self.start_voltage,
            end_voltage=self.end_voltage,
            achieved_voltage=self.achieved_voltage,
            cal_hv=self.cal_hv,
            hold_minutes=self.hold_minutes,
            hold_duration_s=self.hold_duration_s,
            result=self.result,
            plate_id=self.plate_id if plate_id is None else plate_id,
            part_number=self.part_number if part_number is None else part_number,
            block_number=self.block_number if block_number is None else block_number,
            quantity_tested=self.quantity_tested if quantity_tested is None else quantity_tested,
            counts=list(self.counts),
            id_strings=list(self.id_strings if id_strings is None else id_strings),
        )


def default_dat_text() -> str:
    """Settings file created from the factory defaults, including calHV 8333."""

    return RunRecord().render()
