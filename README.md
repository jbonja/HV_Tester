# HV Tester

Python-based instrument control GUI for Windows 11 deployment.

## Goals
- Provide a desktop GUI for high-voltage tester workflows.
- Use MCC USB DAQ hardware as the active control interface.
- Package a distributable Windows executable with PyInstaller.
- Use Tkinter for native desktop UI compatibility.

## Hardware Direction
- Legacy DT/PCI hardware is deprecated for active development.
- Legacy source is retained only as behavior reference during migration.
- New runtime implementation targets MCC Universal Library on Windows.
- See docs/legacy_reference.md for reference pointers.

## GUI Strategy
- Primary mode is legacy-parity-first: labels, workflow, and defaults are matched to the legacy Win95 application as closely as practical.
- Changes that materially improve safety (for example explicit AO arming) are retained even when they differ from legacy behavior.

## Quick Start
1. Create and activate a virtual environment.
2. Install dependencies:
   ```powershell
   pip install -r requirements.txt
   ```
3. Run the app:
   ```powershell
   python -m hv_tester_gui.main
   ```

## Project Layout
- `src/hv_tester_gui/`: application package
- `tests/`: test suite
- `scripts/build.ps1`: Windows packaging helper

## Packaging for Windows
Run:
```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\build.ps1
```
Output executable is produced in `dist/`.

## Hardware Driver Prerequisites
- For MCC USB boards (such as USB-2627 / USB-1608G), install the MCC software package from the vendor download portal so the Universal Library runtime (for example `cbw64.dll`) is present.
- For NI boards, install NI-DAQmx runtime.

## Hardware Interface Probe
Use the probe script to validate whether Python can see your DAQ runtime and connected hardware:

```powershell
python .\scripts\hw_probe.py
```

Optional single analog input read (read-only):

```powershell
python .\scripts\hw_probe.py --ai-read --ai-channel 0
```

Controlled AO loopback test (requires explicit arm flag):

```powershell
python .\scripts\hw_probe.py --loopback --ao-channel 0 --ai-channel 0 --target-voltage 1.0 --tolerance 0.25 --arm-output
```

Automated multi-point verification sweep with CSV report:

```powershell
python .\scripts\hw_probe.py --sweep --ao-channel 0 --ai-channel 0 --points 0.5,1.0,2.0,5.0 --tolerance 0.05 --samples-per-point 10 --arm-output
```

Optional explicit output file path:

```powershell
python .\scripts\hw_probe.py --sweep --csv-out .\reports\verification.csv --arm-output
```

The GUI includes the same safety model for AO writes:
- Enable AO writes checkbox must be selected.
- Arm phrase must be set to ARM.

## Pulse Benchmark Modes
The hardware pulse benchmark now supports two detector paths:
- `legacy`: original width-over-threshold logic.
- `hysteresis-area`: dual-threshold detector with area gate for short pulse recovery.
- `both`: runs both detectors on the same captured waveform and reports side-by-side results.

Run a direct comparison on one channel:

```powershell
python .\scripts\hw_probe.py --pulse-benchmark --arm-output --ao-channel 1 --mod-ai-channel 0 --mod-low-voltage 0.0 --mod-high-voltage 2.0 --pulse-frequencies 50,100,150,200,250,300,350,400,450,500 --pulse-cycles 40 --pulse-samples-per-half 16 --pulse-up-threshold 1.0 --pulse-width-ms 2.5 --pulse-min-detect-ratio 0.99 --pulse-detector both --pulse-refractory-ms 0.2
```

Run the full prompted bench suite with both detectors enabled:

```powershell
python .\scripts\run_bench_archive.py --pulse-enabled --pulse-detector both --pulse-refractory-ms 0.2
```

Optional tuning flags for `hysteresis-area` mode:
- `--pulse-down-threshold`
- `--pulse-min-area-vs`
- `--pulse-refractory-ms`

## GUI Pulse Detector Toggle
In Engineering mode (`Ctrl+Shift+E`), the DAQ panel includes a `Pulse detector` selector:
- `Legacy`: existing width-over-threshold counting.
- `Hysteresis + Area`: dual-threshold area counting for short or narrow pulses.

Legacy remains the default. Select the detector before pressing `Start`; `Update Values` is not required separately, because the selection is applied when a run starts.

## Git Remote
Repository is intended to sync with:
- `https://github.com/jbonja/HV_Tester.git`
