from __future__ import annotations

import atexit
import signal
import threading
import time
import tkinter as tk
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox, scrolledtext, simpledialog, ttk

from hv_tester_gui.constants import (
    DEFAULT_ACTIVE_STATIONS,
    DEFAULT_CAL_HV,
    DEFAULT_HOLD_MINUTES,
    DEFAULT_MONITOR_CHANNEL,
    DISPLAY_ROWS,
    RESULTS_DIRNAME,
)
from hv_tester_gui.models.instrument import InstrumentConfig
from hv_tester_gui.services.instrument_service import InstrumentService
from hv_tester_gui.services.results_file import RunRecord
from hv_tester_gui.services.run_controller import Phase, RunController, RunParams, RunView, format_hms


class MainWindow:
    def __init__(self) -> None:
        self.root = tk.Tk()
        self.root.title("Incom - Face Plate Inspector")
        self.root.geometry("980x690")
        self.root.resizable(False, False)
        self._legacy_bg = "#c0c0c0"
        self._configure_legacy_look()

        self._instrument_service = InstrumentService()
        self._run = RunController(self._instrument_service)
        self._connected = False
        self._logged_in = False
        self._running = False
        self._settled = False
        self._shutting_down = False
        self._start_dt = datetime.now()
        self._counts = [0 for _ in range(DISPLAY_ROWS)]
        self._counts_per_min = [0.0 for _ in range(DISPLAY_ROWS)]
        self._id_strings = ["" for _ in range(DISPLAY_ROWS)]
        self._strict_legacy_mode = True
        self._legacy_recall_mode = True
        self._worker_thread: threading.Thread | None = None

        self._build_ui()
        self._set_editable(False)
        self._refresh_table()
        self._apply_screen_mode()
        self._install_shutdown_hooks()
        self.root.bind("<Control-Shift-E>", self._toggle_engineering_view)
        self.root.after(200, self._startup_safe_zero)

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
        self.cal_hv_var = tk.StringVar(value=str(int(DEFAULT_CAL_HV)))
        self.hold_minutes_var = tk.StringVar(value=str(int(DEFAULT_HOLD_MINUTES)))
        self.block_number_var = tk.StringVar(value="")
        self.qty_var = tk.StringVar(value="")

        self.resource_var = tk.StringVar(value="MCC::USB-2627")
        self.board_num_var = tk.StringVar(value="0")
        self.allow_output_var = tk.BooleanVar(value=False)
        self.arm_phrase_var = tk.StringVar(value="")

        self.ai_channel_var = tk.StringVar(value="0")
        self.ao_channel_var = tk.StringVar(value="0")
        self.target_voltage_var = tk.StringVar(value="1.0")
        self.tolerance_var = tk.StringVar(value="0.25")
        self.active_channels_var = tk.StringVar(value=str(DEFAULT_ACTIVE_STATIONS))
        self.monitor_channel_var = tk.StringVar(value=str(DEFAULT_MONITOR_CHANNEL))
        self.pulse_detector_var = tk.StringVar(value="Legacy")
        self.part_number_var = tk.StringVar(value="")
        self.ao_override_var = tk.BooleanVar(value=False)
        self.engineering_status_var = tk.StringVar(value="Legacy loop idle")

        self._param_entries: list[tk.Entry] = []

        self._add_labeled_entry(form, "Face Plate ID:", self.plate_var, 0, 0, 20)
        self._add_labeled_entry(form, "Block Number:", self.block_number_var, 0, 2, 12)
        self._add_labeled_entry(form, "Qty Tested:", self.qty_var, 0, 4, 8)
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
        self._add_labeled_entry(form, "Hold (min):", self.hold_minutes_var, 4, 2)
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
            values=("8", "16", "24"),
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
        tk.Checkbutton(
            self._engineering_frame,
            text="AO limit override",
            variable=self.ao_override_var,
        ).grid(row=11, column=0, columnspan=2, sticky="w", padx=6, pady=2)
        tk.Label(self._engineering_frame, text="Part number").grid(row=12, column=0, sticky="w", padx=6, pady=2)
        tk.Entry(self._engineering_frame, textvariable=self.part_number_var, width=16).grid(
            row=12, column=1, padx=6, pady=2, sticky="w"
        )

        tk.Button(self._engineering_frame, text="Read AI", width=14, command=self._read_ai).grid(
            row=13, column=0, columnspan=2, padx=6, pady=3
        )
        tk.Button(self._engineering_frame, text="Write AO", width=14, command=self._write_ao).grid(
            row=14, column=0, columnspan=2, padx=6, pady=3
        )
        tk.Button(self._engineering_frame, text="Run Loopback", width=14, command=self._run_loopback).grid(
            row=15, column=0, columnspan=2, padx=6, pady=3
        )
        tk.Label(
            self._engineering_frame,
            textvariable=self.engineering_status_var,
            justify=tk.LEFT,
            anchor="w",
            width=28,
        ).grid(row=16, column=0, columnspan=2, padx=6, pady=(4, 2), sticky="w")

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
        file_menu.add_command(label="Exit", command=self._on_close)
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
        # Local credential file. Create a default when it is missing. Never log its contents.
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
            self._run.configure(self._collect_run_params())
            self._append_log("Values updated")
        except RuntimeError as exc:
            messagebox.showerror("Update Values", str(exc))

    def _on_start(self) -> None:
        try:
            self._sync_output_gate()
            params = self._collect_run_params()
            self._instrument_service.set_engineering_override(params.engineering_override)
            self._run.configure(params)
            available = self._instrument_service.ai_channel_count
            if params.active_stations > available:
                self._append_log(
                    f"Active stations {params.active_stations} clamped to {available} inputs on this board"
                )
            self._start_dt = datetime.now()
            self.start_time_var.set(self._start_dt.strftime("%H:%M:%S"))
            self._settled = False
            self._run.start()
            self._running = True
            self._sync_from_run()
            if self._is_output_armed():
                self._append_log("Run started. Output was set to 0 V before the starting setpoint.")
            else:
                self._append_log("Run started (AO not armed; setpoint was not written)")
            self._start_worker()
            self._legacy_poll()
            self._tick()
        except RuntimeError as exc:
            self._running = False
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
        count = self._run.consume_sample_count()
        if count > 0:
            self._run.note_sample_window(count, 1.0)
        self.root.after(1000, self._tick)

    def _on_stop(self) -> None:
        # Freeze the ending voltage and counts before the screen fields are cleared.
        self._running = False
        try:
            if self._run.phase in (Phase.RUNNING, Phase.HOLDING):
                self._push_identity()
                self._run.stop()
        except RuntimeError as exc:
            messagebox.showerror("Stop", str(exc))
        self._stop_worker()
        self._clear_voltage_display()
        self._disconnect_if_needed()
        result = "FAIL"
        if self._run.frozen_record is not None and self._run.frozen_record.result:
            result = self._run.frozen_record.result
        self._ready_bar.configure(text=f"Stopped: {result}")
        self._append_log(f"Stopped ({result}). Output set to 0 V.")

    def _on_clear_ids(self) -> None:
        self.plate_var.set("")
        for idx in range(24):
            self._set_id_text(idx, "")
        self._append_log("IDs cleared")

    def _on_save(self) -> None:
        if not self._logged_in:
            messagebox.showerror("Save", "Not allowed: please log in first")
            return

        try:
            record = self._record_for_save()
        except RuntimeError as exc:
            messagebox.showerror("Save", str(exc))
            return

        path = filedialog.asksaveasfilename(
            parent=self.root,
            title="Write Data File",
            defaultextension=".dat",
            initialfile=record.suggested_filename(),
            filetypes=[("Data files", "*.dat"), ("All files", "*.*")],
        )
        if not path:
            return

        try:
            record.write(Path(path))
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
                elif line.startswith("m_holdMinutes"):
                    self.hold_minutes_var.set(line.split(maxsplit=1)[1])
                elif line.startswith("m_partNumber"):
                    self.part_number_var.set(line.split(maxsplit=1)[1])
                elif line.startswith("m_blockNumber"):
                    self.block_number_var.set(line.split(maxsplit=1)[1])
                elif line.startswith("m_quantityTested"):
                    self.qty_var.set(line.split(maxsplit=1)[1])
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
            self._instrument_service.set_engineering_override(bool(self.ao_override_var.get()))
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
            self._instrument_service.set_engineering_override(bool(self.ao_override_var.get()))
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

    def _collect_run_params(self) -> RunParams:
        active = self._parse_int(self.active_channels_var, "Active channels")
        if active < 1 or active > DISPLAY_ROWS:
            raise RuntimeError(f"Active channels must be between 1 and {DISPLAY_ROWS}")
        monitor = self._parse_int(self.monitor_channel_var, "Monitor channel")
        if monitor < 0:
            raise RuntimeError("Monitor channel must be >= 0")
        hold_minutes = self._parse_float(self.hold_minutes_var, "Hold (min)")
        if hold_minutes < 0:
            raise RuntimeError("Hold (min) must be >= 0")
        cal_hv = self._parse_float(self.cal_hv_var, "Calibrate HV")
        if cal_hv <= 0:
            raise RuntimeError("Calibrate HV must be positive")
        detector = "hysteresis_area" if self.pulse_detector_var.get() == "Hysteresis + Area" else "legacy"
        return RunParams(
            cal_hv=cal_hv,
            period_s=self._parse_int(self.period_var, "Period Length"),
            q_period_s=self._parse_int(self.q_period_var, "Quiet Period"),
            q_thresh=self._parse_float(self.q_thresh_var, "Quiet Threshold"),
            up_thresh=self._parse_float(self.up_thresh_var, "Upper Threshold"),
            pulse_width_ms=self._parse_float(self.low_thresh_var, "Pulse Width"),
            volt_incr=self._parse_float(self.volt_incr_var, "Voltage Increment"),
            rate_incr=self._parse_float(self.rate_incr_var, "Increase Rate"),
            start_voltage=self._parse_float(self.start_voltage_var, "Starting Voltage"),
            end_voltage=self._parse_float(self.end_voltage_var, "End Voltage"),
            active_stations=active,
            monitor_channel=monitor,
            ao_channel=self._parse_int(self.ao_channel_var, "AO channel"),
            hold_s=hold_minutes * 60.0,
            pulse_detector=detector,
            output_armed=self._is_output_armed(),
            engineering_override=bool(self.ao_override_var.get()),
            part_number=self.part_number_var.get().strip(),
            block_number=self.block_number_var.get().strip(),
            quantity_tested=self.qty_var.get().strip(),
            plate_id=self.plate_var.get().strip(),
            id_strings=[var.get() for var in self._id_vars],
        )

    def _push_identity(self) -> None:
        self._run.set_identity(
            id_strings=[var.get() for var in self._id_vars],
            plate_id=self.plate_var.get().strip(),
            part_number=self.part_number_var.get().strip(),
            block_number=self.block_number_var.get().strip(),
            quantity_tested=self.qty_var.get().strip(),
        )

    def _record_for_save(self) -> RunRecord:
        if self._run.phase in (Phase.RUNNING, Phase.HOLDING):
            self._push_identity()
            record = self._run.capture()
        elif self._run.frozen_record is not None and self._run.phase in (Phase.COMPLETE, Phase.STOPPED, Phase.ERROR):
            self._push_identity()
            record = self._run.capture()
        else:
            self._run.configure(self._collect_run_params())
            record = self._run.capture()
        record = record.with_identity(
            id_strings=[var.get() for var in self._id_vars],
            plate_id=self.plate_var.get().strip(),
            part_number=self.part_number_var.get().strip(),
            block_number=self.block_number_var.get().strip(),
            quantity_tested=self.qty_var.get().strip(),
        )
        if not self._running:
            widget_end = self._parse_float(self.end_voltage_var, "End Voltage")
            if widget_end != 0:
                record = replace(record, end_voltage=widget_end)
        return record

    def _autosave(self) -> None:
        try:
            self._push_identity()
            record = self._run.capture().with_identity(
                id_strings=[var.get() for var in self._id_vars],
                plate_id=self.plate_var.get().strip(),
                part_number=self.part_number_var.get().strip(),
                block_number=self.block_number_var.get().strip(),
                quantity_tested=self.qty_var.get().strip(),
            )
            directory = Path(RESULTS_DIRNAME)
            path = directory / record.suggested_filename()
            if path.exists():
                stamp = datetime.now().strftime("%H%M%S")
                path = directory / record.suggested_filename().replace(".dat", f"-{stamp}.dat")
            record.write(path)
            self._append_log(f"Saved {path}")
        except (OSError, RuntimeError) as exc:
            self._append_log(f"Auto-save failed: {exc}")

    def _clear_voltage_display(self) -> None:
        self.start_voltage_var.set("0")
        self.end_voltage_var.set("0")
        self.present_voltage_var.set("0")
        self.start_time_var.set("00:00:00")
        self.present_time_var.set("00:00:00")
        self.elapsed_time_var.set("00:00:00")

    def _disconnect_if_needed(self) -> None:
        if not self._connected:
            return
        try:
            msg = self._instrument_service.disconnect()
            self._append_log(msg)
        except RuntimeError as exc:
            self._append_log(f"Disconnect warning: {exc}")
        self._connected = False

    def _sync_from_run(self) -> None:
        snapshot = self._run.view()
        self._counts = list(snapshot.counts)
        self._counts_per_min = list(snapshot.counts_per_min)
        self.present_voltage_var.set(f"{snapshot.present_voltage_hv:.1f}")
        if snapshot.phase == Phase.HOLDING:
            remaining = format_hms(snapshot.hold_remaining_s)
            if snapshot.paused:
                self._ready_bar.configure(text=f"Paused, hold frozen: {remaining}")
            else:
                self._ready_bar.configure(text=f"Hold remaining: {remaining}")
        elif snapshot.phase == Phase.RUNNING:
            if snapshot.paused:
                self._ready_bar.configure(text="Paused")
            else:
                self._ready_bar.configure(text="Running")
        elif snapshot.phase == Phase.COMPLETE:
            result = snapshot.result or "FAIL"
            self._ready_bar.configure(text=f"Cycle complete: {result}")
        self._refresh_table()
        self._update_engineering_status(snapshot)

    def _update_engineering_status(self, snapshot: RunView | None = None) -> None:
        if snapshot is None:
            snapshot = self._run.view()
        mode = "RUN" if snapshot.phase in (Phase.RUNNING, Phase.HOLDING) else snapshot.phase.value.upper()
        paused = "YES" if snapshot.paused else "NO"
        hold = format_hms(snapshot.hold_remaining_s) if snapshot.phase == Phase.HOLDING else "--:--:--"
        result = snapshot.result or "--"
        status = (
            f"Mode: {mode}  Active: {snapshot.stations_scanned}  Mon: {snapshot.monitor_channel}\n"
            f"Sample/min: {snapshot.sample_rate:.1f}  Paused: {paused}\n"
            f"Clear t: {snapshot.quiet_time_s:.1f}/{snapshot.pause_clear_s:.0f}s  Hold: {hold}\n"
            f"Dest(V): {snapshot.destination_hv:.0f}  Pres(V): {snapshot.setpoint_hv:.0f}  Result: {result}"
        )
        self.engineering_status_var.set(status)

    def _legacy_poll(self) -> None:
        if self._shutting_down:
            return
        self._push_identity()
        self._sync_from_run()
        phase = self._run.phase
        if phase == Phase.COMPLETE and not self._settled:
            self._settle(complete=True)
            return
        if phase == Phase.ERROR and not self._settled:
            self._settle(complete=False)
            return
        if self._running:
            self.root.after(100, self._legacy_poll)

    def _settle(self, *, complete: bool) -> None:
        self._settled = True
        self._running = False
        self._stop_worker()
        self._autosave()
        self._clear_voltage_display()
        self._disconnect_if_needed()
        if complete:
            result = self._run.result or (self._run.frozen_record.result if self._run.frozen_record else "FAIL")
            self._ready_bar.configure(text=f"Cycle complete: {result}")
            self._append_log(f"Cycle complete: {result}. Output set to 0 V.")
            messagebox.showinfo("HV Tester", f"Cycle complete: {result}")
        else:
            detail = self._run.last_error or "Run stopped because of an error."
            self._ready_bar.configure(text="Run stopped on error. Output set to 0 V.")
            self._append_log(detail)
            messagebox.showerror("HV Tester", f"{detail}\nOutput set to 0 V.")

    def _start_worker(self) -> None:
        self._worker_thread = threading.Thread(target=self._worker_loop, name="hv-run", daemon=True)
        self._worker_thread.start()

    def _stop_worker(self) -> None:
        thread = self._worker_thread
        self._worker_thread = None
        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout=2.0)

    def _worker_loop(self) -> None:
        try:
            while self._running and self._run.phase in (Phase.RUNNING, Phase.HOLDING):
                try:
                    self._run.step()
                except Exception:
                    break
                if self._run.phase not in (Phase.RUNNING, Phase.HOLDING):
                    break
                time.sleep(0.001)
        except Exception as exc:
            self._run.fail_safe(exc)

    def _startup_safe_zero(self) -> None:
        if self._shutting_down or self._running or self._connected:
            return
        try:
            self._connect_if_needed()
            self._append_log("Startup output set to 0 V")
        except Exception as exc:
            self._append_log(f"Startup output zero skipped: {exc}")

    def _install_shutdown_hooks(self) -> None:
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        atexit.register(self._shutdown_outputs)
        if threading.current_thread() is threading.main_thread():
            for sig in (signal.SIGINT, signal.SIGTERM):
                try:
                    signal.signal(sig, self._on_os_signal)
                except (ValueError, OSError):
                    pass

    def _on_os_signal(self, signum: int, _frame: object) -> None:
        self._shutdown_outputs()
        raise SystemExit(128 + int(signum))

    def _shutdown_outputs(self) -> None:
        if self._shutting_down:
            return
        self._shutting_down = True
        self._running = False
        try:
            if self._run.phase in (Phase.RUNNING, Phase.HOLDING):
                self._push_identity()
                self._run.stop()
        except Exception:
            pass
        try:
            self._stop_worker()
        except Exception:
            pass
        try:
            self._run.shutdown()
        except Exception:
            pass
        self._connected = False

    def _on_close(self) -> None:
        self._shutdown_outputs()
        self.root.destroy()

    def show(self) -> None:
        self.root.mainloop()
