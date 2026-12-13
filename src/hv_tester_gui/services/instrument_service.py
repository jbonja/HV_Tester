from __future__ import annotations

import os
from dataclasses import dataclass
from importlib import import_module
from pathlib import Path
from typing import Any

from hv_tester_gui.constants import DEFAULT_AI_CHANNELS
from hv_tester_gui.models.instrument import InstrumentConfig
from hv_tester_gui.services.ao_limits import apply_ao_limits


@dataclass
class LoopbackResult:
    ao_channel: int
    ai_channel: int
    target_voltage: float
    measured_voltage: float
    tolerance: float

    @property
    def passed(self) -> bool:
        return abs(self.measured_voltage - self.target_voltage) <= self.tolerance


class InstrumentService:
    def __init__(self) -> None:
        self._mode: str | None = None
        self._connected_resource: str | None = None
        self._config: InstrumentConfig | None = None
        self._mcc_ul: Any = None
        self._mcc_device_info: Any = None
        self._mcc_ai_range: Any = None
        self._mcc_ao_range: Any = None
        self._mcc_ai_mode: str | None = None
        self._last_warning: str | None = None
        self._ao_history: list[tuple[int, float]] = []
        self._sim_ao_channels = 2

    def connect(self, config: InstrumentConfig) -> str:
        resource = (config.resource or "SIM::INSTR").strip()
        self._config = config
        self._ao_history = []

        try:
            if resource.upper().startswith("MCC::"):
                message = self._connect_mcc(resource)
            else:
                self._mode = "sim"
                self._connected_resource = resource
                message = f"Connected to {resource} (simulation mode)"
            # First analog action after the device is claimed: drive the outputs to 0 V.
            self.zero_analog_outputs()
        except Exception:
            self._release_after_failed_connect()
            raise
        return message

    def disconnect(self) -> str:
        if not self._connected_resource:
            return "No active connection"

        try:
            self.zero_analog_outputs()
        except (RuntimeError, OSError) as exc:
            self._last_warning = f"Zero warning: {exc}"

        if self._mode == "mcc" and self._mcc_ul and self._config:
            try:
                self._mcc_ul.release_daq_device(self._config.board_num)
            except (RuntimeError, OSError) as exc:
                self._last_warning = f"Release warning: {exc}"

        resource = self._connected_resource
        self._clear_connection()
        return f"Disconnected from {resource}"

    def release(self) -> None:
        self.disconnect()

    def set_allow_analog_output(self, enabled: bool) -> None:
        self._ensure_connected()
        assert self._config is not None
        self._config.allow_analog_output = enabled

    def set_engineering_override(self, enabled: bool) -> None:
        self._ensure_connected()
        assert self._config is not None
        self._config.engineering_override = enabled

    @property
    def ao_history(self) -> list[tuple[int, float]]:
        return list(self._ao_history)

    @property
    def ai_channel_count(self) -> int:
        if self._mode == "mcc" and self._mcc_device_info is not None:
            reported = 0
            try:
                ai_info = self._mcc_device_info.get_ai_info()
                reported = int(getattr(ai_info, "num_chans", 0) or 0)
            except Exception:
                reported = 0
            product = str(getattr(self._mcc_device_info, "product_name", "") or "")
            # A USB-2627 has 16 single-ended inputs. Some driver reports
            # show the 8 differential channels; AI8 is still a real pin.
            if "2627" in product and 0 < reported < DEFAULT_AI_CHANNELS:
                return DEFAULT_AI_CHANNELS
            if reported > 0:
                return reported
        return DEFAULT_AI_CHANNELS

    def send_command(self, command: str) -> str:
        if not self._connected_resource:
            raise RuntimeError("Instrument not connected")

        text = command.strip()
        if not text:
            raise RuntimeError("Command is empty")

        if self._mode == "sim":
            return f"{self._connected_resource} <= {text}"

        upper = text.upper()
        if upper == "*IDN?":
            assert self._mcc_device_info is not None
            return f"MCC,{self._mcc_device_info.product_name},{self._mcc_device_info.unique_id}"

        if upper.startswith("READ:AI"):
            channel = int(upper.replace("READ:AI", ""))
            value = self.read_analog(channel)
            return f"AI{channel}={value:.6f} V"

        if upper.startswith("WRITE:AO") and "=" in upper:
            left, right = upper.split("=", 1)
            channel = int(left.replace("WRITE:AO", ""))
            volts = float(right)
            self.write_analog(channel, volts, arm_output=True)
            return f"AO{channel}={volts:.6f} V"

        raise RuntimeError(f"Unsupported MCC command: {text}")

    def read_analog(self, ai_channel: int) -> float:
        self._ensure_connected()
        if self._mode == "sim":
            return 0.0

        assert self._mcc_ul is not None
        assert self._config is not None
        ai_info = self._mcc_device_info.get_ai_info()
        if not ai_info.supported_ranges:
            raise RuntimeError("No supported AI ranges reported by board")
        ai_range = self._mcc_ai_range or ai_info.supported_ranges[0]
        return float(self._mcc_ul.v_in(self._config.board_num, ai_channel, ai_range))

    def write_analog(
        self,
        ao_channel: int,
        volts: float,
        arm_output: bool = False,
        *,
        engineering_override: bool | None = None,
    ) -> None:
        self._ensure_connected()
        assert self._config is not None
        if self._mode != "sim":
            self._ensure_output_armed(arm_output)

        override = self._config.engineering_override if engineering_override is None else engineering_override
        limited = apply_ao_limits(volts, engineering_override=override)

        if self._mode == "sim":
            self._record_ao(ao_channel, limited)
            return

        assert self._mcc_ul is not None
        ao_range, num_ao_chans = self._ao_range_and_count()
        for channel in range(num_ao_chans):
            if channel == ao_channel:
                continue
            self._mcc_ul.v_out(self._config.board_num, channel, ao_range, 0.0)
        self._mcc_ul.v_out(self._config.board_num, ao_channel, ao_range, limited)

    def zero_analog_outputs(self) -> None:
        """Drive every analog output to 0 V before any other command and before release.

        Zeroing is the safe direction, so it does not require the arm phrase.
        """

        self._ensure_connected()
        assert self._config is not None
        if self._mode == "sim":
            for channel in range(self._sim_ao_channels):
                self._record_ao(channel, 0.0)
            return

        assert self._mcc_ul is not None
        ao_range, num_ao_chans = self._ao_range_and_count()
        for channel in range(num_ao_chans):
            self._mcc_ul.v_out(self._config.board_num, channel, ao_range, 0.0)

    def loopback_test(
        self,
        ao_channel: int,
        ai_channel: int,
        target_voltage: float,
        tolerance: float,
        arm_output: bool = False,
    ) -> LoopbackResult:
        self.write_analog(ao_channel=ao_channel, volts=target_voltage, arm_output=arm_output)
        measured = self.read_analog(ai_channel=ai_channel)
        return LoopbackResult(
            ao_channel=ao_channel,
            ai_channel=ai_channel,
            target_voltage=target_voltage,
            measured_voltage=measured,
            tolerance=tolerance,
        )

    def _connect_mcc(self, resource: str) -> str:
        self._configure_mcc_runtime_search_path()

        try:
            ul = import_module("mcculw.ul")
            DaqDeviceInfo = import_module("mcculw.device_info").DaqDeviceInfo
            InterfaceType = import_module("mcculw.enums").InterfaceType
        except (ImportError, OSError, AttributeError) as exc:
            raise RuntimeError(f"MCC Universal Library import failed: {exc}") from exc

        ul.ignore_instacal()
        devices = ul.get_daq_device_inventory(InterfaceType.ANY)
        if not devices:
            raise RuntimeError("No MCC DAQ devices detected")

        selected = devices[0]
        selector = resource.split("::", 1)[1].strip()
        if selector and selector != "AUTO":
            for dev in devices:
                text = f"{getattr(dev, 'product_name', '')} {getattr(dev, 'unique_id', '')}".upper()
                if selector.upper() in text:
                    selected = dev
                    break

        assert self._config is not None
        ul.create_daq_device(self._config.board_num, selected)

        info = DaqDeviceInfo(self._config.board_num)
        ai_info = info.get_ai_info() if info.supports_analog_input else None
        ao_info = info.get_ao_info() if info.supports_analog_output else None
        if ai_info and ai_info.supported_ranges:
            self._mcc_ai_range = self._select_preferred_range(
                ai_info.supported_ranges,
                preferred_names=("UNI10VOLTS", "BIP10VOLTS"),
            )
        else:
            self._mcc_ai_range = None

        if ao_info and ao_info.supported_ranges:
            self._mcc_ao_range = self._select_preferred_range(
                ao_info.supported_ranges,
                preferred_names=("UNI10VOLTS", "BIP10VOLTS"),
            )
        else:
            self._mcc_ao_range = None

        self._mcc_ai_mode = self._try_set_single_ended_input_mode(ul, self._config.board_num)

        self._mode = "mcc"
        self._connected_resource = resource
        self._mcc_ul = ul
        self._mcc_device_info = info

        return (
            f"Connected to MCC device {info.product_name} "
            f"(uid={info.unique_id}, board={self._config.board_num}, "
            f"AI-range={self._range_label(self._mcc_ai_range)}, "
            f"AO-range={self._range_label(self._mcc_ao_range)}, "
            f"AI-mode={self._mcc_ai_mode or 'unknown'})"
        )

    def _ensure_connected(self) -> None:
        if not self._connected_resource or not self._config:
            raise RuntimeError("Instrument not connected")

    def _record_ao(self, channel: int, volts: float) -> None:
        self._ao_history.append((int(channel), float(volts)))

    def _ao_range_and_count(self) -> tuple[Any, int]:
        assert self._mcc_device_info is not None
        ao_info = self._mcc_device_info.get_ao_info()
        if not ao_info.supported_ranges:
            raise RuntimeError("No supported AO ranges reported by board")
        ao_range = self._mcc_ao_range or ao_info.supported_ranges[0]
        num_ao_chans = int(getattr(ao_info, "num_chans", 0) or 0)
        if num_ao_chans <= 0:
            num_ao_chans = 1
        return ao_range, num_ao_chans

    def _clear_connection(self) -> None:
        self._mode = None
        self._connected_resource = None
        self._config = None
        self._mcc_ul = None
        self._mcc_device_info = None
        self._mcc_ai_range = None
        self._mcc_ao_range = None
        self._mcc_ai_mode = None

    def _release_after_failed_connect(self) -> None:
        if self._mode == "mcc" and self._mcc_ul and self._config is not None:
            try:
                self._mcc_ul.release_daq_device(self._config.board_num)
            except (RuntimeError, OSError):
                pass
        self._clear_connection()

    def _ensure_output_armed(self, arm_output: bool) -> None:
        assert self._config is not None
        if not self._config.allow_analog_output or not arm_output:
            raise RuntimeError(
                "Analog output is safety-gated. Enable output and arm the action before writing AO."
            )

    def _configure_mcc_runtime_search_path(self) -> None:
        candidates = [
            Path("C:/Program Files (x86)/Measurement Computing/DAQ"),
            Path("C:/Program Files/Measurement Computing/DAQ"),
        ]
        for path in candidates:
            if not path.exists():
                continue
            os.environ["PATH"] = str(path) + os.pathsep + os.environ.get("PATH", "")
            add_dir = getattr(os, "add_dll_directory", None)
            if add_dir is not None:
                try:
                    add_dir(str(path))
                except OSError:
                    pass

    @staticmethod
    def _range_label(range_obj: Any) -> str:
        if range_obj is None:
            return "auto"
        return str(getattr(range_obj, "name", range_obj))

    @staticmethod
    def _select_preferred_range(supported_ranges: list[Any], preferred_names: tuple[str, ...]) -> Any:
        normalized = [name.upper() for name in preferred_names]
        for candidate in supported_ranges:
            candidate_name = str(getattr(candidate, "name", candidate)).upper()
            if candidate_name in normalized:
                return candidate
            for name in normalized:
                if name in candidate_name:
                    return candidate
        return supported_ranges[0]

    @staticmethod
    def _try_set_single_ended_input_mode(ul: Any, board_num: int) -> str:
        if not hasattr(ul, "a_input_mode"):
            return "not-supported"

        try:
            enums = import_module("mcculw.enums")
        except (ImportError, OSError, AttributeError):
            return "not-supported"

        enum_candidates = ("AiInputMode", "AInputMode", "AnalogInputMode", "InputMode")
        for enum_name in enum_candidates:
            enum_type = getattr(enums, enum_name, None)
            if enum_type is None:
                continue
            mode = getattr(enum_type, "SINGLE_ENDED", None)
            if mode is None:
                continue
            try:
                ul.a_input_mode(board_num, mode)
                return "single-ended"
            except Exception:
                continue

        return "unconfigured"
