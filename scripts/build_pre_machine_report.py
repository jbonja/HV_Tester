import argparse
import csv
from pathlib import Path
from statistics import mean

import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages


def _read_csv_rows(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8", newline="") as fp:
        return list(csv.DictReader(fp))


def _find_latest_timestamp(reports_dir: Path) -> str:
    candidates = sorted(reports_dir.glob("pre_machine_channel_summary_*.csv"))
    if not candidates:
        raise FileNotFoundError("No pre_machine_channel_summary_*.csv files found in reports directory")
    latest = candidates[-1]
    return latest.stem.split("pre_machine_channel_summary_", 1)[1]


def _to_float(row: dict[str, str], key: str, default: float = 0.0) -> float:
    text = row.get(key, "")
    if text is None or text == "":
        return default
    return float(text)


def _to_int(row: dict[str, str], key: str, default: int = 0) -> int:
    text = row.get(key, "")
    if text is None or text == "":
        return default
    return int(float(text))


def _parse_channel_set(text: str) -> set[int]:
    out: set[int] = set()
    for token in text.split(","):
        t = token.strip()
        if not t:
            continue
        out.add(int(t))
    return out


def _build_active_curves(reports_dir: Path, channel_rows: list[dict[str, str]]) -> dict[int, tuple[list[float], list[float]]]:
    curves: dict[int, tuple[list[float], list[float]]] = {}
    for row in channel_rows:
        ai = _to_int(row, "active_ai")
        csv_path = row.get("active_csv_path", "").replace("\\", "/")
        if not csv_path:
            continue
        detail_path = (reports_dir.parent / csv_path).resolve()
        if not detail_path.exists():
            continue
        drows = _read_csv_rows(detail_path)
        freqs = [_to_float(r, "frequency_hz") for r in drows]
        gains = [abs(_to_float(r, "gain")) for r in drows]
        curves[ai] = (freqs, gains)
    return curves


def _build_crosstalk_matrix(crosstalk_rows: list[dict[str, str]]) -> tuple[list[int], list[list[float]]]:
    channels = sorted({int(row["active_ai"]) for row in crosstalk_rows} | {int(row["victim_ai"]) for row in crosstalk_rows})
    index = {ch: i for i, ch in enumerate(channels)}
    size = len(channels)
    matrix = [[float("nan") for _ in range(size)] for _ in range(size)]

    grouped: dict[tuple[int, int], list[float]] = {}
    for row in crosstalk_rows:
        a = int(row["active_ai"])
        v = int(row["victim_ai"])
        val = float(row["crosstalk_db"])
        grouped.setdefault((a, v), []).append(val)

    for (a, v), values in grouped.items():
        # Worst-case crosstalk is highest (least negative) dB value.
        matrix[index[a]][index[v]] = max(values)

    return channels, matrix


def _render_text_page(pdf: PdfPages, title: str, lines: list[str]) -> None:
    fig, ax = plt.subplots(figsize=(11, 8.5))
    ax.axis("off")
    ax.text(0.01, 0.98, title, fontsize=18, fontweight="bold", va="top")
    y = 0.92
    for line in lines:
        ax.text(0.01, y, line, fontsize=11, va="top", family="monospace")
        y -= 0.035
        if y < 0.05:
            break
    pdf.savefig(fig, bbox_inches="tight")
    plt.close(fig)


def _render_dc_bar(pdf: PdfPages, dc_rows: list[dict[str, str]]) -> None:
    channels = [_to_int(r, "ai_channel") for r in dc_rows]
    max_err = [_to_float(r, "max_abs_error") for r in dc_rows]
    mean_err = [_to_float(r, "mean_abs_error") for r in dc_rows]

    fig, ax = plt.subplots(figsize=(11, 6.5))
    x = list(range(len(channels)))
    ax.bar([i - 0.2 for i in x], max_err, width=0.4, label="Max Abs Error (V)")
    ax.bar([i + 0.2 for i in x], mean_err, width=0.4, label="Mean Abs Error (V)")
    ax.set_xticks(x)
    ax.set_xticklabels([f"AI{ch}" for ch in channels])
    ax.set_ylabel("Error (V)")
    ax.set_title("DC Sweep Error by Channel")
    ax.grid(True, axis="y", linestyle="--", alpha=0.35)
    ax.legend()
    pdf.savefig(fig, bbox_inches="tight")
    plt.close(fig)


def _render_active_curves(pdf: PdfPages, curves: dict[int, tuple[list[float], list[float]]]) -> None:
    fig, ax = plt.subplots(figsize=(11, 6.5))
    for ai, (freqs, gains) in sorted(curves.items()):
        ax.plot(freqs, gains, marker="o", linewidth=1.5, label=f"AI{ai}")
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("Frequency (Hz)")
    ax.set_ylabel("|Gain| (V/V)")
    ax.set_title("Active Channel Frequency Response")
    ax.grid(True, which="both", linestyle="--", alpha=0.35)
    ax.legend(ncol=3, fontsize=9)
    pdf.savefig(fig, bbox_inches="tight")
    plt.close(fig)


def _render_pulse_curves(pdf: PdfPages, pulse_curves: dict[int, tuple[list[float], list[float]]]) -> None:
    fig, ax = plt.subplots(figsize=(11, 6.5))
    for ai, (freqs, ratios) in sorted(pulse_curves.items()):
        ax.plot(freqs, ratios, marker="o", linewidth=1.5, label=f"AI{ai}")
    ax.set_xscale("log")
    ax.set_xlabel("Frequency (Hz)")
    ax.set_ylabel("Detection Ratio")
    ax.set_ylim(-0.02, 1.05)
    ax.set_title("Pulse Detection Ratio by Frequency")
    ax.grid(True, which="both", linestyle="--", alpha=0.35)
    ax.legend(ncol=3, fontsize=9)
    pdf.savefig(fig, bbox_inches="tight")
    plt.close(fig)


def _render_crosstalk_heatmap(pdf: PdfPages, channels: list[int], matrix: list[list[float]]) -> None:
    import numpy as np

    data = np.array(matrix, dtype=float)
    # Clamp display range for readability; positive values indicate invalid/phase-artifact conditions.
    vmin, vmax = -120.0, 0.0

    fig, ax = plt.subplots(figsize=(10.5, 8.0))
    im = ax.imshow(data, cmap="viridis", vmin=vmin, vmax=vmax)
    ax.set_xticks(range(len(channels)))
    ax.set_yticks(range(len(channels)))
    ax.set_xticklabels([f"AI{c}" for c in channels], rotation=45, ha="right")
    ax.set_yticklabels([f"AI{c}" for c in channels])
    ax.set_xlabel("Victim Channel")
    ax.set_ylabel("Active Channel")
    ax.set_title("Worst-Case Crosstalk (dB, max across frequency)")

    for i in range(len(channels)):
        for j in range(len(channels)):
            val = data[i, j]
            text = "-" if np.isnan(val) else f"{val:.1f}"
            ax.text(j, i, text, ha="center", va="center", fontsize=7, color="white")

    cbar = fig.colorbar(im, ax=ax)
    cbar.set_label("Crosstalk (dB)")
    pdf.savefig(fig, bbox_inches="tight")
    plt.close(fig)


def _compute_usable_bandwidth_hz(
    curves: dict[int, tuple[list[float], list[float]]],
    ratio_threshold: float,
) -> dict[int, float]:
    usable: dict[int, float] = {}
    for ai, (freqs, gains) in curves.items():
        if not freqs or not gains:
            usable[ai] = 0.0
            continue
        baseline = gains[0] if gains[0] > 0 else 0.0
        if baseline <= 0.0:
            usable[ai] = 0.0
            continue
        cutoff = 0.0
        for f, g in zip(freqs, gains):
            if (g / baseline) >= ratio_threshold:
                cutoff = float(f)
        usable[ai] = cutoff
    return usable


def _build_pulse_curves(
    reports_dir: Path,
    pulse_rows: list[dict[str, str]],
) -> dict[int, tuple[list[float], list[float]]]:
    curves: dict[int, tuple[list[float], list[float]]] = {}
    for row in pulse_rows:
        ai = _to_int(row, "ai_channel")
        csv_path = row.get("pulse_csv_path", "").replace("\\", "/")
        if not csv_path:
            continue
        detail_path = (reports_dir.parent / csv_path).resolve()
        if not detail_path.exists():
            continue
        drows = _read_csv_rows(detail_path)
        freqs = [_to_float(r, "frequency_hz") for r in drows]
        ratios = [_to_float(r, "detection_ratio") for r in drows]
        curves[ai] = (freqs, ratios)
    return curves


def build_report(
    reports_dir: Path,
    timestamp: str | None,
    dc_max_abs_error_v: float,
    dc_max_failed_points: int,
    crosstalk_max_db: float,
    min_usable_bandwidth_hz: float,
    bandwidth_ratio_threshold: float,
    cap_only_channels: set[int],
) -> Path:
    ts = timestamp or _find_latest_timestamp(reports_dir)

    dc_summary = reports_dir / f"pre_machine_dc_summary_{ts}.csv"
    channel_summary = reports_dir / f"pre_machine_channel_summary_{ts}.csv"
    crosstalk_detail = reports_dir / f"pre_machine_crosstalk_{ts}.csv"
    pulse_summary = reports_dir / f"pre_machine_pulse_summary_{ts}.csv"

    for required in (dc_summary, channel_summary, crosstalk_detail):
        if not required.exists():
            raise FileNotFoundError(f"Missing required input: {required}")

    dc_rows = _read_csv_rows(dc_summary)
    channel_rows = _read_csv_rows(channel_summary)
    crosstalk_rows = _read_csv_rows(crosstalk_detail)
    pulse_rows = _read_csv_rows(pulse_summary) if pulse_summary.exists() else []

    curves = _build_active_curves(reports_dir, channel_rows)
    pulse_curves = _build_pulse_curves(reports_dir, pulse_rows)
    chs, xtalk_matrix = _build_crosstalk_matrix(crosstalk_rows)

    dc_pass = sum(_to_int(r, "passed") for r in dc_rows)
    dc_total = sum(_to_int(r, "points") for r in dc_rows)
    mean_dc_error = mean(_to_float(r, "mean_abs_error") for r in dc_rows) if dc_rows else 0.0
    max_dc_error = max((_to_float(r, "max_abs_error") for r in dc_rows), default=0.0)
    total_dc_failed = sum(_to_int(r, "failed") for r in dc_rows)

    worst_xtalk = max((_to_float(r, "crosstalk_db") for r in crosstalk_rows), default=float("nan"))
    usable_bw = _compute_usable_bandwidth_hz(curves, bandwidth_ratio_threshold)
    rc_channels = sorted([ch for ch in usable_bw if ch not in cap_only_channels])
    cap_channels = sorted([ch for ch in usable_bw if ch in cap_only_channels])
    min_usable_bw = min((usable_bw[ch] for ch in rc_channels), default=0.0)

    checks = [
        (
            "DC max abs error",
            f"<= {dc_max_abs_error_v:.6f} V",
            f"{max_dc_error:.6f} V",
            max_dc_error <= dc_max_abs_error_v,
        ),
        (
            "DC failed points",
            f"<= {dc_max_failed_points}",
            str(total_dc_failed),
            total_dc_failed <= dc_max_failed_points,
        ),
        (
            "Worst crosstalk",
            f"<= {crosstalk_max_db:.3f} dB",
            f"{worst_xtalk:.3f} dB",
            worst_xtalk <= crosstalk_max_db,
        ),
        (
            "Min usable bandwidth (RC channels)",
            f">= {min_usable_bandwidth_hz:.1f} Hz",
            f"{min_usable_bw:.1f} Hz",
            min_usable_bw >= min_usable_bandwidth_hz,
        ),
    ]
    overall_pass = all(item[3] for item in checks)

    executive_lines = [
        f"Run timestamp: {ts}",
        f"Overall result: {'PASS' if overall_pass else 'FAIL'}",
        "",
        "Criteria:",
    ]
    for name, criterion, measured, passed in checks:
        status = "PASS" if passed else "FAIL"
        executive_lines.append(f"- {name:20s} {status:4s}  criterion {criterion:>14s}  measured {measured}")

    executive_lines.extend(
        [
            "",
            f"Channels tested: {len(channel_rows)}",
            f"DC points passed/total: {dc_pass}/{dc_total}",
            f"Mean DC abs error: {mean_dc_error:.6f} V",
            f"Worst-case crosstalk (max dB): {worst_xtalk:.3f} dB",
            "",
            "Per-channel usable bandwidth (Hz, based on gain ratio threshold):",
        ]
    )
    for ai in sorted(usable_bw):
        suffix = " [CAP-ONLY/COAX]" if ai in cap_only_channels else ""
        executive_lines.append(f"- AI{ai}: {usable_bw[ai]:.1f} Hz{suffix}")

    if cap_channels:
        executive_lines.extend(
            [
                "",
                "Cap-only channels are excluded from RC pass/fail criteria:",
                "- They may not follow the same resistor+capacitor transfer function assumptions.",
                f"- Excluded channels: {', '.join('AI'+str(ch) for ch in cap_channels)}",
            ]
        )

    if pulse_rows:
        pulse_target = _to_float(pulse_rows[0], "target_detection_ratio", 0.0)
        pulse_worst_ratio = min((_to_float(r, "min_detection_ratio", 1.0) for r in pulse_rows), default=1.0)
        pulse_best_pass_hz = min(
            (_to_float(r, "max_frequency_meeting_ratio_hz", 0.0) for r in pulse_rows),
            default=0.0,
        )
        executive_lines.extend(
            [
                "",
                "Pulse benchmark summary:",
                f"- Target detection ratio: {pulse_target:.3f}",
                f"- Worst channel min ratio: {pulse_worst_ratio:.3f}",
                f"- Minimum max-pass frequency across channels: {pulse_best_pass_hz:.1f} Hz",
            ]
        )

    lines = [
        f"Run timestamp: {ts}",
        f"Channels tested: {len(channel_rows)}",
        f"DC points passed/total: {dc_pass}/{dc_total}",
        f"Mean DC abs error: {mean_dc_error:.6f} V",
        f"Worst-case crosstalk (max dB): {worst_xtalk:.3f} dB",
        "",
        "Interpretation notes:",
        "- More negative crosstalk dB is better isolation.",
        "- Positive crosstalk dB values usually indicate phase/timing artifacts when active signal amplitude collapses.",
        "- Validate suspect points with lower-frequency spot checks and wiring review.",
    ]

    if pulse_rows:
        lines.extend(
            [
                "",
                "Pulse benchmark notes:",
                "- Detection ratio is detected/expected pulse count at each frequency.",
                "- Ratios near 1.0 indicate robust detection margin.",
            ]
        )

    out_pdf = reports_dir / f"pre_machine_report_{ts}.pdf"
    with PdfPages(out_pdf) as pdf:
        _render_text_page(pdf, "Executive Pass/Fail Summary", executive_lines)
        _render_text_page(pdf, "Pre-Machine Validation Report", lines)
        _render_dc_bar(pdf, dc_rows)
        if curves:
            _render_active_curves(pdf, curves)
        if pulse_curves:
            _render_pulse_curves(pdf, pulse_curves)
        if chs:
            _render_crosstalk_heatmap(pdf, chs, xtalk_matrix)

    return out_pdf


def main() -> int:
    parser = argparse.ArgumentParser(description="Build consolidated PDF report for pre-machine validation outputs.")
    parser.add_argument("--reports-dir", default="reports", help="Reports directory path.")
    parser.add_argument("--timestamp", default=None, help="Run timestamp suffix, e.g. 20261206_132002.")
    parser.add_argument("--dc-max-abs-error-v", type=float, default=0.010, help="Pass threshold for max DC abs error.")
    parser.add_argument("--dc-max-failed-points", type=int, default=0, help="Allowed DC failed points across all channels.")
    parser.add_argument("--crosstalk-max-db", type=float, default=-40.0, help="Pass threshold for worst-case crosstalk (max dB).")
    parser.add_argument("--min-usable-bandwidth-hz", type=float, default=1000.0, help="Minimum required usable bandwidth per channel.")
    parser.add_argument(
        "--bandwidth-ratio-threshold",
        type=float,
        default=0.707,
        help="Gain ratio threshold used to determine usable bandwidth per channel.",
    )
    parser.add_argument(
        "--cap-only-channels",
        type=str,
        default="8",
        help="Comma-separated AI channels that are cap-only/coax and should be excluded from RC pass/fail checks.",
    )
    args = parser.parse_args()

    reports_dir = Path(args.reports_dir).resolve()
    out_pdf = build_report(
        reports_dir=reports_dir,
        timestamp=args.timestamp,
        dc_max_abs_error_v=args.dc_max_abs_error_v,
        dc_max_failed_points=args.dc_max_failed_points,
        crosstalk_max_db=args.crosstalk_max_db,
        min_usable_bandwidth_hz=args.min_usable_bandwidth_hz,
        bandwidth_ratio_threshold=args.bandwidth_ratio_threshold,
        cap_only_channels=_parse_channel_set(args.cap_only_channels),
    )
    print(f"PDF written: {out_pdf}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
