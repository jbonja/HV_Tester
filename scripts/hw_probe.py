import argparse
import csv
import math
import os
import sys
import time
from array import array
from ctypes import c_double
from datetime import datetime
from importlib import import_module
from pathlib import Path
from statistics import mean
from typing import Any


def configure_mcc_runtime_search_path() -> list[str]:
    configured: list[str] = []
    candidates = [
        Path("C:/Program Files (x86)/Measurement Computing/DAQ"),
        Path("C:/Program Files/Measurement Computing/DAQ"),
    ]
    for path in candidates:
        if not path.exists():
            continue
        configured.append(str(path))
        os.environ["PATH"] = str(path) + os.pathsep + os.environ.get("PATH", "")
        add_dir = getattr(os, "add_dll_directory", None)
        if add_dir is not None:
            try:
                add_dir(str(path))
            except OSError:
                pass
    return configured


def find_mcc_runtime() -> str | None:
    candidates = [
        Path("C:/Windows/System32/cbw64.dll"),
        Path("C:/Windows/SysWOW64/cbw32.dll"),
        Path("C:/Program Files/Measurement Computing/DAQ"),
        Path("C:/Program Files (x86)/Measurement Computing/DAQ/cbw64.dll"),
        Path("C:/Program Files (x86)/Measurement Computing/DAQ/cbw32.dll"),
        Path("C:/Program Files (x86)/Measurement Computing/DAQ"),
    ]
    for candidate in candidates:
        if candidate.exists():
            return str(candidate)
    return None


def probe_mcc(
    ai_read: bool,
    ai_channel: int,
    do_loopback: bool,
    ao_channel: int,
    target_voltage: float,
    tolerance: float,
    arm_output: bool,
) -> dict[str, Any]:
    configured_paths = configure_mcc_runtime_search_path()
    result: dict[str, Any] = {
        "runtime_found": bool(find_mcc_runtime()),
        "runtime_paths": configured_paths,
        "devices": [],
        "errors": [],
        "ai_sample": None,
        "loopback": None,
    }

    try:
        ul = import_module("mcculw.ul")
        DaqDeviceInfo = import_module("mcculw.device_info").DaqDeviceInfo
        InterfaceType = import_module("mcculw.enums").InterfaceType
    except (ImportError, OSError, AttributeError) as exc:
        result["errors"].append(f"mcculw import failed: {exc}")
        return result

    try:
        ul.ignore_instacal()
        devices = ul.get_daq_device_inventory(InterfaceType.ANY)
        for i, dev in enumerate(devices):
            result["devices"].append(
                {
                    "index": i,
                    "product_name": getattr(dev, "product_name", ""),
                    "unique_id": getattr(dev, "unique_id", ""),
                    "product_id": getattr(dev, "product_id", ""),
                }
            )

        if not devices:
            return result

        board_num = 0
        ao_range: Any | None = None
        ul.create_daq_device(board_num, devices[0])
        try:
            info = DaqDeviceInfo(board_num)
            ai_info = info.get_ai_info() if info.supports_analog_input else None
            ao_info = info.get_ao_info() if info.supports_analog_output else None
            result["selected_board"] = {
                "product_name": info.product_name,
                "unique_id": info.unique_id,
                "supports_ai": info.supports_analog_input,
                "supports_ao": info.supports_analog_output,
                "num_ai_chans": getattr(ai_info, "num_chans", None) if ai_info else None,
                "num_ao_chans": getattr(ao_info, "num_chans", None) if ao_info else None,
            }

            if ai_read and ai_info and ai_info.supported_ranges:
                ai_range = ai_info.supported_ranges[0]
                volts = ul.v_in(board_num, ai_channel, ai_range)
                result["ai_sample"] = {
                    "channel": ai_channel,
                    "range": str(ai_range),
                    "volts": volts,
                }

            if do_loopback:
                if not arm_output:
                    result["errors"].append("Loopback requested but not armed. Add --arm-output.")
                elif not ao_info or not ao_info.supported_ranges:
                    result["errors"].append("Loopback requested but AO is not available on selected board.")
                elif not ai_info or not ai_info.supported_ranges:
                    result["errors"].append("Loopback requested but AI is not available on selected board.")
                else:
                    ao_range = ao_info.supported_ranges[0]
                    ai_range = ai_info.supported_ranges[0]
                    num_ao_chans = int(getattr(ao_info, "num_chans", 0) or 0)
                    for channel in range(num_ao_chans):
                        if channel == ao_channel:
                            continue
                        ul.v_out(board_num, channel, ao_range, 0.0)
                    ul.v_out(board_num, ao_channel, ao_range, target_voltage)
                    measured = ul.v_in(board_num, ai_channel, ai_range)
                    result["loopback"] = {
                        "ao_channel": ao_channel,
                        "ai_channel": ai_channel,
                        "target_voltage": target_voltage,
                        "measured_voltage": measured,
                        "tolerance": tolerance,
                        "passed": abs(measured - target_voltage) <= tolerance,
                    }
        finally:
            ul.release_daq_device(board_num)

    except (RuntimeError, OSError, ValueError) as exc:
        result["errors"].append(str(exc))

    return result


def parse_points(points_text: str) -> list[float]:
    values: list[float] = []
    for token in points_text.split(","):
        stripped = token.strip()
        if not stripped:
            continue
        values.append(float(stripped))
    if not values:
        raise ValueError("No sweep points provided")
    return values


def parse_channel_list(channels_text: str) -> list[int]:
    text = channels_text.strip().lower()
    if text in {"all", "*"}:
        return []

    channels: list[int] = []
    for token in channels_text.split(","):
        stripped = token.strip()
        if not stripped:
            continue
        channels.append(int(stripped))

    if not channels:
        raise ValueError("No channels provided")
    return channels


def parse_frequencies(freq_text: str) -> list[float]:
    freqs: list[float] = []
    for token in freq_text.split(","):
        stripped = token.strip()
        if not stripped:
            continue
        value = float(stripped)
        if value <= 0.0:
            raise ValueError("Frequencies must be greater than zero")
        freqs.append(value)

    if not freqs:
        raise ValueError("No modulation frequencies provided")
    return freqs


def detect_pulses_legacy(samples: list[float], up_threshold_v: float, pulse_width_counts: float) -> int:
    high_count = 0.0
    detected = 0
    for sample in samples:
        if sample >= up_threshold_v:
            high_count += 1.0
        if sample < up_threshold_v and high_count > pulse_width_counts:
            detected += 1
        if sample < up_threshold_v:
            high_count = 0.0
    return detected


def detect_pulses_hysteresis_area(
    samples: list[float],
    up_threshold_v: float,
    down_threshold_v: float,
    min_area_vs: float,
    sample_rate_sps: int,
    refractory_counts: int,
) -> int:
    armed = False
    area_accum = 0.0
    detected = 0
    samples_since_last = refractory_counts
    inv_sample_rate = 1.0 / float(sample_rate_sps)

    for sample in samples:
        if not armed:
            samples_since_last += 1
            if samples_since_last >= refractory_counts and sample >= up_threshold_v:
                armed = True
                area_accum = max(sample - down_threshold_v, 0.0) * inv_sample_rate
        else:
            if sample >= down_threshold_v:
                area_accum += max(sample - down_threshold_v, 0.0) * inv_sample_rate
            else:
                if area_accum >= min_area_vs:
                    detected += 1
                armed = False
                area_accum = 0.0
                samples_since_last = 0

    if armed and area_accum >= min_area_vs:
        detected += 1

    return detected


def run_mcc_ai_scan(
    ao_channel: int,
    ai_channels: list[int],
    low_voltage: float,
    high_voltage: float,
    samples_per_state: int,
    settle_ms: int,
    arm_output: bool,
    csv_out: str | None,
) -> dict[str, Any]:
    configured_paths = configure_mcc_runtime_search_path()
    board_num = 0
    ao_range: Any | None = None
    result: dict[str, Any] = {
        "runtime_found": bool(find_mcc_runtime()),
        "runtime_paths": configured_paths,
        "errors": [],
        "rows": [],
        "csv_path": None,
        "summary": None,
    }

    if not arm_output:
        result["errors"].append("AI scan requested but output is not armed. Add --arm-output.")
        return result

    if samples_per_state <= 0:
        result["errors"].append("scan-samples-per-state must be greater than zero.")
        return result

    step = high_voltage - low_voltage
    if step == 0.0:
        result["errors"].append("scan-high-voltage and scan-low-voltage must not be equal.")
        return result

    try:
        ul = import_module("mcculw.ul")
        DaqDeviceInfo = import_module("mcculw.device_info").DaqDeviceInfo
        InterfaceType = import_module("mcculw.enums").InterfaceType
    except (ImportError, OSError, AttributeError) as exc:
        result["errors"].append(f"mcculw import failed: {exc}")
        return result

    try:
        ul.ignore_instacal()
        devices = ul.get_daq_device_inventory(InterfaceType.ANY)
        if not devices:
            result["errors"].append("No MCC DAQ devices detected")
            return result

        ul.create_daq_device(board_num, devices[0])
        try:
            info = DaqDeviceInfo(board_num)
            ai_info = info.get_ai_info() if info.supports_analog_input else None
            ao_info = info.get_ao_info() if info.supports_analog_output else None

            if not ai_info or not ai_info.supported_ranges:
                result["errors"].append("Selected board does not expose AI ranges.")
                return result
            if not ao_info or not ao_info.supported_ranges:
                result["errors"].append("Selected board does not expose AO ranges.")
                return result

            ai_range = ai_info.supported_ranges[0]
            ao_range = ao_info.supported_ranges[0]
            num_ai_chans = int(getattr(ai_info, "num_chans", 0) or 0)
            num_ao_chans = int(getattr(ao_info, "num_chans", 0) or 0)

            if ao_channel < 0 or ao_channel >= num_ao_chans:
                result["errors"].append(f"AO channel {ao_channel} out of range (0-{num_ao_chans - 1}).")
                return result

            channels = list(range(num_ai_chans)) if not ai_channels else ai_channels
            invalid = [ch for ch in channels if ch < 0 or ch >= num_ai_chans]
            if invalid:
                result["errors"].append(f"AI channels out of range (0-{num_ai_chans - 1}): {invalid}")
                return result

            for channel in range(num_ao_chans):
                ul.v_out(board_num, channel, ao_range, 0.0)

            for ai_channel in channels:
                ul.v_out(board_num, ao_channel, ao_range, low_voltage)
                if settle_ms > 0:
                    time.sleep(settle_ms / 1000.0)
                low_samples = [float(ul.v_in(board_num, ai_channel, ai_range)) for _ in range(samples_per_state)]

                ul.v_out(board_num, ao_channel, ao_range, high_voltage)
                if settle_ms > 0:
                    time.sleep(settle_ms / 1000.0)
                high_samples = [float(ul.v_in(board_num, ai_channel, ai_range)) for _ in range(samples_per_state)]

                low_avg = mean(low_samples)
                high_avg = mean(high_samples)
                measured_step = high_avg - low_avg
                gain = measured_step / step
                row = {
                    "ao_channel": ao_channel,
                    "ai_channel": ai_channel,
                    "low_cmd_v": low_voltage,
                    "high_cmd_v": high_voltage,
                    "low_avg_v": low_avg,
                    "high_avg_v": high_avg,
                    "measured_step_v": measured_step,
                    "gain": gain,
                    "abs_gain": abs(gain),
                    "samples_per_state": samples_per_state,
                }
                result["rows"].append(row)

            ranked = sorted(result["rows"], key=lambda r: r["abs_gain"], reverse=True)
            for index, row in enumerate(ranked, start=1):
                row["rank"] = index

            if ranked:
                result["summary"] = {
                    "channels_tested": len(ranked),
                    "best_ai_channel": int(ranked[0]["ai_channel"]),
                    "best_gain": float(ranked[0]["gain"]),
                    "best_measured_step_v": float(ranked[0]["measured_step_v"]),
                }
        finally:
            try:
                if ao_range is not None:
                    if "num_ao_chans" in locals():
                        for channel in range(num_ao_chans):
                            ul.v_out(board_num, channel, ao_range, 0.0)
                    else:
                        ul.v_out(board_num, ao_channel, ao_range, 0.0)
            except (RuntimeError, OSError, ValueError, AttributeError):
                result["errors"].append("Warning: failed to return AO channel to 0.0V")
            ul.release_daq_device(board_num)

    except (RuntimeError, OSError, ValueError) as exc:
        result["errors"].append(str(exc))

    if result["rows"]:
        out_path = Path(csv_out) if csv_out else Path("reports") / (
            f"ai_scan_ao{ao_channel}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        )
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with out_path.open("w", newline="", encoding="utf-8") as fp:
            writer = csv.DictWriter(
                fp,
                fieldnames=[
                    "rank",
                    "ao_channel",
                    "ai_channel",
                    "low_cmd_v",
                    "high_cmd_v",
                    "low_avg_v",
                    "high_avg_v",
                    "measured_step_v",
                    "gain",
                    "abs_gain",
                    "samples_per_state",
                ],
            )
            writer.writeheader()
            for row in sorted(result["rows"], key=lambda r: r["rank"]):
                writer.writerow(row)
        result["csv_path"] = str(out_path)

    return result


def run_mcc_modulation_test(
    ao_channel: int,
    ai_channel: int,
    low_voltage: float,
    high_voltage: float,
    frequencies_hz: list[float],
    cycles_per_freq: int,
    arm_output: bool,
    max_software_hz: float,
    force_high_freq: bool,
    csv_out: str | None,
) -> dict[str, Any]:
    configured_paths = configure_mcc_runtime_search_path()
    board_num = 0
    ao_range: Any | None = None
    result: dict[str, Any] = {
        "runtime_found": bool(find_mcc_runtime()),
        "runtime_paths": configured_paths,
        "errors": [],
        "rows": [],
        "csv_path": None,
        "summary": None,
    }

    if not arm_output:
        result["errors"].append("Modulation test requested but output is not armed. Add --arm-output.")
        return result

    if cycles_per_freq <= 0:
        result["errors"].append("mod-cycles must be greater than zero.")
        return result

    command_step = high_voltage - low_voltage
    if command_step == 0.0:
        result["errors"].append("mod-high-voltage and mod-low-voltage must not be equal.")
        return result

    try:
        ul = import_module("mcculw.ul")
        DaqDeviceInfo = import_module("mcculw.device_info").DaqDeviceInfo
        InterfaceType = import_module("mcculw.enums").InterfaceType
    except (ImportError, OSError, AttributeError) as exc:
        result["errors"].append(f"mcculw import failed: {exc}")
        return result

    try:
        ul.ignore_instacal()
        devices = ul.get_daq_device_inventory(InterfaceType.ANY)
        if not devices:
            result["errors"].append("No MCC DAQ devices detected")
            return result

        ul.create_daq_device(board_num, devices[0])
        try:
            info = DaqDeviceInfo(board_num)
            ai_info = info.get_ai_info() if info.supports_analog_input else None
            ao_info = info.get_ao_info() if info.supports_analog_output else None

            if not ai_info or not ai_info.supported_ranges:
                result["errors"].append("Selected board does not expose AI ranges.")
                return result
            if not ao_info or not ao_info.supported_ranges:
                result["errors"].append("Selected board does not expose AO ranges.")
                return result

            ai_range = ai_info.supported_ranges[0]
            ao_range = ao_info.supported_ranges[0]
            num_ai_chans = int(getattr(ai_info, "num_chans", 0) or 0)
            num_ao_chans = int(getattr(ao_info, "num_chans", 0) or 0)

            if ao_channel < 0 or ao_channel >= num_ao_chans:
                result["errors"].append(f"AO channel {ao_channel} out of range (0-{num_ao_chans - 1}).")
                return result
            if ai_channel < 0 or ai_channel >= num_ai_chans:
                result["errors"].append(f"AI channel {ai_channel} out of range (0-{num_ai_chans - 1}).")
                return result

            for channel in range(num_ao_chans):
                ul.v_out(board_num, channel, ao_range, 0.0)

            reference_gain: float | None = None
            for freq_hz in sorted(frequencies_hz):
                half_period_s = 0.5 / freq_hz
                if freq_hz > max_software_hz and not force_high_freq:
                    result["errors"].append(
                        f"Frequency {freq_hz} Hz skipped: software-timed toggling is unreliable above "
                        f"~{max_software_hz:g} Hz. Use --mod-force-high-freq to override."
                    )
                    continue
                if freq_hz > max_software_hz and force_high_freq:
                    result["errors"].append(
                        f"Frequency {freq_hz} Hz forced above recommended software timing limit "
                        f"(~{max_software_hz:g} Hz)."
                    )

                sample_offset_s = half_period_s * 0.8
                high_samples: list[float] = []
                low_samples: list[float] = []

                for _ in range(cycles_per_freq):
                    ul.v_out(board_num, ao_channel, ao_range, high_voltage)
                    time.sleep(sample_offset_s)
                    high_samples.append(float(ul.v_in(board_num, ai_channel, ai_range)))
                    time.sleep(max(0.0, half_period_s - sample_offset_s))

                    ul.v_out(board_num, ao_channel, ao_range, low_voltage)
                    time.sleep(sample_offset_s)
                    low_samples.append(float(ul.v_in(board_num, ai_channel, ai_range)))
                    time.sleep(max(0.0, half_period_s - sample_offset_s))

                high_avg = mean(high_samples)
                low_avg = mean(low_samples)
                measured_pp = high_avg - low_avg
                gain = measured_pp / command_step
                if reference_gain is None:
                    reference_gain = gain if gain != 0.0 else 1.0
                normalized_gain = gain / reference_gain if reference_gain != 0.0 else 0.0

                row = {
                    "ao_channel": ao_channel,
                    "ai_channel": ai_channel,
                    "frequency_hz": freq_hz,
                    "cycles": cycles_per_freq,
                    "low_cmd_v": low_voltage,
                    "high_cmd_v": high_voltage,
                    "low_avg_v": low_avg,
                    "high_avg_v": high_avg,
                    "measured_pp_v": measured_pp,
                    "gain": gain,
                    "normalized_gain": normalized_gain,
                }
                result["rows"].append(row)

            if result["rows"]:
                result["summary"] = {
                    "points": len(result["rows"]),
                    "min_gain": min(r["gain"] for r in result["rows"]),
                    "max_gain": max(r["gain"] for r in result["rows"]),
                }
        finally:
            try:
                if ao_range is not None:
                    if "num_ao_chans" in locals():
                        for channel in range(num_ao_chans):
                            ul.v_out(board_num, channel, ao_range, 0.0)
                    else:
                        ul.v_out(board_num, ao_channel, ao_range, 0.0)
            except (RuntimeError, OSError, ValueError, AttributeError):
                result["errors"].append("Warning: failed to return AO channel to 0.0V")
            ul.release_daq_device(board_num)

    except (RuntimeError, OSError, ValueError) as exc:
        result["errors"].append(str(exc))

    if result["rows"]:
        out_path = Path(csv_out) if csv_out else Path("reports") / (
            f"modulation_test_ao{ao_channel}_ai{ai_channel}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        )
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with out_path.open("w", newline="", encoding="utf-8") as fp:
            writer = csv.DictWriter(
                fp,
                fieldnames=[
                    "ao_channel",
                    "ai_channel",
                    "frequency_hz",
                    "cycles",
                    "low_cmd_v",
                    "high_cmd_v",
                    "low_avg_v",
                    "high_avg_v",
                    "measured_pp_v",
                    "gain",
                    "normalized_gain",
                ],
            )
            writer.writeheader()
            for row in result["rows"]:
                writer.writerow(row)
        result["csv_path"] = str(out_path)

    return result


def _run_mcc_hw_modulation_point(
    ul: Any,
    FunctionType: Any,
    ScanOptions: Any,
    board_num: int,
    ao_channel: int,
    ai_channel: int,
    ao_range: Any,
    ai_range: Any,
    low_voltage: float,
    high_voltage: float,
    frequency_hz: float,
    cycles_per_freq: int,
    samples_per_half: int,
    timeout_s: float,
) -> dict[str, Any]:
    samples_per_cycle = samples_per_half * 2
    total_points = cycles_per_freq * samples_per_cycle
    sample_rate = int(round(frequency_hz * samples_per_cycle))
    if sample_rate <= 0:
        raise ValueError(f"Invalid sample rate for frequency {frequency_hz} Hz")

    ao_pattern = [high_voltage] * samples_per_half + [low_voltage] * samples_per_half
    ao_wave = (ao_pattern * cycles_per_freq)[:total_points]
    ao_data = (c_double * total_points)(*ao_wave)
    ai_data = (c_double * total_points)()

    ao_mem = ul.scaled_win_buf_alloc(total_points)
    ai_mem = ul.scaled_win_buf_alloc(total_points)
    if ao_mem == 0 or ai_mem == 0:
        if ao_mem != 0:
            ul.win_buf_free(ao_mem)
        if ai_mem != 0:
            ul.win_buf_free(ai_mem)
        raise RuntimeError("Failed to allocate MCC scan buffers")

    try:
        ul.scaled_win_array_to_buf(ao_data, ao_mem, 0, total_points)

        ai_options = ScanOptions.BACKGROUND | ScanOptions.SCALEDATA
        ao_options = ScanOptions.BACKGROUND | ScanOptions.SCALEDATA

        ul.a_in_scan(board_num, ai_channel, ai_channel, total_points, sample_rate, ai_range, ai_mem, ai_options)
        ul.a_out_scan(board_num, ao_channel, ao_channel, total_points, sample_rate, ao_range, ao_mem, ao_options)

        start = time.monotonic()
        while True:
            ai_status, _ai_count, _ai_index = ul.get_status(board_num, FunctionType.AIFUNCTION)
            ao_status, _ao_count, _ao_index = ul.get_status(board_num, FunctionType.AOFUNCTION)
            if ai_status.name == "IDLE" and ao_status.name == "IDLE":
                break
            if time.monotonic() - start > timeout_s:
                raise TimeoutError(
                    f"Hardware modulation point timed out at {frequency_hz} Hz (timeout {timeout_s}s)"
                )
            time.sleep(0.001)

        ul.scaled_win_buf_to_array(ai_mem, ai_data, 0, total_points)

        high_samples: list[float] = []
        low_samples: list[float] = []
        quarter = max(1, samples_per_half // 4)
        three_quarter = max(quarter + 1, (samples_per_half * 3) // 4)

        for cycle in range(cycles_per_freq):
            cycle_start = cycle * samples_per_cycle
            high_start = cycle_start + quarter
            high_end = cycle_start + min(samples_per_half, three_quarter)
            low_start = cycle_start + samples_per_half + quarter
            low_end = cycle_start + samples_per_half + min(samples_per_half, three_quarter)

            high_samples.extend(ai_data[high_start:high_end])
            low_samples.extend(ai_data[low_start:low_end])

        high_avg = mean(high_samples)
        low_avg = mean(low_samples)
        measured_pp = high_avg - low_avg
        cmd_pp = high_voltage - low_voltage
        gain = measured_pp / cmd_pp if cmd_pp != 0.0 else 0.0

        return {
            "frequency_hz": float(frequency_hz),
            "sample_rate_sps": int(sample_rate),
            "points": int(total_points),
            "cycles": int(cycles_per_freq),
            "samples_per_half": int(samples_per_half),
            "low_cmd_v": float(low_voltage),
            "high_cmd_v": float(high_voltage),
            "low_avg_v": float(low_avg),
            "high_avg_v": float(high_avg),
            "measured_pp_v": float(measured_pp),
            "gain": float(gain),
        }
    finally:
        try:
            ul.stop_background(board_num, FunctionType.AOFUNCTION)
        except Exception:
            pass
        try:
            ul.stop_background(board_num, FunctionType.AIFUNCTION)
        except Exception:
            pass
        ul.win_buf_free(ao_mem)
        ul.win_buf_free(ai_mem)


def run_mcc_hw_modulation_test(
    ao_channel: int,
    ai_channel: int,
    low_voltage: float,
    high_voltage: float,
    frequencies_hz: list[float],
    cycles_per_freq: int,
    samples_per_half: int,
    point_timeout_s: float,
    arm_output: bool,
    csv_out: str | None,
) -> dict[str, Any]:
    configured_paths = configure_mcc_runtime_search_path()
    board_num = 0
    ao_range: Any | None = None
    result: dict[str, Any] = {
        "runtime_found": bool(find_mcc_runtime()),
        "runtime_paths": configured_paths,
        "errors": [],
        "rows": [],
        "csv_path": None,
        "summary": None,
    }

    if not arm_output:
        result["errors"].append("Hardware modulation test requested but output is not armed. Add --arm-output.")
        return result
    if cycles_per_freq <= 0:
        result["errors"].append("mod-hw-cycles must be greater than zero.")
        return result
    if samples_per_half < 2:
        result["errors"].append("mod-hw-samples-per-half must be at least 2.")
        return result
    if point_timeout_s <= 0.0:
        result["errors"].append("mod-hw-timeout-s must be greater than zero.")
        return result

    try:
        ul = import_module("mcculw.ul")
        DaqDeviceInfo = import_module("mcculw.device_info").DaqDeviceInfo
        InterfaceType = import_module("mcculw.enums").InterfaceType
        FunctionType = import_module("mcculw.enums").FunctionType
        ScanOptions = import_module("mcculw.enums").ScanOptions
    except (ImportError, OSError, AttributeError) as exc:
        result["errors"].append(f"mcculw import failed: {exc}")
        return result

    try:
        ul.ignore_instacal()
        devices = ul.get_daq_device_inventory(InterfaceType.ANY)
        if not devices:
            result["errors"].append("No MCC DAQ devices detected")
            return result

        ul.create_daq_device(board_num, devices[0])
        try:
            info = DaqDeviceInfo(board_num)
            ai_info = info.get_ai_info() if info.supports_analog_input else None
            ao_info = info.get_ao_info() if info.supports_analog_output else None

            if not ai_info or not ai_info.supported_ranges:
                result["errors"].append("Selected board does not expose AI ranges.")
                return result
            if not ao_info or not ao_info.supported_ranges:
                result["errors"].append("Selected board does not expose AO ranges.")
                return result

            ai_range = ai_info.supported_ranges[0]
            ao_range = ao_info.supported_ranges[0]
            num_ai_chans = int(getattr(ai_info, "num_chans", 0) or 0)
            num_ao_chans = int(getattr(ao_info, "num_chans", 0) or 0)

            if ao_channel < 0 or ao_channel >= num_ao_chans:
                result["errors"].append(f"AO channel {ao_channel} out of range (0-{num_ao_chans - 1}).")
                return result
            if ai_channel < 0 or ai_channel >= num_ai_chans:
                result["errors"].append(f"AI channel {ai_channel} out of range (0-{num_ai_chans - 1}).")
                return result

            for freq_hz in sorted(frequencies_hz):
                try:
                    row = _run_mcc_hw_modulation_point(
                        ul=ul,
                        FunctionType=FunctionType,
                        ScanOptions=ScanOptions,
                        board_num=board_num,
                        ao_channel=ao_channel,
                        ai_channel=ai_channel,
                        ao_range=ao_range,
                        ai_range=ai_range,
                        low_voltage=low_voltage,
                        high_voltage=high_voltage,
                        frequency_hz=freq_hz,
                        cycles_per_freq=cycles_per_freq,
                        samples_per_half=samples_per_half,
                        timeout_s=point_timeout_s,
                    )
                    result["rows"].append(row)
                except Exception as exc:
                    result["errors"].append(f"{freq_hz} Hz failed: {exc}")
                    break

            if result["rows"]:
                first_gain = result["rows"][0]["gain"] if result["rows"][0]["gain"] != 0.0 else 1.0
                for row in result["rows"]:
                    row["normalized_gain"] = row["gain"] / first_gain if first_gain != 0.0 else 0.0
                result["summary"] = {
                    "points": len(result["rows"]),
                    "max_frequency_hz": max(row["frequency_hz"] for row in result["rows"]),
                    "min_gain": min(row["gain"] for row in result["rows"]),
                    "max_gain": max(row["gain"] for row in result["rows"]),
                }
        finally:
            try:
                if ao_range is not None:
                    for channel in range(num_ao_chans):
                        ul.v_out(board_num, channel, ao_range, 0.0)
            except Exception:
                result["errors"].append("Warning: failed to return AO channel to 0.0V")
            ul.release_daq_device(board_num)
    except Exception as exc:
        result["errors"].append(str(exc))

    if result["rows"]:
        out_path = Path(csv_out) if csv_out else Path("reports") / (
            f"hw_modulation_test_ao{ao_channel}_ai{ai_channel}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        )
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with out_path.open("w", newline="", encoding="utf-8") as fp:
            writer = csv.DictWriter(
                fp,
                fieldnames=[
                    "frequency_hz",
                    "sample_rate_sps",
                    "points",
                    "cycles",
                    "samples_per_half",
                    "low_cmd_v",
                    "high_cmd_v",
                    "low_avg_v",
                    "high_avg_v",
                    "measured_pp_v",
                    "gain",
                    "normalized_gain",
                ],
            )
            writer.writeheader()
            for row in result["rows"]:
                writer.writerow(row)
        result["csv_path"] = str(out_path)

    return result


def run_mcc_hw_modulation_find_max(
    ao_channel: int,
    ai_channel: int,
    low_voltage: float,
    high_voltage: float,
    start_hz: float,
    max_hz: float,
    multiplier: float,
    cycles_per_freq: int,
    samples_per_half: int,
    point_timeout_s: float,
    arm_output: bool,
    csv_out: str | None,
) -> dict[str, Any]:
    if start_hz <= 0.0:
        return {"errors": ["mod-hw-start-hz must be greater than zero."], "rows": []}
    if max_hz <= 0.0:
        return {"errors": ["mod-hw-max-hz must be greater than zero."], "rows": []}
    if max_hz < start_hz:
        return {"errors": ["mod-hw-max-hz must be >= mod-hw-start-hz."], "rows": []}
    if multiplier <= 1.0:
        return {"errors": ["mod-hw-step-multiplier must be greater than 1.0."], "rows": []}

    freqs: list[float] = []
    freq = start_hz
    while freq <= max_hz:
        freqs.append(round(freq, 6))
        freq *= multiplier

    if freqs[-1] != max_hz:
        freqs.append(max_hz)

    result = run_mcc_hw_modulation_test(
        ao_channel=ao_channel,
        ai_channel=ai_channel,
        low_voltage=low_voltage,
        high_voltage=high_voltage,
        frequencies_hz=freqs,
        cycles_per_freq=cycles_per_freq,
        samples_per_half=samples_per_half,
        point_timeout_s=point_timeout_s,
        arm_output=arm_output,
        csv_out=csv_out,
    )

    if result.get("rows"):
        result["find_max"] = {
            "max_success_hz": max(row["frequency_hz"] for row in result["rows"]),
            "attempted_hz": freqs,
        }

    return result


def run_mcc_hw_map_ai_performance(
    ao_channel: int,
    ai_channels: list[int],
    low_voltage: float,
    high_voltage: float,
    frequencies_hz: list[float],
    cycles_per_freq: int,
    samples_per_half: int,
    point_timeout_s: float,
    arm_output: bool,
    interactive_swap_prompt: bool,
    summary_csv_out: str | None,
) -> dict[str, Any]:
    result: dict[str, Any] = {
        "errors": [],
        "rows": [],
        "summary_csv_path": None,
        "detail_csv_paths": [],
    }

    if not ai_channels:
        result["errors"].append("No AI channels were provided for performance mapping.")
        return result

    sorted_freqs = sorted(frequencies_hz)
    if not sorted_freqs:
        result["errors"].append("No hardware frequencies were provided for performance mapping.")
        return result

    ref_ratio = 1.0 / math.sqrt(2.0)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    for ai_channel in ai_channels:
        if interactive_swap_prompt:
            print(
                "\n[HW AI Map Prompt] "
                f"Move jumper now: AO{ao_channel} -> AI{ai_channel}. "
                "Press Enter to run this channel, or type 'q' then Enter to stop."
            )
            response = input("Continue? ").strip().lower()
            if response in {"q", "quit", "stop", "x"}:
                result["errors"].append("Operator stopped interactive AI mapping.")
                break

        detail_csv_out = str(Path("reports") / f"hw_map_detail_ao{ao_channel}_ai{ai_channel}_{timestamp}.csv")
        channel_result = run_mcc_hw_modulation_test(
            ao_channel=ao_channel,
            ai_channel=ai_channel,
            low_voltage=low_voltage,
            high_voltage=high_voltage,
            frequencies_hz=sorted_freqs,
            cycles_per_freq=cycles_per_freq,
            samples_per_half=samples_per_half,
            point_timeout_s=point_timeout_s,
            arm_output=arm_output,
            csv_out=detail_csv_out,
        )

        for err in channel_result.get("errors", []):
            result["errors"].append(f"AI{ai_channel}: {err}")

        rows = channel_result.get("rows", [])
        if not rows:
            result["rows"].append(
                {
                    "ao_channel": ao_channel,
                    "ai_channel": ai_channel,
                    "status": "no-data",
                    "points": 0,
                    "max_frequency_hz": 0.0,
                    "baseline_abs_gain": 0.0,
                    "gain_at_max_abs": 0.0,
                    "cutoff_3db_hz": None,
                    "detail_csv_path": channel_result.get("csv_path") or detail_csv_out,
                }
            )
            continue

        abs_gains = [abs(float(r["gain"])) for r in rows]
        baseline_abs_gain = abs_gains[0]
        threshold = baseline_abs_gain * ref_ratio
        cutoff_3db_hz: float | None = None
        for row, abs_gain in zip(rows, abs_gains):
            if abs_gain <= threshold:
                cutoff_3db_hz = float(row["frequency_hz"])
                break

        max_row = rows[-1]
        summary_row = {
            "ao_channel": ao_channel,
            "ai_channel": ai_channel,
            "status": "ok",
            "points": len(rows),
            "max_frequency_hz": float(max_row["frequency_hz"]),
            "baseline_abs_gain": baseline_abs_gain,
            "gain_at_max_abs": abs(float(max_row["gain"])),
            "cutoff_3db_hz": cutoff_3db_hz,
            "detail_csv_path": channel_result.get("csv_path") or detail_csv_out,
        }
        result["rows"].append(summary_row)
        result["detail_csv_paths"].append(summary_row["detail_csv_path"])

    if result["rows"]:
        out_path = (
            Path(summary_csv_out)
            if summary_csv_out
            else Path("reports") / f"hw_map_summary_ao{ao_channel}_{timestamp}.csv"
        )
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with out_path.open("w", newline="", encoding="utf-8") as fp:
            writer = csv.DictWriter(
                fp,
                fieldnames=[
                    "ao_channel",
                    "ai_channel",
                    "status",
                    "points",
                    "max_frequency_hz",
                    "baseline_abs_gain",
                    "gain_at_max_abs",
                    "cutoff_3db_hz",
                    "detail_csv_path",
                ],
            )
            writer.writeheader()
            for row in result["rows"]:
                writer.writerow(row)
        result["summary_csv_path"] = str(out_path)

    return result


def run_mcc_hw_pulse_benchmark(
    ao_channel: int,
    ai_channel: int,
    low_voltage: float,
    high_voltage: float,
    frequencies_hz: list[float],
    cycles_per_freq: int,
    samples_per_half: int,
    point_timeout_s: float,
    up_threshold_v: float,
    pulse_width_ms: float,
    min_detection_ratio: float,
    detector_mode: str,
    down_threshold_v: float | None,
    min_area_vs: float | None,
    refractory_ms: float,
    arm_output: bool,
    csv_out: str | None,
) -> dict[str, Any]:
    configured_paths = configure_mcc_runtime_search_path()
    board_num = 0
    ao_range: Any | None = None
    result: dict[str, Any] = {
        "runtime_found": bool(find_mcc_runtime()),
        "runtime_paths": configured_paths,
        "errors": [],
        "rows": [],
        "csv_path": None,
        "summary": None,
    }

    if not arm_output:
        result["errors"].append("Pulse benchmark requested but output is not armed. Add --arm-output.")
        return result
    if cycles_per_freq <= 0:
        result["errors"].append("pulse-cycles must be greater than zero.")
        return result
    if samples_per_half < 2:
        result["errors"].append("pulse-samples-per-half must be at least 2.")
        return result
    if point_timeout_s <= 0.0:
        result["errors"].append("pulse-timeout-s must be greater than zero.")
        return result
    if pulse_width_ms < 0.0:
        result["errors"].append("pulse-width-ms must be zero or greater.")
        return result
    if not 0.0 <= min_detection_ratio <= 1.0:
        result["errors"].append("pulse-min-detect-ratio must be between 0.0 and 1.0.")
        return result
    if detector_mode not in {"legacy", "hysteresis_area", "both"}:
        result["errors"].append("pulse-detector must be one of: legacy, hysteresis-area, both.")
        return result
    if refractory_ms < 0.0:
        result["errors"].append("pulse-refractory-ms must be zero or greater.")
        return result

    effective_down_threshold_v = down_threshold_v if down_threshold_v is not None else (up_threshold_v * 0.6)
    if effective_down_threshold_v >= up_threshold_v:
        result["errors"].append("pulse-down-threshold must be less than pulse-up-threshold.")
        return result

    effective_min_area_vs = min_area_vs
    if effective_min_area_vs is None:
        # Default area gate targets short pulses while still rejecting tiny threshold noise.
        effective_min_area_vs = max((pulse_width_ms / 1000.0) * max(up_threshold_v - effective_down_threshold_v, 0.0) * 0.35, 0.0)

    try:
        ul = import_module("mcculw.ul")
        DaqDeviceInfo = import_module("mcculw.device_info").DaqDeviceInfo
        InterfaceType = import_module("mcculw.enums").InterfaceType
        FunctionType = import_module("mcculw.enums").FunctionType
        ScanOptions = import_module("mcculw.enums").ScanOptions
    except (ImportError, OSError, AttributeError) as exc:
        result["errors"].append(f"mcculw import failed: {exc}")
        return result

    try:
        ul.ignore_instacal()
        devices = ul.get_daq_device_inventory(InterfaceType.ANY)
        if not devices:
            result["errors"].append("No MCC DAQ devices detected")
            return result

        ul.create_daq_device(board_num, devices[0])
        try:
            info = DaqDeviceInfo(board_num)
            ai_info = info.get_ai_info() if info.supports_analog_input else None
            ao_info = info.get_ao_info() if info.supports_analog_output else None

            if not ai_info or not ai_info.supported_ranges:
                result["errors"].append("Selected board does not expose AI ranges.")
                return result
            if not ao_info or not ao_info.supported_ranges:
                result["errors"].append("Selected board does not expose AO ranges.")
                return result

            ai_range = ai_info.supported_ranges[0]
            ao_range = ao_info.supported_ranges[0]
            num_ai_chans = int(getattr(ai_info, "num_chans", 0) or 0)
            num_ao_chans = int(getattr(ao_info, "num_chans", 0) or 0)

            if ao_channel < 0 or ao_channel >= num_ao_chans:
                result["errors"].append(f"AO channel {ao_channel} out of range (0-{num_ao_chans - 1}).")
                return result
            if ai_channel < 0 or ai_channel >= num_ai_chans:
                result["errors"].append(f"AI channel {ai_channel} out of range (0-{num_ai_chans - 1}).")
                return result

            for freq_hz in sorted(frequencies_hz):
                samples_per_cycle = samples_per_half * 2
                total_points = cycles_per_freq * samples_per_cycle
                sample_rate = int(round(freq_hz * samples_per_cycle))
                if sample_rate <= 0:
                    result["errors"].append(f"{freq_hz} Hz failed: invalid sample rate")
                    break

                ao_pattern = [high_voltage] * samples_per_half + [low_voltage] * samples_per_half
                ao_wave = (ao_pattern * cycles_per_freq)[:total_points]
                ao_data = (c_double * total_points)(*ao_wave)
                ai_data = (c_double * total_points)()

                ao_mem = ul.scaled_win_buf_alloc(total_points)
                ai_mem = ul.scaled_win_buf_alloc(total_points)
                if ao_mem == 0 or ai_mem == 0:
                    if ao_mem != 0:
                        ul.win_buf_free(ao_mem)
                    if ai_mem != 0:
                        ul.win_buf_free(ai_mem)
                    result["errors"].append(f"{freq_hz} Hz failed: buffer allocation failed")
                    break

                try:
                    ul.scaled_win_array_to_buf(ao_data, ao_mem, 0, total_points)
                    scan_options = ScanOptions.BACKGROUND | ScanOptions.SCALEDATA

                    ul.a_in_scan(board_num, ai_channel, ai_channel, total_points, sample_rate, ai_range, ai_mem, scan_options)
                    ul.a_out_scan(board_num, ao_channel, ao_channel, total_points, sample_rate, ao_range, ao_mem, scan_options)

                    start = time.monotonic()
                    while True:
                        ai_status, _ai_count, _ai_index = ul.get_status(board_num, FunctionType.AIFUNCTION)
                        ao_status, _ao_count, _ao_index = ul.get_status(board_num, FunctionType.AOFUNCTION)
                        if ai_status.name == "IDLE" and ao_status.name == "IDLE":
                            break
                        if time.monotonic() - start > point_timeout_s:
                            raise TimeoutError(
                                f"Pulse benchmark timed out at {freq_hz} Hz (timeout {point_timeout_s}s)"
                            )
                        time.sleep(0.001)

                    ul.scaled_win_buf_to_array(ai_mem, ai_data, 0, total_points)

                    ai_samples = [float(v) for v in ai_data]
                    pulse_width_counts = (pulse_width_ms / 1000.0) * float(sample_rate)
                    refractory_counts = int(round((refractory_ms / 1000.0) * float(sample_rate)))
                    legacy_detected = detect_pulses_legacy(ai_samples, up_threshold_v=up_threshold_v, pulse_width_counts=pulse_width_counts)
                    hyst_area_detected = detect_pulses_hysteresis_area(
                        ai_samples,
                        up_threshold_v=up_threshold_v,
                        down_threshold_v=effective_down_threshold_v,
                        min_area_vs=effective_min_area_vs,
                        sample_rate_sps=sample_rate,
                        refractory_counts=refractory_counts,
                    )

                    expected = cycles_per_freq
                    detect_ratio_legacy = (legacy_detected / expected) if expected > 0 else 0.0
                    detect_ratio_hyst_area = (hyst_area_detected / expected) if expected > 0 else 0.0

                    selected_detected = legacy_detected
                    selected_detect_ratio = detect_ratio_legacy
                    if detector_mode == "hysteresis_area":
                        selected_detected = hyst_area_detected
                        selected_detect_ratio = detect_ratio_hyst_area

                    row = {
                        "frequency_hz": float(freq_hz),
                        "sample_rate_sps": int(sample_rate),
                        "detector_mode": detector_mode,
                        "cycles_expected": int(expected),
                        "cycles_detected": int(selected_detected),
                        "detection_ratio": float(selected_detect_ratio),
                        "pass_ratio": bool(selected_detect_ratio >= min_detection_ratio),
                        "cycles_detected_legacy": int(legacy_detected),
                        "detection_ratio_legacy": float(detect_ratio_legacy),
                        "pass_ratio_legacy": bool(detect_ratio_legacy >= min_detection_ratio),
                        "cycles_detected_hyst_area": int(hyst_area_detected),
                        "detection_ratio_hyst_area": float(detect_ratio_hyst_area),
                        "pass_ratio_hyst_area": bool(detect_ratio_hyst_area >= min_detection_ratio),
                        "samples_per_half": int(samples_per_half),
                        "pulse_width_ms": float(pulse_width_ms),
                        "pulse_width_counts": float(pulse_width_counts),
                        "up_threshold_v": float(up_threshold_v),
                        "down_threshold_v": float(effective_down_threshold_v),
                        "min_area_vs": float(effective_min_area_vs),
                        "refractory_ms": float(refractory_ms),
                        "ai_min_v": float(min(ai_samples)),
                        "ai_max_v": float(max(ai_samples)),
                    }
                    result["rows"].append(row)
                except Exception as exc:
                    result["errors"].append(f"{freq_hz} Hz failed: {exc}")
                    break
                finally:
                    try:
                        ul.stop_background(board_num, FunctionType.AOFUNCTION)
                    except Exception:
                        pass
                    try:
                        ul.stop_background(board_num, FunctionType.AIFUNCTION)
                    except Exception:
                        pass
                    ul.win_buf_free(ao_mem)
                    ul.win_buf_free(ai_mem)

            if result["rows"]:
                passing_rows = [r for r in result["rows"] if r["pass_ratio"]]
                result["summary"] = {
                    "points": len(result["rows"]),
                    "target_detection_ratio": float(min_detection_ratio),
                    "max_frequency_measured_hz": max(r["frequency_hz"] for r in result["rows"]),
                    "max_frequency_meeting_ratio_hz": (
                        max(r["frequency_hz"] for r in passing_rows) if passing_rows else 0.0
                    ),
                    "min_detection_ratio": min(r["detection_ratio"] for r in result["rows"]),
                    "max_detection_ratio": max(r["detection_ratio"] for r in result["rows"]),
                }
        finally:
            try:
                if ao_range is not None:
                    for channel in range(num_ao_chans):
                        ul.v_out(board_num, channel, ao_range, 0.0)
            except Exception:
                result["errors"].append("Warning: failed to return AO channel to 0.0V")
            ul.release_daq_device(board_num)
    except Exception as exc:
        result["errors"].append(str(exc))

    if result["rows"]:
        out_path = Path(csv_out) if csv_out else Path("reports") / (
            f"pulse_benchmark_ao{ao_channel}_ai{ai_channel}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        )
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with out_path.open("w", newline="", encoding="utf-8") as fp:
            writer = csv.DictWriter(
                fp,
                fieldnames=[
                    "frequency_hz",
                    "sample_rate_sps",
                    "detector_mode",
                    "cycles_expected",
                    "cycles_detected",
                    "detection_ratio",
                    "pass_ratio",
                    "cycles_detected_legacy",
                    "detection_ratio_legacy",
                    "pass_ratio_legacy",
                    "cycles_detected_hyst_area",
                    "detection_ratio_hyst_area",
                    "pass_ratio_hyst_area",
                    "samples_per_half",
                    "pulse_width_ms",
                    "pulse_width_counts",
                    "up_threshold_v",
                    "down_threshold_v",
                    "min_area_vs",
                    "refractory_ms",
                    "ai_min_v",
                    "ai_max_v",
                ],
            )
            writer.writeheader()
            for row in result["rows"]:
                writer.writerow(row)
        result["csv_path"] = str(out_path)

    return result


def run_mcc_sweep(
    ai_channel: int,
    ao_channel: int,
    points: list[float],
    tolerance: float,
    arm_output: bool,
    samples_per_point: int,
    settle_ms: int,
    csv_out: str | None,
) -> dict[str, Any]:
    configured_paths = configure_mcc_runtime_search_path()
    board_num = 0
    ao_range: Any | None = None
    result: dict[str, Any] = {
        "runtime_found": bool(find_mcc_runtime()),
        "runtime_paths": configured_paths,
        "errors": [],
        "rows": [],
        "csv_path": None,
        "summary": None,
    }

    if not arm_output:
        result["errors"].append("Sweep requested but output is not armed. Add --arm-output.")
        return result

    if samples_per_point <= 0:
        result["errors"].append("samples-per-point must be greater than zero.")
        return result

    try:
        ul = import_module("mcculw.ul")
        DaqDeviceInfo = import_module("mcculw.device_info").DaqDeviceInfo
        InterfaceType = import_module("mcculw.enums").InterfaceType
    except (ImportError, OSError, AttributeError) as exc:
        result["errors"].append(f"mcculw import failed: {exc}")
        return result

    try:
        ul.ignore_instacal()
        devices = ul.get_daq_device_inventory(InterfaceType.ANY)
        if not devices:
            result["errors"].append("No MCC DAQ devices detected")
            return result

        ul.create_daq_device(board_num, devices[0])
        try:
            info = DaqDeviceInfo(board_num)
            ai_info = info.get_ai_info() if info.supports_analog_input else None
            ao_info = info.get_ao_info() if info.supports_analog_output else None

            if not ai_info or not ai_info.supported_ranges:
                result["errors"].append("Selected board does not expose AI ranges.")
                return result
            if not ao_info or not ao_info.supported_ranges:
                result["errors"].append("Selected board does not expose AO ranges.")
                return result

            ai_range = ai_info.supported_ranges[0]
            ao_range = ao_info.supported_ranges[0]
            num_ao_chans = int(getattr(ao_info, "num_chans", 0) or 0)

            for target in points:
                for channel in range(num_ao_chans):
                    if channel == ao_channel:
                        continue
                    ul.v_out(board_num, channel, ao_range, 0.0)
                ul.v_out(board_num, ao_channel, ao_range, target)
                if settle_ms > 0:
                    time.sleep(settle_ms / 1000.0)

                samples: list[float] = []
                for _ in range(samples_per_point):
                    samples.append(float(ul.v_in(board_num, ai_channel, ai_range)))

                measured_avg = mean(samples)
                error = measured_avg - target
                row = {
                    "target_voltage": target,
                    "measured_avg": measured_avg,
                    "measured_min": min(samples),
                    "measured_max": max(samples),
                    "error": error,
                    "abs_error": abs(error),
                    "tolerance": tolerance,
                    "passed": abs(error) <= tolerance,
                    "samples": samples_per_point,
                }
                result["rows"].append(row)

            if result["rows"]:
                abs_errors = [r["abs_error"] for r in result["rows"]]
                passed_count = sum(1 for r in result["rows"] if r["passed"])
                result["summary"] = {
                    "points": len(result["rows"]),
                    "passed": passed_count,
                    "failed": len(result["rows"]) - passed_count,
                    "max_abs_error": max(abs_errors),
                    "mean_abs_error": mean(abs_errors),
                }
        finally:
            try:
                if ao_range is not None:
                    if "num_ao_chans" in locals():
                        for channel in range(num_ao_chans):
                            ul.v_out(board_num, channel, ao_range, 0.0)
                    else:
                        ul.v_out(board_num, ao_channel, ao_range, 0.0)
            except (RuntimeError, OSError, ValueError, AttributeError):
                result["errors"].append("Warning: failed to return AO channel to 0.0V")
            ul.release_daq_device(board_num)

    except (RuntimeError, OSError, ValueError) as exc:
        result["errors"].append(str(exc))

    if result["rows"]:
        out_path = Path(csv_out) if csv_out else Path("reports") / (
            f"loopback_sweep_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        )
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with out_path.open("w", newline="", encoding="utf-8") as fp:
            writer = csv.DictWriter(
                fp,
                fieldnames=[
                    "target_voltage",
                    "measured_avg",
                    "measured_min",
                    "measured_max",
                    "error",
                    "abs_error",
                    "tolerance",
                    "passed",
                    "samples",
                ],
            )
            writer.writeheader()
            for row in result["rows"]:
                writer.writerow(row)
        result["csv_path"] = str(out_path)

    return result


def probe_ni() -> dict[str, Any]:
    result: dict[str, Any] = {"devices": [], "errors": []}
    nidaq_error_types: tuple[type[BaseException], ...] = (RuntimeError, OSError, AttributeError)
    try:
        nidaqmx = import_module("nidaqmx")
        nidaqmx_errors = import_module("nidaqmx.errors")
        daq_error = getattr(nidaqmx_errors, "DaqError", RuntimeError)
        daq_not_found_error = getattr(nidaqmx_errors, "DaqNotFoundError", RuntimeError)
        nidaq_error_types = (daq_error, daq_not_found_error, RuntimeError, OSError, AttributeError)
    except (ImportError, OSError, AttributeError) as exc:
        result["errors"].append(str(exc))
        return result

    try:
        system = nidaqmx.system.System.local()
        for dev in system.devices:
            result["devices"].append(
                {
                    "name": dev.name,
                    "product_type": dev.product_type,
                    "serial": dev.dev_serial_num,
                }
            )
    except nidaq_error_types as exc:
        result["errors"].append(str(exc))
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description="Probe MCC and NI DAQ interfaces.")
    parser.add_argument("--ai-read", action="store_true", help="Attempt one AI read from channel 0 by default.")
    parser.add_argument("--ai-channel", type=int, default=0, help="AI channel for optional read.")
    parser.add_argument("--loopback", action="store_true", help="Run AO to AI loopback test on selected channels.")
    parser.add_argument("--ao-channel", type=int, default=0, help="AO channel for loopback test.")
    parser.add_argument("--target-voltage", type=float, default=1.0, help="Target AO voltage for loopback test.")
    parser.add_argument("--tolerance", type=float, default=0.25, help="Allowed error in volts for loopback pass/fail.")
    parser.add_argument("--arm-output", action="store_true", help="Required safety flag to allow AO write operations.")
    parser.add_argument("--sweep", action="store_true", help="Run multi-point AO to AI verification sweep.")
    parser.add_argument(
        "--points",
        type=str,
        default="0.5,1.0,2.0,5.0",
        help="Comma-separated target voltage setpoints for sweep mode.",
    )
    parser.add_argument(
        "--samples-per-point",
        type=int,
        default=5,
        help="Number of AI samples to average for each sweep point.",
    )
    parser.add_argument("--settle-ms", type=int, default=150, help="Settle delay after AO write at each sweep point.")
    parser.add_argument("--csv-out", type=str, default=None, help="Optional CSV output path for sweep results.")
    parser.add_argument("--scan-ai-map", action="store_true", help="Map one AO channel against all or selected AI channels.")
    parser.add_argument(
        "--scan-ai-channels",
        type=str,
        default="all",
        help="Comma-separated AI channels to scan, or 'all'.",
    )
    parser.add_argument("--scan-low-voltage", type=float, default=0.0, help="Low AO command voltage for scan.")
    parser.add_argument("--scan-high-voltage", type=float, default=2.0, help="High AO command voltage for scan.")
    parser.add_argument(
        "--scan-samples-per-state",
        type=int,
        default=8,
        help="Number of AI samples at low and high states during scan.",
    )
    parser.add_argument(
        "--scan-settle-ms",
        type=int,
        default=150,
        help="Settle delay after each AO step during scan.",
    )
    parser.add_argument("--mod-test", action="store_true", help="Run square-wave modulation response test for RC filter checks.")
    parser.add_argument(
        "--mod-ai-channel",
        type=int,
        default=0,
        help="AI channel for modulation response measurement.",
    )
    parser.add_argument(
        "--mod-frequencies",
        type=str,
        default="0.5,1,2,5,10,20",
        help="Comma-separated modulation frequencies in Hz.",
    )
    parser.add_argument("--mod-low-voltage", type=float, default=0.0, help="Low AO command voltage for modulation test.")
    parser.add_argument("--mod-high-voltage", type=float, default=2.0, help="High AO command voltage for modulation test.")
    parser.add_argument("--mod-cycles", type=int, default=8, help="Square-wave cycles per frequency.")
    parser.add_argument(
        "--mod-max-software-hz",
        type=float,
        default=50.0,
        help="Recommended max frequency for software-timed modulation before warnings/skip.",
    )
    parser.add_argument(
        "--mod-force-high-freq",
        action="store_true",
        help="Force modulation frequencies above --mod-max-software-hz.",
    )
    parser.add_argument("--mod-csv-out", type=str, default=None, help="Optional CSV output path for modulation results.")
    parser.add_argument("--mod-hw-test", action="store_true", help="Run hardware-timed AO/AI modulation test.")
    parser.add_argument(
        "--mod-hw-frequencies",
        type=str,
        default="100,200,500,1000,2000,5000,10000",
        help="Comma-separated hardware-mode modulation frequencies in Hz.",
    )
    parser.add_argument("--mod-hw-cycles", type=int, default=20, help="Hardware-mode square-wave cycles per frequency.")
    parser.add_argument(
        "--mod-hw-samples-per-half",
        type=int,
        default=8,
        help="Hardware-mode samples per half-cycle.",
    )
    parser.add_argument(
        "--mod-hw-timeout-s",
        type=float,
        default=5.0,
        help="Per-frequency timeout in seconds for hardware mode.",
    )
    parser.add_argument("--mod-hw-csv-out", type=str, default=None, help="Optional CSV output path for hardware-mode results.")
    parser.add_argument("--mod-hw-find-max", action="store_true", help="Automatically search for maximum hardware-mode frequency.")
    parser.add_argument("--mod-hw-start-hz", type=float, default=100.0, help="Start frequency for hardware max search.")
    parser.add_argument("--mod-hw-max-hz", type=float, default=100000.0, help="Upper frequency limit for hardware max search.")
    parser.add_argument(
        "--mod-hw-step-multiplier",
        type=float,
        default=1.5,
        help="Frequency multiplier per step in hardware max search.",
    )
    parser.add_argument(
        "--mod-hw-map-ai",
        action="store_true",
        help="Map hardware-mode performance across multiple AI channels.",
    )
    parser.add_argument(
        "--mod-hw-map-ai-channels",
        type=str,
        default="0,1,2,3,4,5,6,7,8",
        help="Comma-separated AI channels for hardware performance map.",
    )
    parser.add_argument(
        "--mod-hw-map-summary-csv-out",
        type=str,
        default=None,
        help="Optional summary CSV output path for AI channel hardware map.",
    )
    parser.add_argument(
        "--mod-hw-map-interactive",
        action="store_true",
        help="Pause and prompt before each AI channel so operator can move AO jumper.",
    )
    parser.add_argument("--pulse-benchmark", action="store_true", help="Run hardware-timed pulse detection benchmark.")
    parser.add_argument(
        "--pulse-frequencies",
        type=str,
        default="5,10,20,50,100,200,500,1000,2000,5000",
        help="Comma-separated pulse frequencies in Hz for pulse benchmark.",
    )
    parser.add_argument(
        "--pulse-cycles",
        type=int,
        default=200,
        help="Square-wave cycles per frequency in pulse benchmark.",
    )
    parser.add_argument(
        "--pulse-samples-per-half",
        type=int,
        default=16,
        help="Hardware samples per half-cycle for pulse benchmark.",
    )
    parser.add_argument(
        "--pulse-timeout-s",
        type=float,
        default=8.0,
        help="Per-frequency timeout in seconds for pulse benchmark.",
    )
    parser.add_argument(
        "--pulse-up-threshold",
        type=float,
        default=1.0,
        help="Voltage threshold used by pulse detection algorithm.",
    )
    parser.add_argument(
        "--pulse-width-ms",
        type=float,
        default=2.5,
        help="Pulse width threshold in milliseconds for pulse detection algorithm.",
    )
    parser.add_argument(
        "--pulse-min-detect-ratio",
        type=float,
        default=0.99,
        help="Minimum detected/expected ratio to consider a frequency passing.",
    )
    parser.add_argument(
        "--pulse-detector",
        type=str,
        choices=["legacy", "hysteresis-area", "both"],
        default="legacy",
        help="Pulse detector mode: legacy width gate, hysteresis-area, or both (report both while preserving legacy pass metric).",
    )
    parser.add_argument(
        "--pulse-down-threshold",
        type=float,
        default=None,
        help="Lower hysteresis threshold in volts (default: 60% of pulse-up-threshold).",
    )
    parser.add_argument(
        "--pulse-min-area-vs",
        type=float,
        default=None,
        help="Minimum pulse area (V*s) for hysteresis-area detector (default auto-derived from width threshold).",
    )
    parser.add_argument(
        "--pulse-refractory-ms",
        type=float,
        default=0.2,
        help="Minimum spacing after a detected pulse for hysteresis-area detector in milliseconds.",
    )
    parser.add_argument(
        "--pulse-csv-out",
        type=str,
        default=None,
        help="Optional CSV output path for pulse benchmark results.",
    )
    args = parser.parse_args()

    print("== Hardware Probe ==")
    print(f"Python: {sys.executable}")

    mcc = probe_mcc(
        ai_read=args.ai_read,
        ai_channel=args.ai_channel,
        do_loopback=args.loopback,
        ao_channel=args.ao_channel,
        target_voltage=args.target_voltage,
        tolerance=args.tolerance,
        arm_output=args.arm_output,
    )
    print("\n[MCC]")
    print(f"Runtime found: {mcc.get('runtime_found')}")
    if mcc.get("runtime_paths"):
        print("Runtime paths:")
        for runtime_path in mcc["runtime_paths"]:
            print(f" - {runtime_path}")
    print(f"Devices: {len(mcc.get('devices', []))}")
    for dev in mcc.get("devices", []):
        print(f" - {dev['index']}: {dev['product_name']} uid={dev['unique_id']} pid={dev['product_id']}")
    if mcc.get("selected_board"):
        sb = mcc["selected_board"]
        print(
            "Selected board: "
            f"{sb['product_name']} uid={sb['unique_id']} "
            f"AI={sb['supports_ai']} AO={sb['supports_ao']} "
            f"AIch={sb['num_ai_chans']} AOch={sb['num_ao_chans']}"
        )
    if mcc.get("ai_sample"):
        sample = mcc["ai_sample"]
        print(f"AI sample: ch={sample['channel']} range={sample['range']} volts={sample['volts']}")
    if mcc.get("loopback"):
        loopback = mcc["loopback"]
        status = "PASS" if loopback["passed"] else "FAIL"
        print(
            "Loopback "
            f"{status}: AO{loopback['ao_channel']} -> AI{loopback['ai_channel']} "
            f"target={loopback['target_voltage']}V measured={loopback['measured_voltage']}V "
            f"tol={loopback['tolerance']}V"
        )
    for err in mcc.get("errors", []):
        print(f"MCC error: {err}")

    if args.sweep:
        try:
            points = parse_points(args.points)
        except ValueError as exc:
            print(f"\n[Sweep]\nError: {exc}")
            return 2

        sweep = run_mcc_sweep(
            ai_channel=args.ai_channel,
            ao_channel=args.ao_channel,
            points=points,
            tolerance=args.tolerance,
            arm_output=args.arm_output,
            samples_per_point=args.samples_per_point,
            settle_ms=args.settle_ms,
            csv_out=args.csv_out,
        )
        print("\n[Sweep]")
        for err in sweep.get("errors", []):
            print(f"Sweep error: {err}")
        for row in sweep.get("rows", []):
            status = "PASS" if row["passed"] else "FAIL"
            print(
                f"{status}: target={row['target_voltage']}V avg={row['measured_avg']:.6f}V "
                f"err={row['error']:.6f}V tol={row['tolerance']}V"
            )
        if sweep.get("summary"):
            summary = sweep["summary"]
            print(
                f"Summary: points={summary['points']} passed={summary['passed']} failed={summary['failed']} "
                f"max_abs_error={summary['max_abs_error']:.6f}V mean_abs_error={summary['mean_abs_error']:.6f}V"
            )
        if sweep.get("csv_path"):
            print(f"CSV: {sweep['csv_path']}")

    if args.scan_ai_map:
        try:
            scan_channels = parse_channel_list(args.scan_ai_channels)
        except ValueError as exc:
            print(f"\n[AI Scan]\nError: {exc}")
            return 2

        scan = run_mcc_ai_scan(
            ao_channel=args.ao_channel,
            ai_channels=scan_channels,
            low_voltage=args.scan_low_voltage,
            high_voltage=args.scan_high_voltage,
            samples_per_state=args.scan_samples_per_state,
            settle_ms=args.scan_settle_ms,
            arm_output=args.arm_output,
            csv_out=args.csv_out,
        )
        print("\n[AI Scan]")
        for err in scan.get("errors", []):
            print(f"AI scan error: {err}")
        for row in sorted(scan.get("rows", []), key=lambda r: r["rank"]):
            print(
                f"rank={row['rank']:02d} AO{row['ao_channel']}->AI{row['ai_channel']} "
                f"step={row['measured_step_v']:.6f}V gain={row['gain']:.6f} "
                f"(low={row['low_avg_v']:.6f}V high={row['high_avg_v']:.6f}V)"
            )
        if scan.get("summary"):
            summary = scan["summary"]
            print(
                "Summary: "
                f"channels={summary['channels_tested']} "
                f"best_ai=AI{summary['best_ai_channel']} "
                f"best_gain={summary['best_gain']:.6f} "
                f"best_step={summary['best_measured_step_v']:.6f}V"
            )
        if scan.get("csv_path"):
            print(f"CSV: {scan['csv_path']}")

    if args.mod_test:
        try:
            modulation_freqs = parse_frequencies(args.mod_frequencies)
        except ValueError as exc:
            print(f"\n[Modulation]\nError: {exc}")
            return 2

        modulation = run_mcc_modulation_test(
            ao_channel=args.ao_channel,
            ai_channel=args.mod_ai_channel,
            low_voltage=args.mod_low_voltage,
            high_voltage=args.mod_high_voltage,
            frequencies_hz=modulation_freqs,
            cycles_per_freq=args.mod_cycles,
            arm_output=args.arm_output,
            max_software_hz=args.mod_max_software_hz,
            force_high_freq=args.mod_force_high_freq,
            csv_out=args.mod_csv_out,
        )
        print("\n[Modulation]")
        for err in modulation.get("errors", []):
            print(f"Modulation error: {err}")
        for row in modulation.get("rows", []):
            print(
                f"f={row['frequency_hz']:.3f}Hz AO{row['ao_channel']}->AI{row['ai_channel']} "
                f"gain={row['gain']:.6f} norm={row['normalized_gain']:.6f} "
                f"pp={row['measured_pp_v']:.6f}V"
            )
        if modulation.get("summary"):
            summary = modulation["summary"]
            print(
                f"Summary: points={summary['points']} min_gain={summary['min_gain']:.6f} "
                f"max_gain={summary['max_gain']:.6f}"
            )
        if modulation.get("csv_path"):
            print(f"CSV: {modulation['csv_path']}")

    if args.mod_hw_test or args.mod_hw_find_max:
        if args.mod_hw_find_max:
            hw = run_mcc_hw_modulation_find_max(
                ao_channel=args.ao_channel,
                ai_channel=args.mod_ai_channel,
                low_voltage=args.mod_low_voltage,
                high_voltage=args.mod_high_voltage,
                start_hz=args.mod_hw_start_hz,
                max_hz=args.mod_hw_max_hz,
                multiplier=args.mod_hw_step_multiplier,
                cycles_per_freq=args.mod_hw_cycles,
                samples_per_half=args.mod_hw_samples_per_half,
                point_timeout_s=args.mod_hw_timeout_s,
                arm_output=args.arm_output,
                csv_out=args.mod_hw_csv_out,
            )
            print("\n[HW Modulation Find Max]")
        else:
            try:
                hw_freqs = parse_frequencies(args.mod_hw_frequencies)
            except ValueError as exc:
                print(f"\n[HW Modulation]\nError: {exc}")
                return 2

            hw = run_mcc_hw_modulation_test(
                ao_channel=args.ao_channel,
                ai_channel=args.mod_ai_channel,
                low_voltage=args.mod_low_voltage,
                high_voltage=args.mod_high_voltage,
                frequencies_hz=hw_freqs,
                cycles_per_freq=args.mod_hw_cycles,
                samples_per_half=args.mod_hw_samples_per_half,
                point_timeout_s=args.mod_hw_timeout_s,
                arm_output=args.arm_output,
                csv_out=args.mod_hw_csv_out,
            )
            print("\n[HW Modulation]")

        for err in hw.get("errors", []):
            print(f"HW modulation error: {err}")
        for row in hw.get("rows", []):
            print(
                f"f={row['frequency_hz']:.3f}Hz sr={row['sample_rate_sps']}S/s "
                f"gain={row['gain']:.6f} norm={row['normalized_gain']:.6f} "
                f"pp={row['measured_pp_v']:.6f}V"
            )
        if hw.get("summary"):
            summary = hw["summary"]
            print(
                f"Summary: points={summary['points']} max_frequency_hz={summary['max_frequency_hz']:.3f} "
                f"min_gain={summary['min_gain']:.6f} max_gain={summary['max_gain']:.6f}"
            )
        if hw.get("find_max"):
            fm = hw["find_max"]
            print(f"Max successful frequency: {fm['max_success_hz']:.3f} Hz")
        if hw.get("csv_path"):
            print(f"CSV: {hw['csv_path']}")

    if args.mod_hw_map_ai:
        try:
            map_ai_channels = parse_channel_list(args.mod_hw_map_ai_channels)
            map_freqs = parse_frequencies(args.mod_hw_frequencies)
        except ValueError as exc:
            print(f"\n[HW AI Map]\nError: {exc}")
            return 2

        hw_map = run_mcc_hw_map_ai_performance(
            ao_channel=args.ao_channel,
            ai_channels=map_ai_channels,
            low_voltage=args.mod_low_voltage,
            high_voltage=args.mod_high_voltage,
            frequencies_hz=map_freqs,
            cycles_per_freq=args.mod_hw_cycles,
            samples_per_half=args.mod_hw_samples_per_half,
            point_timeout_s=args.mod_hw_timeout_s,
            arm_output=args.arm_output,
            interactive_swap_prompt=args.mod_hw_map_interactive,
            summary_csv_out=args.mod_hw_map_summary_csv_out,
        )

        print("\n[HW AI Map]")
        for err in hw_map.get("errors", []):
            print(f"HW AI map error: {err}")
        for row in hw_map.get("rows", []):
            cutoff_text = "n/a" if row["cutoff_3db_hz"] is None else f"{row['cutoff_3db_hz']:.3f}"
            print(
                f"AO{row['ao_channel']}->AI{row['ai_channel']} status={row['status']} "
                f"points={row['points']} max_f={row['max_frequency_hz']:.3f}Hz "
                f"|gain0|={row['baseline_abs_gain']:.6f} |gain_max|={row['gain_at_max_abs']:.6f} "
                f"f_3db={cutoff_text}Hz"
            )
        if hw_map.get("summary_csv_path"):
            print(f"Summary CSV: {hw_map['summary_csv_path']}")

    if args.pulse_benchmark:
        try:
            pulse_freqs = parse_frequencies(args.pulse_frequencies)
        except ValueError as exc:
            print(f"\n[Pulse Benchmark]\nError: {exc}")
            return 2

        pulse = run_mcc_hw_pulse_benchmark(
            ao_channel=args.ao_channel,
            ai_channel=args.mod_ai_channel,
            low_voltage=args.mod_low_voltage,
            high_voltage=args.mod_high_voltage,
            frequencies_hz=pulse_freqs,
            cycles_per_freq=args.pulse_cycles,
            samples_per_half=args.pulse_samples_per_half,
            point_timeout_s=args.pulse_timeout_s,
            up_threshold_v=args.pulse_up_threshold,
            pulse_width_ms=args.pulse_width_ms,
            min_detection_ratio=args.pulse_min_detect_ratio,
            detector_mode=args.pulse_detector.replace("-", "_"),
            down_threshold_v=args.pulse_down_threshold,
            min_area_vs=args.pulse_min_area_vs,
            refractory_ms=args.pulse_refractory_ms,
            arm_output=args.arm_output,
            csv_out=args.pulse_csv_out,
        )

        print("\n[Pulse Benchmark]")
        for err in pulse.get("errors", []):
            print(f"Pulse benchmark error: {err}")
        for row in pulse.get("rows", []):
            status = "PASS" if row["pass_ratio"] else "FAIL"
            print(
                f"{status}: f={row['frequency_hz']:.3f}Hz sr={row['sample_rate_sps']}S/s "
                f"det={row['cycles_detected']}/{row['cycles_expected']} "
                f"ratio={row['detection_ratio']:.3f} "
                f"thr={row['up_threshold_v']:.3f}V pw={row['pulse_width_ms']:.3f}ms"
            )
            if row.get("detector_mode") == "both":
                print(
                    "  compare: "
                    f"legacy={row['cycles_detected_legacy']}/{row['cycles_expected']} "
                    f"({row['detection_ratio_legacy']:.3f}) "
                    f"hyst_area={row['cycles_detected_hyst_area']}/{row['cycles_expected']} "
                    f"({row['detection_ratio_hyst_area']:.3f})"
                )
        if pulse.get("summary"):
            summary = pulse["summary"]
            print(
                f"Summary: points={summary['points']} target_ratio={summary['target_detection_ratio']:.3f} "
                f"max_measured_f={summary['max_frequency_measured_hz']:.3f}Hz "
                f"max_pass_f={summary['max_frequency_meeting_ratio_hz']:.3f}Hz "
                f"ratio_range=[{summary['min_detection_ratio']:.3f}, {summary['max_detection_ratio']:.3f}]"
            )
        if pulse.get("csv_path"):
            print(f"CSV: {pulse['csv_path']}")

    ni = probe_ni()
    print("\n[NI-DAQmx]")
    print(f"Devices: {len(ni.get('devices', []))}")
    for dev in ni.get("devices", []):
        print(f" - {dev['name']} type={dev['product_type']} serial={dev['serial']}")
    for err in ni.get("errors", []):
        print(f"NI error: {err}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
