import argparse
import csv
import os
import sys
import time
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
