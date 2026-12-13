from __future__ import annotations

import threading
import time
import tkinter as tk
from datetime import datetime
from pathlib import Path
from time import monotonic
from tkinter import filedialog, messagebox, scrolledtext, simpledialog, ttk

from hv_tester_gui.models.instrument import InstrumentConfig
from hv_tester_gui.services.instrument_service import InstrumentService


class MainWindow:
    def __init__(self) -> None:
        self.root = tk.Tk()
        self.root.title("Incom - Face Plate Inspector")
        self.root.geometry("980x690")
        self.root.resizable(False, False)
        self._legacy_bg = "#c0c0c0"
        self._configure_legacy_look()

        self._instrument_service = InstrumentService()
        self._connected = False
        self._logged_in = False
        self._running = False
        self._start_dt = datetime.now()
        self._counts = [0 for _ in range(24)]
        self._counts_per_min = [0.0 for _ in range(24)]
        self._id_strings = ["" for _ in range(24)]
        self._strict_legacy_mode = True
        self._legacy_recall_mode = True
        self._legacy_num_chans = 24
        self._legacy_sample_count = 0
        self._legacy_sample_rate = 60.0
        self._legacy_period_min = 10.0
        self._legacy_q_period_s = 10
        self._legacy_q_thresh = 2.5
        self._legacy_up_thresh = 3.5
        self._legacy_pulse_width_ms = 2.5
        self._legacy_pulse_width_counts = 1.0
        self._legacy_rate_incr_lv = 0.0
        self._legacy_volt_incr_lv = 0.0
        self._legacy_pres_v_lv = 0.0
        self._legacy_dest_v_lv = 0.0
        self._legacy_end_v_lv = 0.0
        self._legacy_cal_hv = 83333.0
        self._legacy_quiet_time = 0.0
        self._legacy_last_quiet_t = monotonic()
        self._legacy_last_quiet_state = True
        self._legacy_high_counts = [0.0 for _ in range(self._legacy_num_chans)]
        self._legacy_pulse_detector = "legacy"
        self._legacy_pulse_down_ratio = 0.6
        self._legacy_pulse_refractory_s = 0.0002
        self._legacy_pulse_armed = [False for _ in range(self._legacy_num_chans)]
        self._legacy_pulse_area = [0.0 for _ in range(self._legacy_num_chans)]
        self._legacy_pulse_refractory_until = [0.0 for _ in range(self._legacy_num_chans)]
        now = monotonic()
        self._legacy_pulse_last_sample_t = [now for _ in range(self._legacy_num_chans)]
        self._legacy_min_area_vs = 0.00035
        self._legacy_active_chans = 24
        self._legacy_monitor_ch = 24
        self._legacy_last_loop_quiet = True
        self._legacy_monitor_lv = 0.0
        self._legacy_ao_channel = 0
        self._legacy_worker_lock = threading.Lock()
        self._legacy_worker_stop = threading.Event()
        self._legacy_worker_thread: threading.Thread | None = None
        self._legacy_completed = False

        self._build_ui()
        self._set_editable(False)
        self._refresh_table()
        self._apply_screen_mode()
        self.root.bind("<Control-Shift-E>", self._toggle_engineering_view)

    def _build_ui(self) -> None:
        root_frame = tk.Frame(self.root, padx=8, pady=8, bg=self._legacy_bg)
        root_frame.pack(fill=tk.BOTH, expand=True)

        header = tk.Frame(root_frame, bg=self._legacy_bg)
        header.pack(fill=tk.X, pady=(0, 8))

        self._build_menu_bar()

        self.login_button = tk.Button(header, text="Log In", width=8, command=self._on_login)
        self.login_button.pack(side=tk.LEFT, padx=2)
        self.logout_button = tk.Button(header, text="Log Out", width=8, command=self._on_logout)
        tk.Button(header, text="Update Values", width=11, command=self._on_update_values).pack(side=tk.LEFT, padx=2)
        tk.Button(header, text="Start", width=8, command=self._on_start).pack(side=tk.LEFT, padx=2)
        tk.Button(header, text="Stop", width=8, command=self._on_stop).pack(side=tk.LEFT, padx=2)
        tk.Button(header, text="Save", width=8, command=self._on_save).pack(side=tk.LEFT, padx=2)
        tk.Button(header, text="Recall", width=8, command=self._on_recall).pack(side=tk.LEFT, padx=2)
        tk.Button(header, text="Clear IDs", width=8, command=self._on_clear_ids).pack(side=tk.LEFT, padx=2)

        self.status_var = tk.StringVar(value="Logged out")
        tk.Label(header, textvariable=self.status_var, anchor="e", bg=self._legacy_bg).pack(side=tk.RIGHT)

        form = tk.Frame(root_frame, bg=self._legacy_bg)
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
        self.active_channels_var = tk.StringVar(value="24")
        self.monitor_channel_var = tk.StringVar(value="24")
        self.pulse_detector_var = tk.StringVar(value="Legacy")
        self.engineering_status_var = tk.StringVar(value="Legacy loop idle")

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

        tk.Label(self._engineering_frame, text="Active ch").grid(row=8, column=0, sticky="w", padx=6, pady=2)
        ttk.Combobox(
            self._engineering_frame,
            textvariable=self.active_channels_var,
            values=("8", "24"),
            state="readonly",
            width=6,
        ).grid(row=8, column=1, padx=6, pady=2, sticky="w")
        tk.Label(self._engineering_frame, text="Monitor ch").grid(row=9, column=0, sticky="w", padx=6, pady=2)
        tk.Entry(self._engineering_frame, textvariable=self.monitor_channel_var, width=8).grid(
            row=9, column=1, padx=6, pady=2, sticky="w"
        )
        tk.Label(self._engineering_frame, text="Pulse detector").grid(row=10, column=0, sticky="w", padx=6, pady=2)
        ttk.Combobox(
            self._engineering_frame,
            textvariable=self.pulse_detector_var,
            values=("Legacy", "Hysteresis + Area"),
            state="readonly",
            width=16,
        ).grid(row=10, column=1, padx=6, pady=2, sticky="w")

        tk.Button(self._engineering_frame, text="Read AI", width=14, command=self._read_ai).grid(
            row=11, column=0, columnspan=2, padx=6, pady=3
        )
        tk.Button(self._engineering_frame, text="Write AO", width=14, command=self._write_ao).grid(
            row=12, column=0, columnspan=2, padx=6, pady=3
        )
        tk.Button(self._engineering_frame, text="Run Loopback", width=14, command=self._run_loopback).grid(
            row=13, column=0, columnspan=2, padx=6, pady=3
        )
        tk.Label(
            self._engineering_frame,
            textvariable=self.engineering_status_var,
            justify=tk.LEFT,
            anchor="w",
            width=28,
        ).grid(row=14, column=0, columnspan=2, padx=6, pady=(4, 2), sticky="w")

        table_frame = ttk.LabelFrame(root_frame, text="Counts")
        table_frame.pack(fill=tk.BOTH, expand=True)

        header_row = tk.Frame(table_frame, bg=self._legacy_bg)
        header_row.pack(fill=tk.X, pady=(2, 4))
        tk.Label(header_row, text="Serial number", width=17, anchor="w", bg=self._legacy_bg).grid(row=0, column=0, padx=(2, 6))
        tk.Label(header_row, text="Cell #", width=6, anchor="center", bg=self._legacy_bg).grid(row=0, column=1)
        tk.Label(header_row, text="Counts", width=8, anchor="center", bg=self._legacy_bg).grid(row=0, column=2)
        tk.Label(header_row, text="Counts/min", width=9, anchor="center", bg=self._legacy_bg).grid(row=0, column=3)
        tk.Label(header_row, text="Counts/min Graph", width=28, anchor="w", bg=self._legacy_bg).grid(row=0, column=4, padx=(6, 0))

        body = tk.Frame(table_frame, bg=self._legacy_bg)
        body.pack(fill=tk.BOTH, expand=True)

        self._id_vars: list[tk.StringVar] = []
        self._count_vars: list[tk.StringVar] = []
        self._count_min_vars: list[tk.StringVar] = []
        self._row_height = 20
        rows = tk.Frame(body, bg=self._legacy_bg)
        rows.pack(side=tk.LEFT, fill=tk.BOTH, expand=False)

        for idx in range(24):
            y_pad = 1
            id_var = tk.StringVar(value="")
            count_var = tk.StringVar(value="0")
            count_min_var = tk.StringVar(value="0.00")
            self._id_vars.append(id_var)
            self._count_vars.append(count_var)
            self._count_min_vars.append(count_min_var)
            id_var.trace_add("write", lambda *_args, i=idx, v=id_var: self._set_id_string_from_var(i, v))

            tk.Entry(rows, textvariable=id_var, width=17).grid(row=idx, column=0, padx=(2, 6), pady=y_pad, sticky="w")
            tk.Label(rows, text=str(idx + 1), width=6, anchor="center", bg=self._legacy_bg).grid(row=idx, column=1, pady=y_pad)
            tk.Label(rows, textvariable=count_var, width=8, anchor="center", bg=self._legacy_bg).grid(row=idx, column=2, pady=y_pad)
            tk.Label(rows, textvariable=count_min_var, width=9, anchor="center", bg=self._legacy_bg).grid(row=idx, column=3, pady=y_pad)

        self._graph_canvas = tk.Canvas(body, width=300, height=24 * self._row_height, bg="#d8d8d8", highlightthickness=1)
        self._graph_canvas.pack(side=tk.LEFT, fill=tk.Y, padx=(6, 2), pady=(0, 2))

        self.id_edit = tk.Frame(root_frame)
        self.id_edit.pack(fill=tk.X, pady=(8, 0))
        self.id_row_var = tk.StringVar(value="1")
        self.id_text_var = tk.StringVar(value="")
        tk.Label(self.id_edit, text="Edit ID row").pack(side=tk.LEFT)
        tk.Entry(self.id_edit, textvariable=self.id_row_var, width=5).pack(side=tk.LEFT, padx=(6, 4))
        tk.Entry(self.id_edit, textvariable=self.id_text_var, width=50).pack(side=tk.LEFT, padx=(0, 4))
        tk.Button(self.id_edit, text="Apply ID", command=self._apply_id).pack(side=tk.LEFT)

        self._log_frame = tk.Frame(root_frame)
        self._log_frame.pack(fill=tk.BOTH, expand=False, pady=(8, 0))
        self.log_output = scrolledtext.ScrolledText(self._log_frame, height=8, state=tk.DISABLED)
        self.log_output.pack(fill=tk.BOTH, expand=True)

        self._ready_bar = tk.Label(root_frame, text="Ready", anchor="w", relief=tk.SUNKEN, bd=1, bg=self._legacy_bg)
        self._ready_bar.pack(side=tk.BOTTOM, fill=tk.X, pady=(6, 0))

    def _configure_legacy_look(self) -> None:
        self.root.configure(bg=self._legacy_bg)
        style = ttk.Style(self.root)
        available = style.theme_names()
        if "winnative" in available:
            style.theme_use("winnative")
        elif "vista" in available:
            style.theme_use("vista")

    def _set_id_string_from_var(self, idx: int, var: tk.StringVar) -> None:
        self._id_strings[idx] = var.get()

    def _build_menu_bar(self) -> None:
        menubar = tk.Menu(self.root)

        file_menu = tk.Menu(menubar, tearoff=0)
        file_menu.add_command(label="Save", command=self._on_save)
        file_menu.add_command(label="Recall", command=self._on_recall)
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self.root.destroy)
        menubar.add_cascade(label="File", menu=file_menu)

        edit_menu = tk.Menu(menubar, tearoff=0)
        edit_menu.add_command(label="Clear IDs", command=self._on_clear_ids)
        menubar.add_cascade(label="Edit", menu=edit_menu)

        view_menu = tk.Menu(menubar, tearoff=0)
        view_menu.add_command(label="Toggle Engineering View", command=self._toggle_engineering_view)
        menubar.add_cascade(label="View", menu=view_menu)

        help_menu = tk.Menu(menubar, tearoff=0)
        help_menu.add_command(label="User Manual", command=self._show_user_manual)
        help_menu.add_separator()
        help_menu.add_command(
            label="About",
            command=lambda: messagebox.showinfo("About", "Incom Version 3.6\nMCC Replacement"),
        )
        menubar.add_cascade(label="Help", menu=help_menu)

        self.root.config(menu=menubar)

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
            self.id_edit.pack_forget()
            self._log_frame.pack_forget()
            self.status_var.set("Legacy Mode")
        else:
            self._engineering_frame.grid()
            self.id_edit.pack(fill=tk.X, pady=(8, 0))
            self._log_frame.pack(fill=tk.BOTH, expand=False, pady=(8, 0))
            self.status_var.set("Engineering Mode")

    def _toggle_engineering_view(self, event: tk.Event | None = None) -> None:
        self._strict_legacy_mode = not self._strict_legacy_mode
        self._apply_screen_mode()
        mode_text = "Legacy" if self._strict_legacy_mode else "Engineering"
        self._append_log(f"Screen mode switched to {mode_text}")

    def _refresh_table(self) -> None:
        self._graph_canvas.delete("all")
        for idx in range(24):
            self._id_vars[idx].set(self._get_id_text(idx))
            self._count_vars[idx].set(str(self._counts[idx]))
            ave = self._counts_per_min[idx]
            self._count_min_vars[idx].set(f"{ave:.2f}")

            y0 = idx * self._row_height + 4
            y1 = y0 + 12
            width = max(0.0, min(260.0, ave / 0.67))
            self._graph_canvas.create_rectangle(2, y0, 2 + width, y1, fill="#808080", outline="#808080")

    def _get_id_text(self, idx: int) -> str:
        if idx < len(getattr(self, "_id_vars", [])):
            return self._id_vars[idx].get()
        return self._id_strings[idx]

    def _set_id_text(self, idx: int, text: str) -> None:
        self._id_strings[idx] = text
        if idx < len(self._id_vars):
            self._id_vars[idx].set(text)

    def _append_log(self, message: str) -> None:
        self.log_output.configure(state=tk.NORMAL)
        self.log_output.insert(tk.END, f"{datetime.now().strftime('%H:%M:%S')} {message}\n")
        self.log_output.configure(state=tk.DISABLED)
        self.log_output.see(tk.END)

    def _show_user_manual(self) -> None:
        manual_path = Path("docs") / "user_manual.md"
        try:
            manual_text = manual_path.read_text(encoding="utf-8")
        except OSError:
            manual_text = (
                "HV Tester User Manual\n\n"
                "Manual file not found at docs/user_manual.md.\n"
                "You can add that file to customize this help page."
            )

        win = tk.Toplevel(self.root)
        win.title("HV Tester User Manual")
        win.geometry("780x560")
        win.configure(bg=self._legacy_bg)
        win.transient(self.root)

        text = scrolledtext.ScrolledText(win, wrap=tk.WORD)
        text.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)
        text.insert(tk.END, manual_text)
        text.configure(state=tk.DISABLED)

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
            self.login_button.pack_forget()
            self.logout_button.pack(side=tk.LEFT, padx=2)
            self.status_var.set("Logged in")
            self._append_log("Login successful")
        else:
            messagebox.showerror("Login", "Invalid user name or password")

    def _on_logout(self) -> None:
        self._logged_in = False
        self._set_editable(False)
        self.logout_button.pack_forget()
        self.login_button.pack(side=tk.LEFT, padx=2)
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
            self._apply_legacy_params()
            self._append_log("Values updated")
        except RuntimeError as exc:
            messagebox.showerror("Update Values", str(exc))

    def _on_start(self) -> None:
        try:
            self._sync_output_gate()
            self._on_update_values()
            self._start_dt = datetime.now()
            self.start_time_var.set(self._start_dt.strftime("%H:%M:%S"))
            self._legacy_reset_runtime()
            self._running = True
            self._legacy_completed = False
            start_v = self._parse_float(self.start_voltage_var, "Starting Voltage")
            cal_hv = max(self._parse_float(self.cal_hv_var, "Calibrate HV"), 1e-9)
            if self._is_output_armed() and cal_hv != 0:
                self._instrument_service.write_analog(
                    ao_channel=self._parse_int(self.ao_channel_var, "AO channel"),
                    volts=start_v / cal_hv,
                    arm_output=True,
                )
                self._append_log(f"Start output set to {start_v:.3f} V HV equivalent")
            else:
                self._append_log("Start pressed (AO not armed; no output write)")
            self._start_legacy_worker()
            self._legacy_poll()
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

        with self._legacy_worker_lock:
            if self._legacy_sample_count > 0:
                self._legacy_sample_rate = max((self._legacy_sample_count * 60.0) / self._legacy_num_chans, 1.0)
                self._legacy_sample_count = 0

        self.root.after(1000, self._tick)

    def _on_stop(self) -> None:
        self._running = False
        self._stop_legacy_worker()
        self.start_voltage_var.set("0")
        self.end_voltage_var.set("0")
        self._legacy_apply_stop_state()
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
            low_threshold = self._parse_float(self.low_thresh_var, "Pulse Width")
            up_threshold = self._parse_float(self.up_thresh_var, "Upper Threshold")
            period = self._parse_int(self.period_var, "Period Length")
            q_period = self._parse_int(self.q_period_var, "Quiet Period")
            volt_incr = self._parse_float(self.volt_incr_var, "Voltage Increment")
            rate_incr = self._parse_float(self.rate_incr_var, "Increase Rate")
            q_thresh = self._parse_float(self.q_thresh_var, "Quiet Threshold")
            start_voltage = self._parse_float(self.start_voltage_var, "Starting Voltage")
            end_voltage = self._parse_float(self.end_voltage_var, "End Voltage")
            cal_hv = self._parse_float(self.cal_hv_var, "Calibrate HV")

            with open(path, "w", encoding="ascii", errors="ignore") as fp:
                fp.write("DO_NOT_CHANGE_ORDER_OF_VARIABLES\n")
                fp.write(f"m_lowThreshold {low_threshold:.4f}\n")
                fp.write(f"m_upThreshold {up_threshold:.4f}\n")
                fp.write(f"m_period {period:d}\n")
                fp.write(f"m_qPeriod {q_period:d}\n")
                fp.write(f"m_voltIncr {volt_incr:.4f}\n")
                fp.write(f"m_rateIncr {rate_incr:.4f}\n")
                fp.write(f"m_qThresh {q_thresh:.4f}\n")
                fp.write(f"m_startVoltage {start_voltage:.4f}\n")
                fp.write(f"m_endVoltage {end_voltage:.4f}\n")
                fp.write(f"m_calHV {cal_hv:.4f}\n")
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
                elif not self._legacy_recall_mode and "\t" in line and line.split("\t", 1)[0].strip().isdigit():
                    parts = line.split("\t")
                    idx = int(parts[0].strip()) - 1
                    if 0 <= idx < 24:
                        self._counts[idx] = int(parts[1].strip()) if len(parts) > 1 and parts[1].strip().isdigit() else 0
                        id_text = parts[2].strip() if len(parts) > 2 else ""
                        self._set_id_text(idx, id_text)

            if self._legacy_recall_mode:
                for idx in range(24):
                    self._counts[idx] = 0
                    self._counts_per_min[idx] = 0.0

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

    def _apply_legacy_params(self) -> None:
        with self._legacy_worker_lock:
            self._legacy_cal_hv = max(self._parse_float(self.cal_hv_var, "Calibrate HV"), 1e-9)
            self._legacy_period_min = max(self._parse_int(self.period_var, "Period Length") / 60.0, 1e-6)
            self._legacy_q_period_s = max(self._parse_int(self.q_period_var, "Quiet Period"), 1)
            self._legacy_q_thresh = self._parse_float(self.q_thresh_var, "Quiet Threshold")
            self._legacy_up_thresh = self._parse_float(self.up_thresh_var, "Upper Threshold")
            self._legacy_pulse_width_ms = self._parse_float(self.low_thresh_var, "Pulse Width")
            self._legacy_pulse_detector = (
                "hysteresis_area" if self.pulse_detector_var.get() == "Hysteresis + Area" else "legacy"
            )
            self._legacy_pulse_down_ratio = 0.6
            self._legacy_pulse_refractory_s = 0.0002
            pulse_width_s = max(self._legacy_pulse_width_ms / 1000.0, 0.0)
            self._legacy_min_area_vs = max(pulse_width_s * max(self._legacy_up_thresh - self._legacy_pulse_down_ratio * self._legacy_up_thresh, 0.0) * 0.8, 0.00035)
            now = monotonic()
            self._legacy_pulse_armed = [False for _ in range(self._legacy_num_chans)]
            self._legacy_pulse_area = [0.0 for _ in range(self._legacy_num_chans)]
            self._legacy_pulse_refractory_until = [0.0 for _ in range(self._legacy_num_chans)]
            self._legacy_pulse_last_sample_t = [now for _ in range(self._legacy_num_chans)]
        active_chans = self._parse_int(self.active_channels_var, "Active channels")
        if active_chans not in (8, 24):
            raise RuntimeError("Active channels must be 8 or 24")
        monitor_ch = self._parse_int(self.monitor_channel_var, "Monitor channel")
        ao_ch = self._parse_int(self.ao_channel_var, "AO channel")
        with self._legacy_worker_lock:
            self._legacy_active_chans = active_chans
            self._legacy_monitor_ch = monitor_ch
            self._legacy_ao_channel = ao_ch
            start_v_lv = self._parse_float(self.start_voltage_var, "Starting Voltage") / self._legacy_cal_hv
            self._legacy_pres_v_lv = max(start_v_lv, 0.0)
            self._legacy_dest_v_lv = self._legacy_pres_v_lv

    def _legacy_reset_runtime(self) -> None:
        with self._legacy_worker_lock:
            self._legacy_sample_count = 0
            self._legacy_quiet_time = 0.0
            self._legacy_last_quiet_t = monotonic()
            self._legacy_last_quiet_state = True
            self._legacy_high_counts = [0.0 for _ in range(self._legacy_num_chans)]
            self._legacy_pulse_detector = "legacy"
            self._legacy_pulse_down_ratio = 0.6
            self._legacy_pulse_refractory_s = 0.0002
            self._legacy_pulse_armed = [False for _ in range(self._legacy_num_chans)]
            self._legacy_pulse_area = [0.0 for _ in range(self._legacy_num_chans)]
            self._legacy_pulse_refractory_until = [0.0 for _ in range(self._legacy_num_chans)]
            now = monotonic()
            self._legacy_pulse_last_sample_t = [now for _ in range(self._legacy_num_chans)]
            self._legacy_min_area_vs = 0.00035
            self._legacy_last_loop_quiet = True
            self._legacy_monitor_lv = 0.0
            self._legacy_completed = False
            for idx in range(self._legacy_num_chans):
                self._counts[idx] = 0
                self._counts_per_min[idx] = 0.0
        self._refresh_table()

    def _legacy_apply_stop_state(self) -> None:
        with self._legacy_worker_lock:
            self._legacy_quiet_time = 0.0
            self._legacy_last_quiet_state = True
            self._legacy_last_quiet_t = monotonic()
            self._legacy_pres_v_lv = 0.0
            self._legacy_dest_v_lv = 0.0
            self._legacy_last_loop_quiet = True
            self._legacy_monitor_lv = 0.0
        self._update_engineering_status()

    def _legacy_poll(self) -> None:
        if not self._running:
            return

        with self._legacy_worker_lock:
            monitor_hv = self._legacy_monitor_lv * self._legacy_cal_hv
            completed = self._legacy_completed
        self.present_voltage_var.set(f"{monitor_hv:.1f}")

        self._refresh_table()
        self._update_engineering_status()

        if completed:
            self._on_stop()
            messagebox.showinfo("Legacy Run", "Process Complete")
            return

        self.root.after(100, self._legacy_poll)

    def _legacy_write_output(self, volts: float) -> None:
        if not self._connected or not self._is_output_armed():
            return
        try:
            self._instrument_service.write_analog(
                ao_channel=self._legacy_ao_channel,
                volts=volts,
                arm_output=True,
            )
        except RuntimeError:
            pass

    def _start_legacy_worker(self) -> None:
        self._legacy_worker_stop.clear()
        self._legacy_worker_thread = threading.Thread(target=self._legacy_worker_loop, daemon=True)
        self._legacy_worker_thread.start()

    def _stop_legacy_worker(self) -> None:
        self._legacy_worker_stop.set()
        if self._legacy_worker_thread is not None:
            self._legacy_worker_thread.join(timeout=1.0)
        self._legacy_worker_thread = None

    def _legacy_worker_loop(self) -> None:
        while not self._legacy_worker_stop.is_set() and self._running:
            loop_quiet = True

            with self._legacy_worker_lock:
                sample_rate = max(self._legacy_sample_rate, 1.0)
                self._legacy_pulse_width_counts = max((self._legacy_pulse_width_ms / 1000.0) * (sample_rate / 60.0), 0.0)
                active_chans = self._legacy_active_chans
                monitor_ch = self._legacy_monitor_ch

            if self._connected:
                for idx in range(active_chans):
                    try:
                        sample = float(self._instrument_service.read_analog(idx))
                    except RuntimeError:
                        sample = 0.0

                    with self._legacy_worker_lock:
                        self._legacy_sample_count += 1
                        decay = max((self._legacy_period_min - 1.0 / sample_rate) / self._legacy_period_min, 0.0)
                        self._counts_per_min[idx] = decay * self._counts_per_min[idx]

                        if self._counts_per_min[idx] >= self._legacy_q_thresh:
                            loop_quiet = False

                        if sample >= self._legacy_up_thresh:
                            self._legacy_high_counts[idx] += 1.0

                        if (
                            sample < self._legacy_up_thresh
                            and self._legacy_high_counts[idx] > self._legacy_pulse_width_counts
                            and self._legacy_pulse_detector != "hysteresis_area"
                        ):
                            self._counts[idx] += 1
                            self._counts_per_min[idx] += 1.0 / self._legacy_period_min

                        if sample < self._legacy_up_thresh:
                            self._legacy_high_counts[idx] = 0.0

                        if self._legacy_pulse_detector == "hysteresis_area":
                            now = monotonic()
                            dt = max(now - self._legacy_pulse_last_sample_t[idx], 0.0)
                            self._legacy_pulse_last_sample_t[idx] = now
                            down_threshold = self._legacy_pulse_down_ratio * self._legacy_up_thresh

                            if now < self._legacy_pulse_refractory_until[idx]:
                                pass
                            elif not self._legacy_pulse_armed[idx] and sample >= self._legacy_up_thresh:
                                self._legacy_pulse_armed[idx] = True
                                self._legacy_pulse_area[idx] = 0.0
                            elif self._legacy_pulse_armed[idx]:
                                if sample >= down_threshold:
                                    self._legacy_pulse_area[idx] += sample * dt
                                if sample < down_threshold:
                                    if self._legacy_pulse_area[idx] >= self._legacy_min_area_vs:
                                        self._counts[idx] += 1
                                        self._counts_per_min[idx] += 1.0 / self._legacy_period_min
                                        self._legacy_pulse_refractory_until[idx] = now + self._legacy_pulse_refractory_s
                                    self._legacy_pulse_armed[idx] = False
                                    self._legacy_pulse_area[idx] = 0.0

                try:
                    monitor = float(self._instrument_service.read_analog(monitor_ch))
                    with self._legacy_worker_lock:
                        self._legacy_monitor_lv = monitor
                except RuntimeError:
                    pass

            with self._legacy_worker_lock:
                if self._legacy_dest_v_lv > self._legacy_pres_v_lv:
                    if loop_quiet:
                        step = (self._legacy_rate_incr_lv / sample_rate) * 60.0
                        next_v = self._legacy_pres_v_lv + max(step, 0.0)
                        if self._legacy_end_v_lv > 0:
                            self._legacy_pres_v_lv = min(next_v, self._legacy_end_v_lv)
                        else:
                            self._legacy_pres_v_lv = max(next_v, 0.0)
                        self._legacy_dest_v_lv = max(self._legacy_dest_v_lv, self._legacy_pres_v_lv)
                        output_v = self._legacy_pres_v_lv
                    else:
                        output_v = None
                elif self._legacy_quiet_period_reached(loop_quiet):
                    if self._legacy_end_v_lv > 0:
                        self._legacy_dest_v_lv = min(self._legacy_dest_v_lv + self._legacy_volt_incr_lv, self._legacy_end_v_lv)
                    else:
                        self._legacy_dest_v_lv = max(self._legacy_dest_v_lv + self._legacy_volt_incr_lv, 0.0)
                    output_v = None
                else:
                    output_v = None

                self._legacy_last_loop_quiet = loop_quiet
                completed = self._legacy_end_v_lv > 0 and self._legacy_pres_v_lv >= self._legacy_end_v_lv
                if completed:
                    self._legacy_completed = True

            if output_v is not None:
                self._legacy_write_output(output_v)

            if completed:
                break

            # Keep continuous sampling without a fixed 100 ms poll gap.
            time.sleep(0.001)

    def _legacy_quiet_period_reached(self, quiet: bool) -> bool:
        now = monotonic()
        if self._legacy_last_quiet_state:
            self._legacy_last_quiet_t = now

        if quiet:
            self._legacy_quiet_time += max(now - self._legacy_last_quiet_t, 0.0)
        else:
            self._legacy_quiet_time = 0.0

        self._legacy_last_quiet_t = now

        if self._legacy_quiet_time >= self._legacy_q_period_s:
            self._legacy_quiet_time = 0.0
            self._legacy_last_quiet_state = True
            return True

        self._legacy_last_quiet_state = False
        return False

    def _update_engineering_status(self) -> None:
        mode = "RUN" if self._running else "IDLE"
        quiet = "YES" if self._legacy_last_loop_quiet else "NO"
        status = (
            f"Mode: {mode}  Active: {self._legacy_active_chans}  Mon: {self._legacy_monitor_ch}\n"
            f"Sample/min: {self._legacy_sample_rate:.1f}  Quiet now: {quiet}\n"
            f"Quiet t: {self._legacy_quiet_time:.1f}/{self._legacy_q_period_s}s\n"
            f"Dest(V): {self._legacy_dest_v_lv * self._legacy_cal_hv:.0f}  "
            f"Pres(V): {self._legacy_pres_v_lv * self._legacy_cal_hv:.0f}"
        )
        self.engineering_status_var.set(status)

    def show(self) -> None:
        self.root.mainloop()
