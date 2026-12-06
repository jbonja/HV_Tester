import argparse
from datetime import datetime
from pathlib import Path

from build_pre_machine_report import build_report
from manual_pre_machine_suite import parse_ai_channels, parse_freqs, run_suite


def parse_points(text: str) -> list[float]:
    values: list[float] = []
    for token in text.split(","):
        t = token.strip()
        if not t:
            continue
        values.append(float(t))
    if not values:
        raise ValueError("No DC points specified")
    return values


def parse_channel_set(text: str) -> set[int]:
    out: set[int] = set()
    for token in text.split(","):
        t = token.strip()
        if not t:
            continue
        out.add(int(t))
    return out


def extract_timestamp_from_summary(path: str) -> str:
    stem = Path(path).stem
    prefix = "pre_machine_dc_summary_"
    if not stem.startswith(prefix):
        return datetime.now().strftime("%Y%m%d_%H%M%S")
    return stem[len(prefix) :]


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Automated bench workflow: prompted wiring checks, data capture, "
            "and consolidated PDF archive report."
        )
    )
    parser.add_argument("--ao-channel", type=int, default=1, help="AO channel to drive for all tests.")
    parser.add_argument("--ai-channels", type=str, default="0,1,2,3,4,5,6,7", help="AI channels to validate.")
    parser.add_argument(
        "--frequencies",
        type=str,
        default="500,1000,2000,5000,10000,15000,20000,30000,40000,50000",
        help="Hardware response frequencies in Hz.",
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
    parser.add_argument(
        "--no-interactive",
        action="store_true",
        help="Disable prompt pauses before each AI channel (not recommended for manual jumper moves).",
    )

    parser.add_argument("--reports-dir", default="reports", help="Reports directory path.")
    parser.add_argument("--dc-max-abs-error-v", type=float, default=0.010, help="Pass threshold for max DC abs error.")
    parser.add_argument("--dc-max-failed-points", type=int, default=0, help="Allowed DC failed points across all channels.")
    parser.add_argument("--crosstalk-max-db", type=float, default=-40.0, help="Pass threshold for worst-case crosstalk (max dB).")
    parser.add_argument("--min-usable-bandwidth-hz", type=float, default=1000.0, help="Minimum required usable bandwidth per RC channel.")
    parser.add_argument(
        "--bandwidth-ratio-threshold",
        type=float,
        default=0.707,
        help="Gain ratio threshold used to determine usable bandwidth.",
    )
    parser.add_argument(
        "--cap-only-channels",
        type=str,
        default="8",
        help="Comma-separated AI channels that are cap-only/coax and excluded from RC pass/fail checks.",
    )

    args = parser.parse_args()

    ai_channels = parse_ai_channels(args.ai_channels)
    frequencies_hz = parse_freqs(args.frequencies)
    pulse_frequencies_hz = parse_freqs(args.pulse_frequencies)
    dc_points = parse_points(args.dc_points)

    print("== Bench Validation + Archive ==")
    print(f"AO channel: {args.ao_channel}")
    print(f"AI channels: {ai_channels}")
    print(f"Interactive prompts: {not args.no_interactive}")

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
        interactive=not args.no_interactive,
    )

    timestamp = extract_timestamp_from_summary(outputs["dc_summary_csv"])
    reports_dir = Path(args.reports_dir).resolve()

    pdf_path = build_report(
        reports_dir=reports_dir,
        timestamp=timestamp,
        dc_max_abs_error_v=args.dc_max_abs_error_v,
        dc_max_failed_points=args.dc_max_failed_points,
        crosstalk_max_db=args.crosstalk_max_db,
        min_usable_bandwidth_hz=args.min_usable_bandwidth_hz,
        bandwidth_ratio_threshold=args.bandwidth_ratio_threshold,
        cap_only_channels=parse_channel_set(args.cap_only_channels),
    )

    print("\nOutputs:")
    print(f"- DC summary: {outputs['dc_summary_csv']}")
    print(f"- Channel summary: {outputs['channel_summary_csv']}")
    print(f"- Crosstalk detail: {outputs['crosstalk_csv']}")
    if "pulse_summary_csv" in outputs:
        print(f"- Pulse summary: {outputs['pulse_summary_csv']}")
    print(f"- PDF report: {pdf_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
