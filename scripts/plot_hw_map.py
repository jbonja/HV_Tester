import argparse
import csv
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List


@dataclass
class ChannelTrace:
    ai_channel: int
    frequency_hz: List[float]
    gain: List[float]
    abs_gain: List[float]
    norm_db: List[float]


def _safe_db_ratio(value: float, reference: float) -> float:
    if reference == 0.0 or value == 0.0:
        return -120.0
    import math

    return 20.0 * math.log10(abs(value) / abs(reference))


def load_summary(summary_csv: Path) -> List[Dict[str, str]]:
    with summary_csv.open("r", encoding="utf-8", newline="") as fp:
        return list(csv.DictReader(fp))


def load_trace(detail_csv: Path, ai_channel: int) -> ChannelTrace:
    frequency_hz: List[float] = []
    gain: List[float] = []
    abs_gain: List[float] = []

    with detail_csv.open("r", encoding="utf-8", newline="") as fp:
        reader = csv.DictReader(fp)
        for row in reader:
            g = float(row["gain"])
            frequency_hz.append(float(row["frequency_hz"]))
            gain.append(g)
            abs_gain.append(abs(g))

    reference = abs_gain[0] if abs_gain else 1.0
    norm_db = [_safe_db_ratio(v, reference) for v in abs_gain]

    return ChannelTrace(
        ai_channel=ai_channel,
        frequency_hz=frequency_hz,
        gain=gain,
        abs_gain=abs_gain,
        norm_db=norm_db,
    )


def plot_traces(traces: List[ChannelTrace], out_png: Path) -> None:
    try:
        import matplotlib.pyplot as plt
    except ImportError as exc:
        raise RuntimeError(
            "matplotlib is required for plotting. Install with: pip install matplotlib"
        ) from exc

    fig, axes = plt.subplots(2, 1, figsize=(11, 10), sharex=True)

    for trace in sorted(traces, key=lambda t: t.ai_channel):
        label = f"AI{trace.ai_channel}"
        axes[0].plot(trace.frequency_hz, trace.abs_gain, marker="o", linewidth=1.5, label=label)
        axes[1].plot(trace.frequency_hz, trace.norm_db, marker="o", linewidth=1.5, label=label)

    axes[0].set_xscale("log")
    axes[0].set_yscale("log")
    axes[0].set_ylabel("|Gain| (V/V)")
    axes[0].set_title("Frequency Response by Channel")
    axes[0].grid(True, which="both", linestyle="--", alpha=0.4)
    axes[0].legend(ncol=3, fontsize=9)

    axes[1].set_xscale("log")
    axes[1].set_ylabel("Normalized Magnitude (dB)")
    axes[1].set_xlabel("Frequency (Hz)")
    axes[1].set_title("Normalized to First Frequency Point per Channel")
    axes[1].grid(True, which="both", linestyle="--", alpha=0.4)
    axes[1].axhline(-3.0, color="red", linestyle=":", linewidth=1.2, label="-3 dB")

    fig.tight_layout()
    out_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_png, dpi=160)
    plt.close(fig)


def build_plot(summary_csv: Path, out_png: Path) -> Path:
    rows = load_summary(summary_csv)
    traces: List[ChannelTrace] = []

    for row in rows:
        status = row.get("status", "")
        detail = row.get("detail_csv_path", "")
        ai_channel = int(row["ai_channel"])
        if status != "ok" or not detail:
            continue

        detail_path = (summary_csv.parent.parent / detail.replace("\\", "/")).resolve()
        if not detail_path.exists():
            continue
        traces.append(load_trace(detail_path, ai_channel))

    if not traces:
        raise RuntimeError("No channel traces found to plot.")

    plot_traces(traces, out_png)
    return out_png


def main() -> int:
    parser = argparse.ArgumentParser(description="Plot HW AI map frequency response per channel.")
    parser.add_argument("--summary-csv", required=True, help="Path to hw_map_summary_*.csv")
    parser.add_argument("--out-png", default=None, help="Optional output image path")
    args = parser.parse_args()

    summary_csv = Path(args.summary_csv).resolve()
    if not summary_csv.exists():
        raise SystemExit(f"Summary CSV not found: {summary_csv}")

    if args.out_png:
        out_png = Path(args.out_png).resolve()
    else:
        stem = summary_csv.stem.replace("hw_map_summary", "hw_map_plot")
        out_png = summary_csv.with_name(f"{stem}.png")

    plotted = build_plot(summary_csv, out_png)
    print(f"Plot written: {plotted}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
