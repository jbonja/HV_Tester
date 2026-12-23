# HV Tester Deployment and Test Plan

## 1. Target Requirements

- Windows 11 x64.
- 64-bit Python is not required to run the packaged `HVTester.exe`.
- Administrator access for MCC InstaCal/Universal Library installation.
- One supported MCC USB DAQ board, such as USB-2627.
- MCC InstaCal/Universal Library runtime included in this package.
- The target must meet MCC and Windows hardware requirements.
- Network and security policy must allow the application and vendor drivers to run.

## 2. Package Contents

- `HVTester/` — packaged application folder.
- `Software/ICalUL/` — MCC InstaCal/Universal Library installer and documentation.
- `Scripts/Install-HVTester.ps1` — elevated installer for the MCC runtime and application files.
- `Scripts/Verify-HVTester.ps1` — post-install verification helper.
- `Docs/` — user documentation.
- `incom.pwd` — default password configuration, when present.

## 3. Pre-Deployment Checks

1. Verify the deployment machine is Windows 11 x64.
2. Confirm the MCC board model and firmware are supported by the bundled 2025 InstaCal/Universal Library package.
3. Disconnect unnecessary DAQ boards before testing.
4. Start with no analog output wiring that can energize hazardous equipment.
5. Record the target board resource name and board number.
6. Virus/security software should permit the installed MCC drivers and `HVTester.exe`.

## 4. Installation Procedure

1. Extract the deployment ZIP to a local folder.
2. Open PowerShell as Administrator.
3. Run:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\Scripts\Install-HVTester.ps1
```

The installer copies the application to `C:\Program Files\HV Tester` and attempts to install the bundled MCC MSI silently.

4. Reboot if prompted or if the MCC board is not detected after installation.
5. Connect the MCC board and allow Windows to load its drivers.
6. Open InstaCal and confirm that the board is detected and assigned the intended board number.

## 5. Post-Installation Verification

Run:

```powershell
.\Scripts\Verify-HVTester.ps1
```

The verification script reports Windows architecture, application presence, MCC MSI presence, Universal Library DLL discovery, and target board detection when PowerShell can access it.

## 6. Functional Test Cases

### FT-01 Application Launch

- Launch `HVTester.exe`.
- Verify the GUI appears without a missing DLL or runtime error.
- Verify the legacy interface loads.

Pass criteria: application remains open and responsive.

### FT-02 Board Detection

- Open Engineering mode with `Ctrl+Shift+E`.
- Set the board number and resource name.
- Use `Read AI` on a known safe channel.

Pass criteria: AI value is returned with no runtime error.

### FT-03 AO/AI Loopback

- Confirm physical loopback and voltage limits before energizing hardware.
- Leave `Enable AO writes` unchecked until wiring is verified.
- Enable output, enter `ARM`, set a low target, and run `Write AO` or `Run Loopback`.

Pass criteria: measured value matches target within the configured tolerance.

### FT-04 Legacy Pulse Detector

- Select `Legacy` in Engineering mode.
- Run a low-voltage known pulse source or AO/AI qualification waveform.
- Confirm counts are stable and false counts are acceptable.

Pass criteria: application reports cycles and counts without crashes or misses at qualified frequencies.

### FT-05 Hysteresis + Area Pulse Detector

- Select `Hysteresis + Area`.
- Repeat the same pulse source at short/narrow pulse settings.

Pass criteria: hysteresis/area mode recovers qualified short pulses while refractory behavior prevents duplicate counts.

### FT-06 User Workflow

- Test Log In, Log Out, Save, Recall, Clear IDs, Update Values, Start, and Stop.
- Exercise both 8-channel and 24-channel settings only within wired/qualified channel limits.

Pass criteria: no crashes, invalid states, or unintended analog output writes.

### FT-07 Safety Regression

- Confirm no AO output occurs unless `Enable AO writes` is checked.
- Confirm no AO output occurs unless Arm phrase is exactly `ARM`.
- Stop a run and confirm the analog output is 0 V and the worker has stopped.
- Close the application and confirm the analog output is 0 V before the DAQ session ends.

Pass criteria: all safety gates remain enforced and the output is 0 V after Stop and after close.

### FT-08 Clean Uninstall Readiness

- Record application and MCC runtime behavior after removal or reinstallation.
- Remove only the HV Tester application folder unless MCC software is no longer needed.
- MCC runtime removal should be done through Windows Apps or the vendor installer.

### FT-09 De-Energized AO Bench Check

Do this with the high-voltage supply disconnected. Put a scope or DMM on the analog-output terminal. No HV wiring is connected. Cabinet and tank hardware notes, including remaining `Vo` / `Vi` calibration checks, are in `docs/system/`.

- Start `HVTester.exe` and confirm the AO terminal is 0 V before any run.
- Confirm Calibrate HV is 8333, Hold (min) is 15, active stations are 8, and the monitor channel is AI8.
- Arm the output. At end voltages of 17 kV, 20 kV, and 23 kV, confirm the AO terminal is about 2.041 V, 2.401 V, and 2.760 V.
- Confirm a commanded output above 3.0 V is refused unless `AO limit override` is checked in Engineering mode.
- Press Stop and confirm the terminal is 0 V.
- Close the application and confirm the terminal is 0 V.
- Unplug the USB cable, plug it back in, start the application, and confirm the terminal is 0 V.
- Run a short armed cycle with a reduced Hold (min) only if a qualified person has approved that change for the bench. Confirm the status bar counts down, then the output returns to 0 V and Cycle complete is shown.
- Confirm the saved file name is `PartNumber-BlockNumber-QuantityTested-Date` and that `m_endVoltage`, `m_holdDuration`, and the counts are the run values rather than zeros cleared from the screen.

Pass criteria: AO is 0 V after start, Stop, close, and USB re-enumeration, and the 17-23 kV setpoints match 8333 V/V.

## 7. Regression Acceptance

- Automated tests pass.
- No Pylance source errors.
- Pulse detector toggle is visible in Engineering mode.
- Legacy remains the default detector.
- The packaged folder starts from `HVTester.exe`.
- The target board is detected by InstaCal and Read AI succeeds.
- AO writes are blocked until both safety controls are armed.
- Calibrate HV defaults to 8333, active stations default to 8, the monitor defaults to AI8, and Hold (min) defaults to 15.
- Stop, completion, and close drive the analog output to 0 V.
- No benchmark or test reports are included in Git or the deployment ZIP.

## 8. Rollback

1. Stop the HV Tester application.
2. Restore the previous `C:\Program Files\HV Tester` folder.
3. Restore the prior configuration and password file.
4. Reboot if vendor drivers were changed.
5. Re-run FT-01 through FT-03 before restoring high-voltage operation.
