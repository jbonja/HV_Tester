"""Run control for the voltage-curing ramp, separated from the Tk widgets.

Any new count on an active station sets a global paused flag and holds the
present voltage. The flag clears only after 10 consecutive seconds of zero
new counts across every active station. The final hold countdown freezes
while paused and resumes from the frozen elapsed time. A completed run is
evaluated as PASS or FAIL. Analog output is written to 0 V on stop, on
completion, on any error, and on close, before the device is released.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass, field
from enum import Enum
from typing import Protocol

from hv_tester_gui.constants import (
    DEFAULT_ACTIVE_STATIONS,
    DEFAULT_AO_CHANNEL,
    DEFAULT_CAL_HV,
    DEFAULT_HOLD_S,
    DEFAULT_MONITOR_CHANNEL,
    DISPLAY_ROWS,
    PAUSE_CLEAR_S,
)
from hv_tester_gui.services.ao_limits import apply_ao_limits
from hv_tester_gui.services.clocks import Clock, SystemClock
from hv_tester_gui.services.results_file import RunRecord


class Phase(Enum):
    IDLE = "idle"
    RUNNING = "running"
    HOLDING = "holding"
    COMPLETE = "complete"
    STOPPED = "stopped"
    ERROR = "error"


class DaqPort(Protocol):
    ai_channel_count: int

    def read_analog(self, channel: int) -> float:
        """Return one analog input sample in volts."""

    def write_analog(
        self,
        channel: int,
        volts: float,
        arm_output: bool = False,
        *,
        engineering_override: bool | None = None,
    ) -> None:
        """Write one analog output. Implementations enforce the AO limit."""

    def zero_analog_outputs(self) -> None:
        """Drive every analog output to 0 V. This does not require arming."""

    def release(self) -> None:
        """Release the device. Call only after the outputs are at 0 V."""


@dataclass
class RunParams:
    cal_hv: float = DEFAULT_CAL_HV
    period_s: int = 600
    q_period_s: int = 10
    q_thresh: float = 2.5
    up_thresh: float = 3.5
    pulse_width_ms: float = 2.5
    volt_incr: float = 500.0
    rate_incr: float = 100.0
    start_voltage: float = 0.0
    end_voltage: float = 0.0
    active_stations: int = DEFAULT_ACTIVE_STATIONS
    monitor_channel: int = DEFAULT_MONITOR_CHANNEL
    ao_channel: int = DEFAULT_AO_CHANNEL
    hold_s: float = DEFAULT_HOLD_S
    pulse_detector: str = "legacy"
    output_armed: bool = False
    engineering_override: bool = False
    part_number: str = ""
    block_number: str = ""
    quantity_tested: str = ""
    plate_id: str = ""
    id_strings: list[str] = field(default_factory=lambda: [""] * DISPLAY_ROWS)


@dataclass(frozen=True)
class RunView:
    phase: Phase
    counts: tuple[int, ...]
    counts_per_min: tuple[float, ...]
    present_voltage_hv: float
    setpoint_hv: float
    destination_hv: float
    hold_remaining_s: float
    sample_rate: float
    quiet_now: bool
    quiet_time_s: float
    q_period_s: int
    active_stations: int
    monitor_channel: int
    stations_scanned: int
    last_error: str | None
    paused: bool
    pause_clear_s: float
    result: str | None


def format_hms(seconds: float) -> str:
    total = max(0, int(float(seconds) + 0.999999))
    hours, rem = divmod(total, 3600)
    minutes, secs = divmod(rem, 60)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}"


class RunController:
    def __init__(self, daq: DaqPort, clock: Clock | None = None) -> None:
        self._daq = daq
        self._clock: Clock = clock or SystemClock()
        self._lock = threading.RLock()
        self.params = RunParams()
        self.phase = Phase.IDLE
        self.frozen_record: RunRecord | None = None
        self.last_error: str | None = None
        self.counts = [0] * DISPLAY_ROWS
        self.counts_per_min = [0.0] * DISPLAY_ROWS
        self.paused = False
        self.result: str | None = None
        self._sample_count = 0
        self._sample_rate = 60.0
        self._zero_count_since = 0.0
        self._high_counts = [0.0] * DISPLAY_ROWS
        self._pulse_armed = [False] * DISPLAY_ROWS
        self._pulse_area = [0.0] * DISPLAY_ROWS
        self._pulse_refractory_until = [0.0] * DISPLAY_ROWS
        self._pulse_last_sample_t = [0.0] * DISPLAY_ROWS
        self._min_area_vs = 0.00035
        self._down_ratio = 0.6
        self._refractory_s = 0.0002
        self._pres_v_lv = 0.0
        self._dest_v_lv = 0.0
        self._end_v_lv = 0.0
        self._volt_incr_lv = 0.0
        self._rate_incr_lv = 0.0
        self._period_min = 10.0
        self._q_period_s = 10
        self._monitor_lv = 0.0
        self._hold_elapsed_s = 0.0
        self._hold_running_since: float | None = None
        self._stop_flag = False
        self._shut_down = False
        self.stations_scanned = 0

    def configure(self, params: RunParams) -> None:
        if params.cal_hv <= 0:
            raise RuntimeError("Calibrate HV must be positive")
        if params.hold_s < 0:
            raise RuntimeError("Hold duration must be >= 0")
        if params.active_stations < 1:
            raise RuntimeError("Active stations must be >= 1")
        if params.pulse_detector not in ("legacy", "hysteresis_area"):
            raise RuntimeError("Pulse detector must be Legacy or Hysteresis + Area")
        with self._lock:
            self.params = params
            self._sync_levels_unlocked()
            self._init_detector_unlocked()

    def set_identity(
        self,
        *,
        id_strings: list[str],
        plate_id: str,
        part_number: str,
        block_number: str,
        quantity_tested: str,
    ) -> None:
        with self._lock:
            self.params.id_strings = list(id_strings)
            self.params.plate_id = plate_id
            self.params.part_number = part_number
            self.params.block_number = block_number
            self.params.quantity_tested = quantity_tested

    def start(self) -> None:
        """Write 0 V first, then the starting setpoint if the output is armed."""

        with self._lock:
            if self._shut_down:
                raise RuntimeError("Run controller is shut down")
            self._reset_runtime_unlocked()
            self.last_error = None
            self._stop_flag = False
            self.frozen_record = None
            try:
                self._zero_unlocked()
                self._check_monitor_unlocked()
                if self.params.output_armed:
                    start_lv = max(self.params.start_voltage / self.params.cal_hv, 0.0)
                    if start_lv > 0.0:
                        self._write_setpoint_unlocked(start_lv)
                self._pres_v_lv = max(self.params.start_voltage / self.params.cal_hv, 0.0)
                self._dest_v_lv = self._pres_v_lv
                if self._end_v_lv > 0.0 and self._pres_v_lv >= self._end_v_lv:
                    self.phase = Phase.HOLDING
                    self._begin_hold_unlocked()
                else:
                    self.phase = Phase.RUNNING
            except Exception as exc:
                self._fail_unlocked(exc)
                raise

    def step(self) -> None:
        with self._lock:
            try:
                if self._shut_down or self._stop_flag or self.phase not in (Phase.RUNNING, Phase.HOLDING):
                    return
                self._step_unlocked()
            except Exception as exc:
                self._fail_unlocked(exc)
                raise

    def stop(self) -> RunRecord:
        """Freeze the real ending voltage and counts, then return the output to 0 V."""

        with self._lock:
            if self.phase != Phase.COMPLETE:
                self.result = "FAIL"
            if self.frozen_record is None:
                self._freeze_unlocked()
            self._zero_unlocked()
            self._stop_flag = True
            if self.phase != Phase.COMPLETE:
                self.phase = Phase.STOPPED
            assert self.frozen_record is not None
            return self.frozen_record

    def close(self) -> None:
        self.shutdown()

    def shutdown(self) -> None:
        """Zero the analog outputs, then release the device. Safe to call twice."""

        with self._lock:
            if self._shut_down:
                return
            if self.phase in (Phase.RUNNING, Phase.HOLDING) and self.frozen_record is None:
                self.result = "FAIL"
                self._freeze_unlocked()
            try:
                self._zero_unlocked()
            except Exception:
                pass
            self._stop_flag = True
            self._shut_down = True
            if self.phase in (Phase.RUNNING, Phase.HOLDING):
                self.phase = Phase.STOPPED
            try:
                self._daq.release()
            except Exception:
                pass

    def fail_safe(self, exc: BaseException | None = None) -> None:
        with self._lock:
            self._fail_unlocked(exc)

    def capture(self) -> RunRecord:
        """Return the finished record, or a live snapshot that does not end the run."""

        with self._lock:
            if self.phase not in (Phase.RUNNING, Phase.HOLDING) and self.frozen_record is not None:
                return self.frozen_record
            return self._build_record_unlocked()

    def view(self) -> RunView:
        with self._lock:
            zero_count_s = self._zero_count_elapsed_unlocked()
            return RunView(
                phase=self.phase,
                counts=tuple(self.counts),
                counts_per_min=tuple(self.counts_per_min),
                present_voltage_hv=self._monitor_lv * self.params.cal_hv,
                setpoint_hv=self._pres_v_lv * self.params.cal_hv,
                destination_hv=self._dest_v_lv * self.params.cal_hv,
                hold_remaining_s=self._hold_remaining_unlocked(),
                sample_rate=self._sample_rate,
                quiet_now=not self.paused,
                quiet_time_s=zero_count_s,
                q_period_s=int(PAUSE_CLEAR_S),
                active_stations=self.params.active_stations,
                monitor_channel=self.params.monitor_channel,
                stations_scanned=self.stations_scanned,
                last_error=self.last_error,
                paused=self.paused,
                pause_clear_s=PAUSE_CLEAR_S,
                result=self.result,
            )

    @property
    def hold_remaining_s(self) -> float:
        with self._lock:
            return self._hold_remaining_unlocked()

    def consume_sample_count(self) -> int:
        with self._lock:
            count = self._sample_count
            self._sample_count = 0
            return count

    def note_sample_window(self, count: int, window_s: float = 1.0) -> None:
        if window_s <= 0 or count <= 0:
            return
        with self._lock:
            self._sample_rate = max((count * 60.0) / DISPLAY_ROWS / window_s, 1.0)

    def _fail_unlocked(self, exc: BaseException | None) -> None:
        if exc is not None:
            self.last_error = str(exc) or exc.__class__.__name__
        if self.phase != Phase.COMPLETE:
            self.result = "FAIL"
        if self.frozen_record is None:
            try:
                self._freeze_unlocked()
            except Exception:
                pass
        try:
            self._zero_unlocked()
        except Exception:
            pass
        self._stop_flag = True
        if self.phase != Phase.COMPLETE:
            self.phase = Phase.ERROR

    def _zero_unlocked(self) -> None:
        self._daq.zero_analog_outputs()
        self._pres_v_lv = 0.0
        self._dest_v_lv = 0.0

    def _write_setpoint_unlocked(self, volts: float) -> None:
        limited = apply_ao_limits(volts, engineering_override=self.params.engineering_override)
        self._daq.write_analog(
            int(self.params.ao_channel),
            limited,
            True,
            engineering_override=self.params.engineering_override,
        )

    def _check_monitor_unlocked(self) -> None:
        channel = int(self.params.monitor_channel)
        count = int(self._daq.ai_channel_count)
        if channel < 0 or channel >= count:
            raise RuntimeError(
                f"Monitor channel AI{channel} is not on this board (AI0-AI{count - 1})."
            )

    def _stations_to_scan_unlocked(self) -> int:
        requested = max(0, int(self.params.active_stations))
        available = max(0, int(self._daq.ai_channel_count))
        return min(requested, available, DISPLAY_ROWS)

    def _sync_levels_unlocked(self) -> None:
        cal = self.params.cal_hv
        self._end_v_lv = max(self.params.end_voltage / cal, 0.0)
        self._volt_incr_lv = self.params.volt_incr / cal
        self._rate_incr_lv = self.params.rate_incr / cal
        self._period_min = max(self.params.period_s / 60.0, 1e-6)
        self._q_period_s = max(int(self.params.q_period_s), 1)

    def _init_detector_unlocked(self) -> None:
        now = self._clock.monotonic()
        self._high_counts = [0.0] * DISPLAY_ROWS
        self._pulse_armed = [False] * DISPLAY_ROWS
        self._pulse_area = [0.0] * DISPLAY_ROWS
        self._pulse_refractory_until = [0.0] * DISPLAY_ROWS
        self._pulse_last_sample_t = [now] * DISPLAY_ROWS
        width_s = max(self.params.pulse_width_ms / 1000.0, 0.0)
        span = max(self.params.up_thresh * (1.0 - self._down_ratio), 0.0)
        self._min_area_vs = max(width_s * span * 0.8, 0.00035)

    def _reset_runtime_unlocked(self) -> None:
        self._sync_levels_unlocked()
        self._init_detector_unlocked()
        self.counts = [0] * DISPLAY_ROWS
        self.counts_per_min = [0.0] * DISPLAY_ROWS
        self.paused = False
        self.result = None
        self._sample_count = 0
        self._sample_rate = 60.0
        self._zero_count_since = self._clock.monotonic()
        self._monitor_lv = 0.0
        self._hold_elapsed_s = 0.0
        self._hold_running_since = None
        self.stations_scanned = 0

    def _begin_hold_unlocked(self) -> None:
        self._hold_elapsed_s = 0.0
        if self.paused:
            self._hold_running_since = None
        else:
            self._hold_running_since = self._clock.monotonic()

    def _freeze_hold_clock_unlocked(self, now: float) -> None:
        if self._hold_running_since is None:
            return
        self._hold_elapsed_s += max(0.0, now - self._hold_running_since)
        self._hold_running_since = None

    def _resume_hold_clock_unlocked(self, now: float) -> None:
        if self.phase == Phase.HOLDING and self._hold_running_since is None:
            self._hold_running_since = now

    def _zero_count_elapsed_unlocked(self) -> float:
        return max(0.0, self._clock.monotonic() - self._zero_count_since)

    def _hold_remaining_unlocked(self) -> float:
        if self.phase != Phase.HOLDING:
            return 0.0
        return max(0.0, self.params.hold_s - self._hold_elapsed_unlocked())

    def _hold_elapsed_unlocked(self) -> float:
        elapsed = self._hold_elapsed_s
        if (
            self.phase == Phase.HOLDING
            and not self.paused
            and self._hold_running_since is not None
        ):
            elapsed += max(0.0, self._clock.monotonic() - self._hold_running_since)
        return elapsed

    def _pause_unlocked(self) -> None:
        now = self._clock.monotonic()
        if self.phase == Phase.HOLDING:
            self._freeze_hold_clock_unlocked(now)
        self.paused = True
        self._zero_count_since = now

    def _clear_pause_if_due_unlocked(self) -> bool:
        """Return True when the hard 10 s zero-count timer has elapsed."""

        now = self._clock.monotonic()
        if (now - self._zero_count_since) < PAUSE_CLEAR_S:
            return False
        if self.paused:
            self.paused = False
            self._resume_hold_clock_unlocked(now)
        return True

    def _step_unlocked(self) -> None:
        sample_rate = max(self._sample_rate, 1.0)
        pulse_width_counts = max((self.params.pulse_width_ms / 1000.0) * (sample_rate / 60.0), 0.0)
        self._check_monitor_unlocked()
        stations = self._stations_to_scan_unlocked()
        self.stations_scanned = stations
        monitor_channel = int(self.params.monitor_channel)
        counts_before = list(self.counts)

        for idx in range(stations):
            sample = float(self._daq.read_analog(idx))
            self._sample_count += 1
            self._observe_sample(idx, sample, sample_rate, pulse_width_counts)

        new_count = any(self.counts[idx] > counts_before[idx] for idx in range(stations))
        if new_count:
            self._pause_unlocked()
            clear_due = False
        else:
            clear_due = self._clear_pause_if_due_unlocked()

        self._monitor_lv = float(self._daq.read_analog(monitor_channel))

        if self.phase == Phase.HOLDING:
            elapsed = self._hold_elapsed_unlocked()
            if not self.paused and elapsed >= self.params.hold_s:
                self._finish_hold_unlocked(elapsed)
                return
            output_v: float | None = self._pres_v_lv
        else:
            output_v = self._advance_ramp_unlocked(clear_due, sample_rate)
            reached = self._end_v_lv > 0.0 and self._pres_v_lv >= self._end_v_lv
            if reached:
                self.phase = Phase.HOLDING
                self._begin_hold_unlocked()
                output_v = self._pres_v_lv
                if self.params.hold_s <= 0.0:
                    self._finish_hold_unlocked(0.0)
                    return

        if output_v is not None and self.params.output_armed:
            self._write_setpoint_unlocked(output_v)

    def _evaluate_result_unlocked(self, hold_duration_s: float) -> str:
        achieved_hv = self._pres_v_lv * self.params.cal_hv
        reached_max = self.params.end_voltage > 0.0 and achieved_hv + 1e-6 >= self.params.end_voltage
        hold_complete = hold_duration_s + 1e-9 >= self.params.hold_s
        if reached_max and hold_complete and not self.paused:
            return "PASS"
        return "FAIL"

    def _finish_hold_unlocked(self, elapsed: float) -> None:
        self.result = self._evaluate_result_unlocked(elapsed)
        self._freeze_unlocked(hold_duration_s=elapsed)
        self._zero_unlocked()
        self.phase = Phase.COMPLETE
        self._stop_flag = True

    def _observe_sample(
        self,
        idx: int,
        sample: float,
        sample_rate: float,
        pulse_width_counts: float,
    ) -> None:
        """Update one station count and the displayed counts-per-minute rate."""

        decay = max((self._period_min - 1.0 / sample_rate) / self._period_min, 0.0)
        self.counts_per_min[idx] = decay * self.counts_per_min[idx]

        if sample >= self.params.up_thresh:
            self._high_counts[idx] += 1.0

        if (
            sample < self.params.up_thresh
            and self._high_counts[idx] > pulse_width_counts
            and self.params.pulse_detector != "hysteresis_area"
        ):
            self.counts[idx] += 1
            self.counts_per_min[idx] += 1.0 / self._period_min

        if sample < self.params.up_thresh:
            self._high_counts[idx] = 0.0

        if self.params.pulse_detector == "hysteresis_area":
            self._observe_hysteresis(idx, sample)

    def _observe_hysteresis(self, idx: int, sample: float) -> None:
        now = self._clock.monotonic()
        dt = max(now - self._pulse_last_sample_t[idx], 0.0)
        self._pulse_last_sample_t[idx] = now
        down_threshold = self._down_ratio * self.params.up_thresh

        if now < self._pulse_refractory_until[idx]:
            return
        if not self._pulse_armed[idx] and sample >= self.params.up_thresh:
            self._pulse_armed[idx] = True
            self._pulse_area[idx] = 0.0
            return
        if not self._pulse_armed[idx]:
            return
        if sample >= down_threshold:
            self._pulse_area[idx] += sample * dt
        if sample < down_threshold:
            if self._pulse_area[idx] >= self._min_area_vs:
                self.counts[idx] += 1
                self.counts_per_min[idx] += 1.0 / self._period_min
                self._pulse_refractory_until[idx] = now + self._refractory_s
            self._pulse_armed[idx] = False
            self._pulse_area[idx] = 0.0

    def _advance_ramp_unlocked(self, clear_due: bool, sample_rate: float) -> float | None:
        if self.paused:
            return None

        output_v: float | None = None
        if self._dest_v_lv > self._pres_v_lv:
            step = (self._rate_incr_lv / sample_rate) * 60.0
            next_v = self._pres_v_lv + max(step, 0.0)
            if self._end_v_lv > 0.0:
                self._pres_v_lv = min(next_v, self._end_v_lv)
            else:
                self._pres_v_lv = max(next_v, 0.0)
            self._dest_v_lv = max(self._dest_v_lv, self._pres_v_lv)
            output_v = self._pres_v_lv
        elif clear_due:
            if self._end_v_lv > 0.0:
                self._dest_v_lv = min(self._dest_v_lv + self._volt_incr_lv, self._end_v_lv)
            else:
                self._dest_v_lv = max(self._dest_v_lv + self._volt_incr_lv, 0.0)
            self._zero_count_since = self._clock.monotonic()
        return output_v

    def _build_record_unlocked(self, hold_duration_s: float | None = None) -> RunRecord:
        if hold_duration_s is None:
            hold_duration_s = self._hold_elapsed_unlocked() if self.phase == Phase.HOLDING else 0.0
        ids = (list(self.params.id_strings) + [""] * DISPLAY_ROWS)[:DISPLAY_ROWS]
        counts = (list(self.counts) + [0] * DISPLAY_ROWS)[:DISPLAY_ROWS]
        return RunRecord(
            low_threshold=self.params.pulse_width_ms,
            up_threshold=self.params.up_thresh,
            period_s=int(self.params.period_s),
            q_period_s=int(self.params.q_period_s),
            volt_incr=self.params.volt_incr,
            rate_incr=self.params.rate_incr,
            q_thresh=self.params.q_thresh,
            start_voltage=self.params.start_voltage,
            end_voltage=self.params.end_voltage,
            achieved_voltage=self._pres_v_lv * self.params.cal_hv,
            cal_hv=self.params.cal_hv,
            hold_minutes=self.params.hold_s / 60.0,
            hold_duration_s=hold_duration_s,
            plate_id=self.params.plate_id,
            part_number=self.params.part_number,
            block_number=self.params.block_number,
            quantity_tested=self.params.quantity_tested,
            counts=[int(value) for value in counts],
            id_strings=ids,
            result=self.result or "",
        )

    def _freeze_unlocked(self, hold_duration_s: float | None = None) -> RunRecord:
        self.frozen_record = self._build_record_unlocked(hold_duration_s)
        return self.frozen_record
