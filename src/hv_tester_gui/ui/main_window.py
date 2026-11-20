from __future__ import annotations

import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox, scrolledtext, simpledialog, ttk

from hv_tester_gui.models.instrument import InstrumentConfig
from hv_tester_gui.services.instrument_service import InstrumentService


class MainWindow:
    def __init__(self) -> None:
        self.root = tk.Tk()
        self.root.title("Incom Version 3.6 - MCC Replacement")
        self.root.geometry("1160x780")

        self._instrument_service = InstrumentService()
        self._connected = False
        self._logged_in = False
        self._running = False
        self._start_dt = datetime.now()
        self._counts = [0 for _ in range(24)]
        self._counts_per_min = [0.0 for _ in range(24)]
        self._id_strings = ["" for _ in range(24)]
        self._strict_legacy_mode = True

        self._build_ui()
        self._set_editable(False)
        self._refresh_table()
        self._apply_screen_mode()
        self.root.bind("<Control-Shift-E>", self._toggle_engineering_view)

    def _build_ui(self) -> None:
        root_frame = tk.Frame(self.root, padx=10, pady=10)
        root_frame.pack(fill=tk.BOTH, expand=True)

        header = tk.Frame(root_frame)
        header.pack(fill=tk.X, pady=(0, 8))

        tk.Button(header, text="Log In", width=10, command=self._on_login).pack(side=tk.LEFT, padx=2)
        tk.Button(header, text="Log Out", width=10, command=self._on_logout).pack(side=tk.LEFT, padx=2)
        tk.Button(header, text="Update Values", width=12, command=self._on_update_values).pack(side=tk.LEFT, padx=2)
        tk.Button(header, text="Start", width=10, command=self._on_start).pack(side=tk.LEFT, padx=2)
        tk.Button(header, text="Stop", width=10, command=self._on_stop).pack(side=tk.LEFT, padx=2)
        tk.Button(header, text="Save", width=10, command=self._on_save).pack(side=tk.LEFT, padx=2)
        tk.Button(header, text="Recall", width=10, command=self._on_recall).pack(side=tk.LEFT, padx=2)
        tk.Button(header, text="Clear IDs", width=10, command=self._on_clear_ids).pack(side=tk.LEFT, padx=2)

        self.status_var = tk.StringVar(value="Logged out")
        tk.Label(header, textvariable=self.status_var, anchor="e").pack(side=tk.RIGHT)

        form = tk.Frame(root_frame)
        form.pack(fill=tk.X, pady=(0, 10))

        self.plate_var = tk.StringVar(value="")
        self.start_voltage_var = tk.StringVar(value="0")
        self.end_voltage_var = tk.StringVar(value="0")
        self.present_voltage_var = tk.StringVar(value="0")

        self.start_time_var = tk.StringVar(value="00:00:00")
        self.present_time_var = tk.StringVar(value="00:00:00")
        self.elapsed_time_var = tk.StringVar(value="00:00:00")

        self.up_thresh_var = tk.StringVar(value="3.5")
        self.low_thresh_var = tk.StringVar(value="2.5")
        self.period_var = tk.StringVar(value="600")
        self.volt_incr_var = tk.StringVar(value="500")
        self.rate_incr_var = tk.StringVar(value="100")
        self.q_thresh_var = tk.StringVar(value="2.5")
        self.q_period_var = tk.StringVar(value="10")
        self.cal_hv_var = tk.StringVar(value="83333")

        self.resource_var = tk.StringVar(value="MCC::USB-2627")
        self.board_num_var = tk.StringVar(value="0")
        self.allow_output_var = tk.BooleanVar(value=False)
        self.arm_phrase_var = tk.StringVar(value="")

        self.ai_channel_var = tk.StringVar(value="0")
        self.ao_channel_var = tk.StringVar(value="0")
        self.target_voltage_var = tk.StringVar(value="1.0")
        self.tolerance_var = tk.StringVar(value="0.25")

        self._param_entries: list[tk.Entry] = []

        self._add_labeled_entry(form, "Face Plate ID:", self.plate_var, 0, 0, 20)
        self._add_labeled_entry(form, "Starting Voltage:", self.start_voltage_var, 1, 0)
        self._add_labeled_entry(form, "End Voltage:", self.end_voltage_var, 2, 0)
        self._add_labeled_entry(form, "Present Voltage:", self.present_voltage_var, 3, 0, state="readonly")

        self._add_labeled_entry(form, "Start Time:", self.start_time_var, 1, 2, state="readonly")
        self._add_labeled_entry(form, "Present Time:", self.present_time_var, 2, 2, state="readonly")
        self._add_labeled_entry(form, "Elapsed Time:", self.elapsed_time_var, 3, 2, state="readonly")

        self._add_labeled_entry(form, "Upper Threshold (V):", self.up_thresh_var, 1, 4)
        self._add_labeled_entry(form, "Pulse Width (msec):", self.low_thresh_var, 2, 4)
        self._add_labeled_entry(form, "Period Length (s):", self.period_var, 3, 4)
        self._add_labeled_entry(form, "Voltage Increment:", self.volt_incr_var, 4, 0)
        self._add_labeled_entry(form, "Increase Rate (V/s):", self.rate_incr_var, 5, 0)
        self._add_labeled_entry(form, "Quiet Threshold (cnt/min):", self.q_thresh_var, 4, 4)
        self._add_labeled_entry(form, "Quiet Period (s):", self.q_period_var, 5, 4)
        self._add_labeled_entry(form, "Calibrate HV:", self.cal_hv_var, 5, 2)

        self._engineering_frame = ttk.LabelFrame(form, text="DAQ / Engineering")
        self._engineering_frame.grid(row=0, column=6, rowspan=6, padx=(10, 0), sticky="nsew")
        tk.Label(self._engineering_frame, text="Resource").grid(row=0, column=0, sticky="w", padx=6, pady=2)
        tk.Entry(self._engineering_frame, textvariable=self.resource_var, width=18).grid(row=0, column=1, padx=6, pady=2)
        tk.Label(self._engineering_frame, text="Board #").grid(row=1, column=0, sticky="w", padx=6, pady=2)
        tk.Entry(self._engineering_frame, textvariable=self.board_num_var, width=8).grid(
            row=1, column=1, padx=6, pady=2, sticky="w"
        )
        tk.Checkbutton(self._engineering_frame, text="Enable AO writes", variable=self.allow_output_var).grid(
            row=2, column=0, columnspan=2, sticky="w", padx=6, pady=2
        )
        tk.Label(self._engineering_frame, text="Arm phrase").grid(row=3, column=0, sticky="w", padx=6, pady=2)
        tk.Entry(self._engineering_frame, textvariable=self.arm_phrase_var, width=10).grid(
            row=3, column=1, padx=6, pady=2, sticky="w"
        )

        tk.Label(self._engineering_frame, text="AI ch").grid(row=4, column=0, sticky="w", padx=6, pady=2)
        tk.Entry(self._engineering_frame, textvariable=self.ai_channel_var, width=8).grid(
            row=4, column=1, padx=6, pady=2, sticky="w"
        )
        tk.Label(self._engineering_frame, text="AO ch").grid(row=5, column=0, sticky="w", padx=6, pady=2)
        tk.Entry(self._engineering_frame, textvariable=self.ao_channel_var, width=8).grid(
            row=5, column=1, padx=6, pady=2, sticky="w"
        )
        tk.Label(self._engineering_frame, text="Target V").grid(row=6, column=0, sticky="w", padx=6, pady=2)
        tk.Entry(self._engineering_frame, textvariable=self.target_voltage_var, width=8).grid(
            row=6, column=1, padx=6, pady=2, sticky="w"
        )
        tk.Label(self._engineering_frame, text="Tolerance").grid(row=7, column=0, sticky="w", padx=6, pady=2)
        tk.Entry(self._engineering_frame, textvariable=self.tolerance_var, width=8).grid(
            row=7, column=1, padx=6, pady=2, sticky="w"
        )

        tk.Button(self._engineering_frame, text="Read AI", width=14, command=self._read_ai).grid(
            row=8, column=0, columnspan=2, padx=6, pady=3
        )
        tk.Button(self._engineering_frame, text="Write AO", width=14, command=self._write_ao).grid(
            row=9, column=0, columnspan=2, padx=6, pady=3
        )
        tk.Button(self._engineering_frame, text="Run Loopback", width=14, command=self._run_loopback).grid(
            row=10, column=0, columnspan=2, padx=6, pady=3
        )

        table_frame = ttk.LabelFrame(root_frame, text="Counts")
        table_frame.pack(fill=tk.BOTH, expand=True)

        columns = ("cell", "counts", "counts_min", "id")
        self.table = ttk.Treeview(table_frame, columns=columns, show="headings", height=18)
        self.table.heading("cell", text="Cell #")
        self.table.heading("counts", text="Counts")
        self.table.heading("counts_min", text="Counts/min")
        self.table.heading("id", text="ID String")
        self.table.column("cell", width=70, anchor="center")
        self.table.column("counts", width=90, anchor="center")
        self.table.column("counts_min", width=110, anchor="center")
        self.table.column("id", width=260, anchor="w")
        self.table.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        scrollbar = ttk.Scrollbar(table_frame, orient=tk.VERTICAL, command=self.table.yview)
        self.table.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        id_edit = tk.Frame(root_frame)
        id_edit.pack(fill=tk.X, pady=(8, 0))
        self.id_row_var = tk.StringVar(value="1")
        self.id_text_var = tk.StringVar(value="")
        tk.Label(id_edit, text="Edit ID row").pack(side=tk.LEFT)
        tk.Entry(id_edit, textvariable=self.id_row_var, width=5).pack(side=tk.LEFT, padx=(6, 4))
        tk.Entry(id_edit, textvariable=self.id_text_var, width=50).pack(side=tk.LEFT, padx=(0, 4))
        tk.Button(id_edit, text="Apply ID", command=self._apply_id).pack(side=tk.LEFT)

        self._log_frame = tk.Frame(root_frame)
        self._log_frame.pack(fill=tk.BOTH, expand=False, pady=(8, 0))
        self.log_output = scrolledtext.ScrolledText(self._log_frame, height=8, state=tk.DISABLED)
        self.log_output.pack(fill=tk.BOTH, expand=True)

    def _add_labeled_entry(
        self,
        parent: tk.Widget,
        label: str,
        variable: tk.StringVar,
        row: int,
        col: int,
        width: int = 12,
        state: str = "normal",
    ) -> None:
        tk.Label(parent, text=label).grid(row=row, column=col, sticky="w", padx=(0, 6), pady=2)
        entry = tk.Entry(parent, textvariable=variable, width=width)
        if state == "disabled":
            entry.configure(state="disabled")
        elif state == "readonly":
            entry.configure(state="readonly")
        entry.grid(row=row, column=col + 1, sticky="w", padx=(0, 12), pady=2)
        if state == "normal":
            self._param_entries.append(entry)

    def _set_editable(self, enabled: bool) -> None:
        for entry in self._param_entries:
            entry.configure(state="normal" if enabled else "disabled")

    def _apply_screen_mode(self) -> None:
        if self._strict_legacy_mode:
            self._engineering_frame.grid_remove()
            self._log_frame.pack_forget()
            self.status_var.set("Legacy Mode")
        else:
            self._engineering_frame.grid()
            self._log_frame.pack(fill=tk.BOTH, expand=False, pady=(8, 0))
            self.status_var.set("Engineering Mode")

    def _toggle_engineering_view(self, event: tk.Event | None = None) -> None:
        self._strict_legacy_mode = not self._strict_legacy_mode
        self._apply_screen_mode()
        mode_text = "Legacy" if self._strict_legacy_mode else "Engineering"
        self._append_log(f"Screen mode switched to {mode_text}")

    def _refresh_table(self) -> None:
        self.table.delete(*self.table.get_children())
        for idx in range(24):
            self.table.insert(
                "",
                "end",
                iid=str(idx),
                values=(idx + 1, self._counts[idx], f"{self._counts_per_min[idx]:.2f}", self._get_id_text(idx)),
            )

    def _get_id_text(self, idx: int) -> str:
        return self._id_strings[idx]

    def _set_id_text(self, idx: int, text: str) -> None:
        self._id_strings[idx] = text
        item_id = str(idx)
        if item_id in self.table.get_children():
            values = list(self.table.item(item_id, "values"))
            values[3] = text
            self.table.item(item_id, values=values)

    def _append_log(self, message: str) -> None:
        self.log_output.configure(state=tk.NORMAL)
        self.log_output.insert(tk.END, f"{datetime.now().strftime('%H:%M:%S')} {message}\n")
        self.log_output.configure(state=tk.DISABLED)
        self.log_output.see(tk.END)

    def _ensure_password_file(self) -> Path:
        path = Path("incom.pwd")
        if not path.exists():
            path.write_text("incom xxxx\n", encoding="ascii")
        return path

    def _on_login(self) -> None:
        path = self._ensure_password_file()
        expected_user = "incom"
        expected_pwd = "xxxx"
        try:
            parts = path.read_text(encoding="ascii", errors="ignore").strip().split()
            if len(parts) >= 2:
                expected_user, expected_pwd = parts[0], parts[1]
        except OSError:
            pass

        user = simpledialog.askstring("Log In", "User Name", parent=self.root)
        if user is None:
            return
        pwd = simpledialog.askstring("Log In", "Password", parent=self.root, show="*")
        if pwd is None:
            return

        if user == expected_user and pwd == expected_pwd:
            self._logged_in = True
            self._set_editable(True)
            self.status_var.set("Logged in")
            self._append_log("Login successful")
        else:
            messagebox.showerror("Login", "Invalid user name or password")

    def _on_logout(self) -> None:
        self._logged_in = False
        self._set_editable(False)
        self.status_var.set("Logged out")
        self._append_log("Logged out")

    def _parse_float(self, var: tk.StringVar, label: str) -> float:
        try:
            return float(var.get().strip())
        except ValueError as exc:
            raise RuntimeError(f"{label} must be numeric") from exc

    def _parse_int(self, var: tk.StringVar, label: str) -> int:
        try:
            return int(var.get().strip())
        except ValueError as exc:
            raise RuntimeError(f"{label} must be an integer") from exc

    def _is_output_armed(self) -> bool:
        return self.allow_output_var.get() and self.arm_phrase_var.get().strip().upper() == "ARM"

    def _connect_if_needed(self) -> None:
        if self._connected:
            return
        config = InstrumentConfig(
            resource=self.resource_var.get().strip() or "MCC::USB-2627",
            board_num=self._parse_int(self.board_num_var, "Board number"),
            allow_analog_output=self.allow_output_var.get(),
        )
        msg = self._instrument_service.connect(config)
        self._connected = True
        self._append_log(msg)

    def _sync_output_gate(self) -> None:
        self._connect_if_needed()
        self._instrument_service.set_allow_analog_output(self.allow_output_var.get())

    def _on_update_values(self) -> None:
        try:
            _ = self._parse_float(self.start_voltage_var, "Starting Voltage")
            _ = self._parse_float(self.end_voltage_var, "End Voltage")
            _ = self._parse_float(self.up_thresh_var, "Upper Threshold")
            _ = self._parse_float(self.low_thresh_var, "Pulse Width")
            _ = self._parse_int(self.period_var, "Period Length")
            _ = self._parse_float(self.volt_incr_var, "Voltage Increment")
            _ = self._parse_float(self.rate_incr_var, "Increase Rate")
            _ = self._parse_float(self.q_thresh_var, "Quiet Threshold")
            _ = self._parse_int(self.q_period_var, "Quiet Period")
            _ = self._parse_float(self.cal_hv_var, "Calibrate HV")
            self._append_log("Values updated")
        except RuntimeError as exc:
            messagebox.showerror("Update Values", str(exc))

    def _on_start(self) -> None:
        try:
            self._sync_output_gate()
            self._on_update_values()
            self._start_dt = datetime.now()
            self.start_time_var.set(self._start_dt.strftime("%H:%M:%S"))
            self._running = True
            start_v = self._parse_float(self.start_voltage_var, "Starting Voltage")
            cal_hv = self._parse_float(self.cal_hv_var, "Calibrate HV")
            if self._is_output_armed() and cal_hv != 0:
                self._instrument_service.write_analog(
                    ao_channel=self._parse_int(self.ao_channel_var, "AO channel"),
                    volts=start_v / cal_hv,
                    arm_output=True,
                )
                self._append_log(f"Start output set to {start_v:.3f} V HV equivalent")
            else:
                self._append_log("Start pressed (AO not armed; no output write)")
            self._tick()
        except RuntimeError as exc:
            messagebox.showerror("Start", str(exc))

    def _tick(self) -> None:
        if not self._running:
            return
        now = datetime.now()
        self.present_time_var.set(now.strftime("%H:%M:%S"))
        elapsed = now - self._start_dt
        elapsed_text = str(elapsed).split(".", 1)[0]
        if len(elapsed_text) == 7:
            elapsed_text = f"0{elapsed_text}"
        self.elapsed_time_var.set(elapsed_text)

        if self._connected:
            try:
                ai_ch = self._parse_int(self.ai_channel_var, "AI channel")
                cal_hv = self._parse_float(self.cal_hv_var, "Calibrate HV")
                measured = self._instrument_service.read_analog(ai_ch)
                self.present_voltage_var.set(f"{measured * cal_hv:.1f}")
            except RuntimeError:
                pass

        self.root.after(1000, self._tick)

    def _on_stop(self) -> None:
        self._running = False
        self.start_voltage_var.set("0")
        self.end_voltage_var.set("0")
        if self._connected:
            msg = self._instrument_service.disconnect()
            self._append_log(msg)
            self._connected = False
        self.start_time_var.set("00:00:00")
        self.present_time_var.set("00:00:00")
        self.elapsed_time_var.set("00:00:00")
        self.present_voltage_var.set("0")
        self._append_log("Stopped")

    def _on_clear_ids(self) -> None:
        self.plate_var.set("")
        for idx in range(24):
            self._set_id_text(idx, "")
        self._append_log("IDs cleared")

    def _on_save(self) -> None:
        if not self._logged_in:
            messagebox.showerror("Save", "Not allowed: please log in first")
            return

        path = filedialog.asksaveasfilename(
            parent=self.root,
            title="Write Data File",
            defaultextension=".dat",
            filetypes=[("Data files", "*.dat"), ("All files", "*.*")],
        )
        if not path:
            return

        try:
            with open(path, "w", encoding="ascii", errors="ignore") as fp:
                fp.write("DO_NOT_CHANGE_ORDER_OF_VARIABLES\n")
                fp.write(f"m_lowThreshold {self.low_thresh_var.get()}\n")
                fp.write(f"m_upThreshold {self.up_thresh_var.get()}\n")
                fp.write(f"m_period {self.period_var.get()}\n")
                fp.write(f"m_qPeriod {self.q_period_var.get()}\n")
                fp.write(f"m_voltIncr {self.volt_incr_var.get()}\n")
                fp.write(f"m_rateIncr {self.rate_incr_var.get()}\n")
                fp.write(f"m_qThresh {self.q_thresh_var.get()}\n")
                fp.write(f"m_startVoltage {self.start_voltage_var.get()}\n")
                fp.write(f"m_endVoltage {self.end_voltage_var.get()}\n")
                fp.write(f"m_calHV {self.cal_hv_var.get()}\n")
                fp.write(f"PLATE ID: {self.plate_var.get()}\n")
                fp.write("CH \tCOUNTS\tID STRING\n")
                fp.writelines(
                    f"{idx + 1}\t{self._counts[idx]}\t{self._get_id_text(idx)}\n" for idx in range(24)
                )
            self._append_log(f"Saved {path}")
        except OSError as exc:
            messagebox.showerror("Save", f"Could not write file: {exc}")

    def _on_recall(self) -> None:
        path = filedialog.askopenfilename(
            parent=self.root,
            title="Read Data File",
            filetypes=[("Data files", "*.dat"), ("All files", "*.*")],
        )
        if not path:
            return

        try:
            lines = Path(path).read_text(encoding="ascii", errors="ignore").splitlines()
            for line in lines:
                if line.startswith("m_lowThreshold"):
                    self.low_thresh_var.set(line.split(maxsplit=1)[1])
                elif line.startswith("m_upThreshold"):
                    self.up_thresh_var.set(line.split(maxsplit=1)[1])
                elif line.startswith("m_period"):
                    self.period_var.set(line.split(maxsplit=1)[1])
                elif line.startswith("m_qPeriod"):
                    self.q_period_var.set(line.split(maxsplit=1)[1])
                elif line.startswith("m_voltIncr"):
                    self.volt_incr_var.set(line.split(maxsplit=1)[1])
                elif line.startswith("m_rateIncr"):
                    self.rate_incr_var.set(line.split(maxsplit=1)[1])
                elif line.startswith("m_qThresh"):
                    self.q_thresh_var.set(line.split(maxsplit=1)[1])
                elif line.startswith("m_startVoltage"):
                    self.start_voltage_var.set(line.split(maxsplit=1)[1])
                elif line.startswith("m_endVoltage"):
                    self.end_voltage_var.set(line.split(maxsplit=1)[1])
                elif line.startswith("m_calHV"):
                    self.cal_hv_var.set(line.split(maxsplit=1)[1])
                elif line.startswith("PLATE ID:"):
                    self.plate_var.set(line.replace("PLATE ID:", "", 1).strip())
                elif "\t" in line and line.split("\t", 1)[0].strip().isdigit():
                    parts = line.split("\t")
                    idx = int(parts[0].strip()) - 1
                    if 0 <= idx < 24:
                        self._counts[idx] = int(parts[1].strip()) if len(parts) > 1 and parts[1].strip().isdigit() else 0
                        id_text = parts[2].strip() if len(parts) > 2 else ""
                        self._set_id_text(idx, id_text)
            self._refresh_table()
            self._append_log(f"Recalled {path}")
        except OSError as exc:
            messagebox.showerror("Recall", f"Could not read file: {exc}")

    def _apply_id(self) -> None:
        try:
            row = int(self.id_row_var.get().strip()) - 1
            if row < 0 or row >= 24:
                raise ValueError
            self._set_id_text(row, self.id_text_var.get().strip())
        except ValueError:
            messagebox.showerror("ID", "Row must be between 1 and 24")

    def _read_ai(self) -> None:
        try:
            self._connect_if_needed()
            ai_channel = self._parse_int(self.ai_channel_var, "AI channel")
            value = self._instrument_service.read_analog(ai_channel)
            cal_hv = self._parse_float(self.cal_hv_var, "Calibrate HV")
            self.present_voltage_var.set(f"{value * cal_hv:.1f}")
            self.status_var.set(f"AI{ai_channel} read: {value:.3f} V")
            self._append_log(f"AI{ai_channel}={value:.6f} V")
        except RuntimeError as exc:
            messagebox.showerror("Read AI", str(exc))

    def _write_ao(self) -> None:
        try:
            self._sync_output_gate()
            ao_channel = self._parse_int(self.ao_channel_var, "AO channel")
            target_voltage = self._parse_float(self.target_voltage_var, "Target voltage")
            self._instrument_service.write_analog(ao_channel, target_voltage, arm_output=self._is_output_armed())
            self.status_var.set(f"AO{ao_channel} set: {target_voltage:.3f} V")
            self._append_log(f"AO{ao_channel}={target_voltage:.6f} V")
        except RuntimeError as exc:
            messagebox.showerror("Write AO", str(exc))

    def _run_loopback(self) -> None:
        try:
            self._sync_output_gate()
            ao_channel = self._parse_int(self.ao_channel_var, "AO channel")
            ai_channel = self._parse_int(self.ai_channel_var, "AI channel")
            target_voltage = self._parse_float(self.target_voltage_var, "Target voltage")
            tolerance = self._parse_float(self.tolerance_var, "Tolerance")
            result = self._instrument_service.loopback_test(
                ao_channel=ao_channel,
                ai_channel=ai_channel,
                target_voltage=target_voltage,
                tolerance=tolerance,
                arm_output=self._is_output_armed(),
            )
            status = "PASS" if result.passed else "FAIL"
            self.status_var.set(
                f"Loopback {status}: AO{ao_channel}->AI{ai_channel} {result.measured_voltage:.3f} V"
            )
            self._append_log(
                f"Loopback {status}: AO{ao_channel}->AI{ai_channel} target={target_voltage:.3f}V "
                f"measured={result.measured_voltage:.3f}V"
            )
        except RuntimeError as exc:
            messagebox.showerror("Loopback", str(exc))

    def show(self) -> None:
        self.root.mainloop()
