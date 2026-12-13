"""In-memory DAQ used by tests and by anyone running without hardware.

It has the USB-2627 channel counts: 16 single-ended inputs and 2 outputs.
Reads of channels that are not on the board raise, and every analog write
is recorded so tests can see that the output returned to 0 V.
"""

from __future__ import annotations

from hv_tester_gui.constants import DEFAULT_AI_CHANNELS, DEFAULT_AO_CHANNELS
from hv_tester_gui.services.ao_limits import apply_ao_limits


class FakeDaq:
    def __init__(
        self,
        ai_channels: int = DEFAULT_AI_CHANNELS,
        ao_channels: int = DEFAULT_AO_CHANNELS,
    ) -> None:
        if ai_channels < 1:
            raise ValueError("ai_channels must be positive")
        if ao_channels < 1:
            raise ValueError("ao_channels must be positive")
        self.ai_channel_count = ai_channels
        self.ao_channel_count = ao_channels
        self.ai_values: dict[int, float] = {}
        self.ao_values: dict[int, float] = {channel: 0.0 for channel in range(ao_channels)}
        self.writes: list[tuple[int, float]] = []
        self.reads: list[int] = []
        self.released = False
        self.release_after_writes: int | None = None
        self.fail_reads = False
        self.read_error: Exception | None = None

    def read_analog(self, channel: int) -> float:
        if self.released:
            raise RuntimeError("DAQ already released")
        if channel < 0 or channel >= self.ai_channel_count:
            raise RuntimeError(
                f"AI{channel} does not exist (board has AI0-AI{self.ai_channel_count - 1})"
            )
        self.reads.append(channel)
        if self.fail_reads:
            raise self.read_error or RuntimeError("simulated DAQ read failure")
        return float(self.ai_values.get(channel, 0.0))

    def write_analog(
        self,
        channel: int,
        volts: float,
        arm_output: bool = False,
        *,
        engineering_override: bool | None = None,
    ) -> None:
        del arm_output
        if self.released:
            raise RuntimeError("DAQ already released")
        if channel < 0 or channel >= self.ao_channel_count:
            raise RuntimeError(f"AO{channel} does not exist")
        limited = apply_ao_limits(volts, engineering_override=bool(engineering_override))
        for other in range(self.ao_channel_count):
            if other == channel:
                continue
            self._store(other, 0.0)
        self._store(channel, limited)

    def zero_analog_outputs(self) -> None:
        if self.released:
            raise RuntimeError("DAQ already released")
        for channel in range(self.ao_channel_count):
            self._store(channel, 0.0)

    def release(self) -> None:
        if self.released:
            return
        self.release_after_writes = len(self.writes)
        self.released = True

    def _store(self, channel: int, volts: float) -> None:
        self.ao_values[channel] = volts
        self.writes.append((channel, volts))
