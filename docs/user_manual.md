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

## Defaults
- Calibrate HV defaults to **8333**. Present Voltage = monitor volts x Calibrate HV. The analog setpoint = commanded HV / Calibrate HV. Plant hardware, including the Bertan supply and the cabinet `Vo` / `Vi` pair, is described in [system/README.md](system/README.md). Matching that software scale to the as-built monitor remains a field check.
- Active stations default to **8** (AI0-AI7). The HV monitor defaults to **AI8**. Both are set in Engineering mode. The counts table still has 24 rows. Channels that are not on the board are not read.
- Hold (min) defaults to **15**. In auto mode the run stays at the ending voltage, the status bar counts down, then the output returns to 0 V and a Cycle complete dialog shows PASS or FAIL.
- Any count on any active station pauses the ramp for every station and holds the present voltage. The pause clears only after 10 consecutive seconds of zero new counts on every active station. A count during the 15-minute hold freezes the countdown; after the same 10-second clear, the countdown resumes from the frozen time. A hold-period count does not fail the run and does not reset the hold to zero. The run evaluates as PASS only when it reaches the ending voltage and the full hold completes.
- The SME-confirmed tank process, the implemented pause/hold/pass-fail rules, and the dated pre-fix controller audit are in [system/operating-process.md](system/operating-process.md) and [system/controller-audit.md](system/controller-audit.md).

## Output Safety
The analog output is written to 0 V when the app starts, before a run setpoint, on Stop, when a run completes, when a run errors, and when the window closes, before the DAQ is released. A commanded output above 3.0 V (about 25 kV at 8333) is refused unless Engineering mode has `AO limit override` checked. The hardware range is 0 V to 10 V.

## Saving Results
Save requires login. The saved file keeps the ending voltage, the hold duration, and the counts from the run, including after Stop clears those fields on screen. A finished run is also written automatically under `results/`.

The file name follows the work instruction: `PartNumber-BlockNumber-QuantityTested-YYYYMMDD`. Face Plate ID is used as the part number when the engineering Part number field is blank. Block Number and Qty Tested are on the main screen.

## Bench Check With HV Disconnected
With the high-voltage supply disconnected, measure the analog-output terminal with a scope or DMM:

- After the app starts, the terminal is 0 V.
- At end voltages of 17 kV, 20 kV, and 23 kV with Calibrate HV 8333, the terminal is about 2.041 V, 2.401 V, and 2.760 V.
- After Stop, after closing the app, and after unplugging and replugging the USB board and starting again, the terminal is 0 V.

## Notes
- Present Voltage is derived from the AI reading multiplied by Calibrate HV.
- Save requires successful login.
