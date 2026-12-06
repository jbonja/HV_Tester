import argparse
import csv
import math
from datetime import datetime
from pathlib import Path
from typing import Any

from hw_probe import run_mcc_hw_modulation_test, run_mcc_hw_pulse_benchmark, run_mcc_sweep


def parse_ai_channels(text: str) -> list[int]:
    channels: list[int] = []
    for token in text.split(","):
        t = token.strip()
        if not t:
            continue
        channels.append(int(t))
    if not channels:
        raise ValueError("No AI channels specified")
    return channels


def parse_freqs(text: str) -> list[float]:
    values: list[float] = []
    for token in text.split(","):
        t = token.strip()
        if not t:
            continue
        val = float(t)
        if val <= 0.0:
            raise ValueError("Frequencies must be > 0")
        values.append(val)
    if not values:
        raise ValueError("No frequencies specified")
    return sorted(values)


def _rows_by_freq(rows: list[dict[str, Any]]) -> dict[float, dict[str, Any]]:
    out: dict[float, dict[str, Any]] = {}
    for row in rows:
        out[float(row["frequency_hz"])] = row
    return out


def _safe_xtalk_db(victim_abs_gain: float, active_abs_gain: float) -> float:
    if victim_abs_gain <= 0.0 or active_abs_gain <= 0.0:
        return -120.0
    return 20.0 * math.log10(victim_abs_gain / active_abs_gain)


def run_suite(
    ao_channel: int,
    ai_channels: list[int],
    frequencies_hz: list[float],
    dc_points: list[float],
    dc_tolerance: float,
    dc_samples_per_point: int,
    dc_settle_ms: int,
    hw_cycles: int,
    hw_samples_per_half: int,
    hw_timeout_s: float,
    pulse_enabled: bool,
    pulse_frequencies_hz: list[float],
    pulse_cycles: int,
    pulse_samples_per_half: int,
    pulse_timeout_s: float,
    pulse_up_threshold_v: float,
    pulse_width_ms: float,
    pulse_min_detect_ratio: float,
    pulse_detector: str,
    pulse_down_threshold_v: float | None,
    pulse_min_area_vs: float | None,
    pulse_refractory_ms: float,
    interactive: bool,
) -> dict[str, str]:
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    reports_dir = Path("reports")
    reports_dir.mkdir(parents=True, exist_ok=True)

    dc_summary_csv = reports_dir / f"pre_machine_dc_summary_{timestamp}.csv"
    channel_summary_csv = reports_dir / f"pre_machine_channel_summary_{timestamp}.csv"
    crosstalk_csv = reports_dir / f"pre_machine_crosstalk_{timestamp}.csv"
    pulse_summary_csv = reports_dir / f"pre_machine_pulse_summary_{timestamp}.csv"

    dc_summary_rows: list[dict[str, Any]] = []
    channel_summary_rows: list[dict[str, Any]] = []
    crosstalk_rows: list[dict[str, Any]] = []
    pulse_summary_rows: list[dict[str, Any]] = []

    for active_ai in ai_channels:
        if interactive:
            print(
                "\n[Prompt] Move jumper now: "
                f"AO{ao_channel} -> AI{active_ai}. "
                "Press Enter to run this channel or type q then Enter to stop."
            )
            response = input("Continue? ").strip().lower()
            if response in {"q", "quit", "stop", "x"}:
                print("Operator requested stop.")
                break

        print(f"\n[Channel AI{active_ai}] Running DC sweep...")
        dc_csv = reports_dir / f"pre_machine_dc_ao{ao_channel}_ai{active_ai}_{timestamp}.csv"
        dc = run_mcc_sweep(
            ai_channel=active_ai,
            ao_channel=ao_channel,
            points=dc_points,
            tolerance=dc_tolerance,
            arm_output=True,
            samples_per_point=dc_samples_per_point,
            settle_ms=dc_settle_ms,
            csv_out=str(dc_csv),
        )

        dc_errors = "; ".join(dc.get("errors", []))
        dc_summary = dc.get("summary") or {}
        dc_summary_rows.append(
            {
                "ao_channel": ao_channel,
                "ai_channel": active_ai,
                "status": "ok" if not dc_errors else "error",
                "points": dc_summary.get("points", 0),
                "passed": dc_summary.get("passed", 0),
                "failed": dc_summary.get("failed", 0),
                "max_abs_error": dc_summary.get("max_abs_error", ""),
                "mean_abs_error": dc_summary.get("mean_abs_error", ""),
                "csv_path": str(dc.get("csv_path") or dc_csv),
                "errors": dc_errors,
            }
        )

        print(f"[Channel AI{active_ai}] Running active frequency sweep...")
        active_csv = reports_dir / f"pre_machine_active_ao{ao_channel}_ai{active_ai}_{timestamp}.csv"
        active_resp = run_mcc_hw_modulation_test(
            ao_channel=ao_channel,
            ai_channel=active_ai,
            low_voltage=0.0,
            high_voltage=2.0,
            frequencies_hz=frequencies_hz,
            cycles_per_freq=hw_cycles,
            samples_per_half=hw_samples_per_half,
            point_timeout_s=hw_timeout_s,
            arm_output=True,
            csv_out=str(active_csv),
        )

        active_rows = active_resp.get("rows", [])
        active_by_freq = _rows_by_freq(active_rows)
        active_errors = "; ".join(active_resp.get("errors", []))
        active_summary = active_resp.get("summary") or {}

        worst_xtalk_db: float | None = None
        worst_xtalk_victim: int | None = None

        for victim_ai in ai_channels:
            if victim_ai == active_ai:
                continue

            victim_csv = reports_dir / f"pre_machine_victim_ao{ao_channel}_active{active_ai}_victim{victim_ai}_{timestamp}.csv"
            victim_resp = run_mcc_hw_modulation_test(
                ao_channel=ao_channel,
                ai_channel=victim_ai,
                low_voltage=0.0,
                high_voltage=2.0,
                frequencies_hz=frequencies_hz,
                cycles_per_freq=hw_cycles,
                samples_per_half=hw_samples_per_half,
                point_timeout_s=hw_timeout_s,
                arm_output=True,
                csv_out=str(victim_csv),
            )
            victim_rows = victim_resp.get("rows", [])
            victim_by_freq = _rows_by_freq(victim_rows)

            for freq in frequencies_hz:
                a_row = active_by_freq.get(freq)
                v_row = victim_by_freq.get(freq)
                if not a_row or not v_row:
                    continue

                active_abs_gain = abs(float(a_row["gain"]))
                victim_abs_gain = abs(float(v_row["gain"]))
                xtalk_db = _safe_xtalk_db(victim_abs_gain, active_abs_gain)

                crosstalk_rows.append(
                    {
                        "ao_channel": ao_channel,
                        "active_ai": active_ai,
                        "victim_ai": victim_ai,
                        "frequency_hz": freq,
                        "active_abs_gain": active_abs_gain,
                        "victim_abs_gain": victim_abs_gain,
                        "crosstalk_db": xtalk_db,
                    }
                )

                if worst_xtalk_db is None or xtalk_db > worst_xtalk_db:
                    worst_xtalk_db = xtalk_db
                    worst_xtalk_victim = victim_ai

        channel_summary_rows.append(
            {
                "ao_channel": ao_channel,
                "active_ai": active_ai,
                "status": "ok" if not active_errors else "error",
                "points": active_summary.get("points", 0),
                "max_frequency_hz": active_summary.get("max_frequency_hz", ""),
                "min_gain": active_summary.get("min_gain", ""),
                "max_gain": active_summary.get("max_gain", ""),
                "worst_crosstalk_db": "" if worst_xtalk_db is None else worst_xtalk_db,
                "worst_crosstalk_victim_ai": "" if worst_xtalk_victim is None else worst_xtalk_victim,
                "active_csv_path": str(active_resp.get("csv_path") or active_csv),
                "errors": active_errors,
            }
        )

        if pulse_enabled:
            print(f"[Channel AI{active_ai}] Running pulse benchmark...")
            pulse_csv = reports_dir / f"pre_machine_pulse_ao{ao_channel}_ai{active_ai}_{timestamp}.csv"
            pulse_resp = run_mcc_hw_pulse_benchmark(
                ao_channel=ao_channel,
                ai_channel=active_ai,
                low_voltage=0.0,
                high_voltage=2.0,
                frequencies_hz=pulse_frequencies_hz,
                cycles_per_freq=pulse_cycles,
                samples_per_half=pulse_samples_per_half,
                point_timeout_s=pulse_timeout_s,
                up_threshold_v=pulse_up_threshold_v,
                pulse_width_ms=pulse_width_ms,
                min_detection_ratio=pulse_min_detect_ratio,
                detector_mode=pulse_detector,
                down_threshold_v=pulse_down_threshold_v,
                min_area_vs=pulse_min_area_vs,
                refractory_ms=pulse_refractory_ms,
                arm_output=True,
                csv_out=str(pulse_csv),
            )

            pulse_rows = pulse_resp.get("rows", [])
            pulse_errors = "; ".join(pulse_resp.get("errors", []))
            pulse_summary = pulse_resp.get("summary") or {}

            pulse_summary_rows.append(
                {
                    "ao_channel": ao_channel,
                    "ai_channel": active_ai,
                    "status": "ok" if not pulse_errors else "error",
                    "points": pulse_summary.get("points", 0),
                    "target_detection_ratio": pulse_summary.get("target_detection_ratio", ""),
                    "detector_mode": pulse_detector,
                    "max_frequency_measured_hz": pulse_summary.get("max_frequency_measured_hz", ""),
                    "max_frequency_meeting_ratio_hz": pulse_summary.get("max_frequency_meeting_ratio_hz", ""),
                    "min_detection_ratio": pulse_summary.get("min_detection_ratio", ""),
                    "max_detection_ratio": pulse_summary.get("max_detection_ratio", ""),
                    "pulse_csv_path": str(pulse_resp.get("csv_path") or pulse_csv),
                    "errors": pulse_errors,
                }
            )

    with dc_summary_csv.open("w", newline="", encoding="utf-8") as fp:
        writer = csv.DictWriter(
            fp,
            fieldnames=[
                "ao_channel",
                "ai_channel",
                "status",
                "points",
                "passed",
                "failed",
                "max_abs_error",
                "mean_abs_error",
                "csv_path",
                "errors",
            ],
        )
        writer.writeheader()
        writer.writerows(dc_summary_rows)

    with channel_summary_csv.open("w", newline="", encoding="utf-8") as fp:
        writer = csv.DictWriter(
            fp,
            fieldnames=[
                "ao_channel",
                "active_ai",
                "status",
                "points",
                "max_frequency_hz",
                "min_gain",
                "max_gain",
                "worst_crosstalk_db",
                "worst_crosstalk_victim_ai",
                "active_csv_path",
                "errors",
            ],
        )
        writer.writeheader()
        writer.writerows(channel_summary_rows)

    with crosstalk_csv.open("w", newline="", encoding="utf-8") as fp:
        writer = csv.DictWriter(
            fp,
            fieldnames=[
                "ao_channel",
                "active_ai",
                "victim_ai",
                "frequency_hz",
                "active_abs_gain",
                "victim_abs_gain",
                "crosstalk_db",
            ],
        )
        writer.writeheader()
        writer.writerows(crosstalk_rows)

    if pulse_summary_rows:
        with pulse_summary_csv.open("w", newline="", encoding="utf-8") as fp:
            writer = csv.DictWriter(
                fp,
                fieldnames=[
                    "ao_channel",
                    "ai_channel",
                    "status",
                    "points",
                    "target_detection_ratio",
                    "detector_mode",
                    "max_frequency_measured_hz",
                    "max_frequency_meeting_ratio_hz",
                    "min_detection_ratio",
                    "max_detection_ratio",
                    "pulse_csv_path",
                    "errors",
                ],
            )
            writer.writeheader()
            writer.writerows(pulse_summary_rows)

    outputs = {
        "dc_summary_csv": str(dc_summary_csv),
        "channel_summary_csv": str(channel_summary_csv),
        "crosstalk_csv": str(crosstalk_csv),
    }
    if pulse_summary_rows:
        outputs["pulse_summary_csv"] = str(pulse_summary_csv)
    return outputs


def main() -> int:
    parser = argparse.ArgumentParser(description="Interactive pre-machine validation suite (steps 3-5).")
    parser.add_argument("--ao-channel", type=int, default=1, help="AO channel to drive for all tests.")
    parser.add_argument("--ai-channels", type=str, default="0,1,2,3,4,5,6,7,8", help="Active AI channels list.")
    parser.add_argument(
        "--frequencies",
        type=str,
        default="500,1000,2000,5000,10000,15000,20000,30000,40000,50000",
        help="Hardware test frequencies in Hz.",
    )
    parser.add_argument("--dc-points", type=str, default="0,1,2", help="DC sweep points in volts.")
    parser.add_argument("--dc-tolerance", type=float, default=0.25, help="DC sweep tolerance in volts.")
    parser.add_argument("--dc-samples", type=int, default=10, help="Samples per DC point.")
    parser.add_argument("--dc-settle-ms", type=int, default=200, help="Settle time after AO step in ms.")
    parser.add_argument("--hw-cycles", type=int, default=20, help="Cycles per frequency in hardware mode.")
    parser.add_argument("--hw-samples-per-half", type=int, default=8, help="Samples per half-cycle.")
    parser.add_argument("--hw-timeout-s", type=float, default=5.0, help="Per-frequency timeout in seconds.")
    parser.add_argument("--pulse-enabled", action="store_true", help="Run pulse benchmark for each active channel.")
    parser.add_argument(
        "--pulse-frequencies",
        type=str,
        default="50,100,150,200,250,300,350,400,450,500",
        help="Pulse benchmark frequencies in Hz.",
    )
    parser.add_argument("--pulse-cycles", type=int, default=40, help="Pulse benchmark cycles per frequency.")
    parser.add_argument(
        "--pulse-samples-per-half",
        type=int,
        default=16,
        help="Pulse benchmark samples per half-cycle.",
    )
    parser.add_argument("--pulse-timeout-s", type=float, default=20.0, help="Pulse benchmark timeout per frequency.")
    parser.add_argument("--pulse-up-threshold", type=float, default=1.0, help="Pulse benchmark threshold in volts.")
    parser.add_argument("--pulse-width-ms", type=float, default=2.5, help="Pulse width threshold in ms.")
    parser.add_argument(
        "--pulse-detector",
        type=str,
        choices=["legacy", "hysteresis-area", "both"],
        default="legacy",
        help="Pulse detector mode for benchmark.",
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
        help="Minimum pulse area (V*s) for hysteresis-area detector.",
    )
    parser.add_argument(
        "--pulse-refractory-ms",
        type=float,
        default=0.2,
        help="Minimum spacing after a detected pulse for hysteresis-area detector in milliseconds.",
    )
    parser.add_argument(
        "--pulse-min-detect-ratio",
        type=float,
        default=0.99,
        help="Minimum pass ratio for pulse benchmark.",
    )
    parser.add_argument("--interactive", action="store_true", help="Prompt before each active AI channel run.")
    args = parser.parse_args()

    ai_channels = parse_ai_channels(args.ai_channels)
    frequencies_hz = parse_freqs(args.frequencies)
    pulse_frequencies_hz = parse_freqs(args.pulse_frequencies)
    dc_points = [float(x.strip()) for x in args.dc_points.split(",") if x.strip()]

    outputs = run_suite(
        ao_channel=args.ao_channel,
        ai_channels=ai_channels,
        frequencies_hz=frequencies_hz,
        dc_points=dc_points,
        dc_tolerance=args.dc_tolerance,
        dc_samples_per_point=args.dc_samples,
        dc_settle_ms=args.dc_settle_ms,
        hw_cycles=args.hw_cycles,
        hw_samples_per_half=args.hw_samples_per_half,
        hw_timeout_s=args.hw_timeout_s,
        pulse_enabled=args.pulse_enabled,
        pulse_frequencies_hz=pulse_frequencies_hz,
        pulse_cycles=args.pulse_cycles,
        pulse_samples_per_half=args.pulse_samples_per_half,
        pulse_timeout_s=args.pulse_timeout_s,
        pulse_up_threshold_v=args.pulse_up_threshold,
        pulse_width_ms=args.pulse_width_ms,
        pulse_min_detect_ratio=args.pulse_min_detect_ratio,
        pulse_detector=args.pulse_detector.replace("-", "_"),
        pulse_down_threshold_v=args.pulse_down_threshold,
        pulse_min_area_vs=args.pulse_min_area_vs,
        pulse_refractory_ms=args.pulse_refractory_ms,
        interactive=args.interactive,
    )

    print("\nSuite complete.")
    print(f"DC summary: {outputs['dc_summary_csv']}")
    print(f"Channel summary: {outputs['channel_summary_csv']}")
    print(f"Crosstalk detail: {outputs['crosstalk_csv']}")
    if "pulse_summary_csv" in outputs:
        print(f"Pulse summary: {outputs['pulse_summary_csv']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
