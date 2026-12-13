# HV Tester User Manual

## Purpose
This application runs the face plate inspection workflow and stores settings in legacy-compatible `.dat` files.

## Main Workflow
1. Click Log In.
2. Enter credentials from `incom.pwd` (default is `incom xxxx` if file is created automatically).
3. Edit thresholds and timing values.
4. Click Update Values to validate inputs.
5. Click Start to begin a run.
6. Click Stop to end the run.
7. Use Save/Recall for `.dat` files.

## Screen Areas
- Top buttons: login, run controls, save/recall, clear IDs.
- Parameter section: voltage and threshold fields.
- Counts section: 24 channels with serial number, counts, counts/min, and bar graph.
- Ready bar: status strip at the bottom.

## Data File Compatibility
Saved files keep legacy variable order:
- `m_lowThreshold`
- `m_upThreshold`
- `m_period`
- `m_qPeriod`
- `m_voltIncr`
- `m_rateIncr`
- `m_qThresh`
- `m_startVoltage`
- `m_endVoltage`
- `m_calHV`

## Legacy vs Engineering Mode
- Legacy mode hides extra engineering controls.
- Press `Ctrl+Shift+E` or use View -> Toggle Engineering View to show DAQ engineering controls.

## DAQ Safety Controls (Engineering Mode)
Analog output writes are safety-gated:
- Enable AO writes must be checked.
- Arm phrase must be `ARM`.

## Pulse Benchmark Detector Modes
For bench validation scripts, pulse detection can run in three modes:
- `legacy`: width-over-threshold logic matching legacy behavior.
- `hysteresis-area`: dual-threshold detector with area gate for short pulses.
- `both`: evaluates both paths on the same captured waveform.

Example single-channel compare run:

```powershell
python .\scripts\hw_probe.py --pulse-benchmark --arm-output --ao-channel 1 --mod-ai-channel 0 --pulse-detector both
```

Example full archive run with both detectors:

```powershell
python .\scripts\run_bench_archive.py --pulse-enabled --pulse-detector both
```

Advanced tuning parameters for `hysteresis-area`:
- `--pulse-down-threshold`
- `--pulse-min-area-vs`
- `--pulse-refractory-ms`

## GUI Pulse Detector Selection
Open Engineering mode with `Ctrl+Shift+E`. The DAQ panel includes `Pulse detector`:
- `Legacy` is the original width-over-threshold counting method.
- `Hysteresis + Area` uses dual thresholds and area accumulation to improve detection of short pulses.

The default is `Legacy`. Select `Hysteresis + Area` before pressing `Start`.

## Notes
- Present Voltage is derived from AI reading multiplied by Calibrate HV.
- Save requires successful login.
