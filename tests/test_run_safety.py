"""Safety behavior with a fake DAQ. No hardware and no display required."""

from __future__ import annotations

from datetime import datetime

import pytest

from hv_tester_gui.constants import (
    AO_FULL_SCALE_V,
    AO_SAFE_LIMIT_V,
    DEFAULT_ACTIVE_STATIONS,
    DEFAULT_CAL_HV,
    DEFAULT_HOLD_S,
    DEFAULT_MONITOR_CHANNEL,
)
from hv_tester_gui.models.instrument import InstrumentConfig
from hv_tester_gui.services.ao_limits import AoLimitError, apply_ao_limits
from hv_tester_gui.services.clocks import ManualClock
from hv_tester_gui.services.fake_daq import FakeDaq
from hv_tester_gui.services.instrument_service import InstrumentService
from hv_tester_gui.services.results_file import default_dat_text
from hv_tester_gui.services.run_controller import Phase, RunController, RunParams


def _armed(**overrides: object) -> RunParams:
    params = RunParams(
        cal_hv=DEFAULT_CAL_HV,
        start_voltage=17000,
        end_voltage=23000,
        hold_s=DEFAULT_HOLD_S,
        output_armed=True,
        active_stations=DEFAULT_ACTIVE_STATIONS,
        monitor_channel=DEFAULT_MONITOR_CHANNEL,
        part_number="PN10",
        block_number="B2",
        quantity_tested="6",
        plate_id="PN10",
    )
    for key, value in overrides.items():
        setattr(params, key, value)
    return params


def _controller(**overrides: object) -> tuple[RunController, FakeDaq, ManualClock]:
    daq = FakeDaq()
    clock = ManualClock()
    controller = RunController(daq, clock)
    controller.configure(_armed(**overrides))
    return controller, daq, clock


def test_gui_defaults_and_legacy_labels() -> None:
    pytest.importorskip("tkinter")
    import os
    import signal

    if not os.environ.get("DISPLAY"):
        pytest.skip("Tk window needs a display")

    import atexit

    from hv_tester_gui.ui.main_window import MainWindow

    previous_int = signal.getsignal(signal.SIGINT)
    previous_term = signal.getsignal(signal.SIGTERM)
    window = MainWindow()
    try:
        assert window.root.title() == "Incom - Face Plate Inspector"
        assert window.cal_hv_var.get() == "8333"
        assert window.active_channels_var.get() == "8"
        assert window.monitor_channel_var.get() == "8"
        assert window.hold_minutes_var.get() == "15"
        assert window.pulse_detector_var.get() == "Legacy"
        assert window.ao_override_var.get() is False
        labels: list[str] = []

        def walk(widget: object) -> None:
            cget = getattr(widget, "cget", None)
            if cget is not None:
                try:
                    labels.append(str(cget("text")))
                except Exception:
                    pass
            for child in widget.winfo_children():
                walk(child)

        walk(window.root)
        for expected in (
            "Calibrate HV:",
            "Hold (min):",
            "Face Plate ID:",
            "Block Number:",
            "Qty Tested:",
            "Pulse detector",
            "Upper Threshold (V):",
            "Quiet Threshold (cnt/min):",
        ):
            assert expected in labels
        assert window._ready_bar.cget("text") == "Ready"
    finally:
        atexit.unregister(window._shutdown_outputs)
        window._on_close()
        signal.signal(signal.SIGINT, previous_int)
        signal.signal(signal.SIGTERM, previous_term)


def test_package_imports_without_a_display() -> None:
    import hv_tester_gui.app as app
    import hv_tester_gui.main as entry

    assert callable(app.run)
    assert callable(entry.run)


def test_defaults_match_production_calibration_and_channel_map() -> None:
    params = RunParams()
    assert params.cal_hv == 8333
    assert params.cal_hv == DEFAULT_CAL_HV
    assert params.active_stations == 8
    assert params.monitor_channel == 8
    assert params.hold_s == 15 * 60

    text = default_dat_text()
    assert "m_calHV 8333.0000" in text
    assert "83333" not in text


def test_startup_zero_precedes_the_setpoint() -> None:
    controller, daq, _clock = _controller()
    controller.start()

    assert daq.writes[0] == (0, 0.0)
    assert daq.writes[1] == (1, 0.0)
    assert daq.ao_values[0] == pytest.approx(17000 / 8333)


def test_stop_returns_ao_to_zero_and_keeps_the_ending_voltage() -> None:
    controller, daq, _clock = _controller(start_voltage=10000, end_voltage=23000)
    controller.start()
    assert daq.ao_values[0] == pytest.approx(10000 / 8333)
    controller.counts[1] = 3
    controller.params.id_strings[1] = "SN-B"

    record = controller.stop()

    assert daq.ao_values[0] == 0.0
    assert all(value == 0.0 for value in daq.ao_values.values())
    assert controller.phase == Phase.STOPPED
    assert record.end_voltage == 23000
    assert record.achieved_voltage == pytest.approx(10000)
    assert record.counts[1] == 3
    text = record.render()
    assert "m_endVoltage 23000.0000" in text
    assert "m_endVoltage 0.0000" not in text
    assert "2\t3\tSN-B" in text
    assert controller.view().setpoint_hv == 0


def test_completion_holds_then_zeros_and_saves_the_run() -> None:
    controller, daq, clock = _controller(start_voltage=17000, end_voltage=17000, hold_s=900)
    controller.start()
    assert controller.phase == Phase.HOLDING
    assert controller.hold_remaining_s == pytest.approx(900)
    assert daq.ao_values[0] == pytest.approx(17000 / 8333)

    clock.advance(600)
    controller.step()
    assert controller.phase == Phase.HOLDING
    assert controller.hold_remaining_s == pytest.approx(300)
    assert daq.ao_values[0] == pytest.approx(17000 / 8333)

    clock.advance(300)
    controller.counts[0] = 4
    controller.params.id_strings[0] = "SN1"
    controller.step()

    assert controller.phase == Phase.COMPLETE
    assert daq.ao_values[0] == 0.0
    record = controller.frozen_record
    assert record is not None
    assert record.end_voltage == 17000
    assert record.hold_duration_s == pytest.approx(900)
    assert record.counts[0] == 4
    text = record.render()
    assert "m_endVoltage 17000.0000" in text
    assert "m_holdDuration 900.0000" in text
    assert "m_calHV 8333.0000" in text
    assert "1\t4\tSN1" in text
    assert record.suggested_filename(when=datetime(2026, 12, 13)) == "PN10-B2-6-20261213.dat"

    path_name = record.suggested_filename(when=datetime(2026, 12, 13))
    assert path_name.count("-") == 3


def test_exception_returns_ao_to_zero() -> None:
    controller, daq, _clock = _controller()
    controller.start()
    assert daq.ao_values[0] != 0
    daq.fail_reads = True

    with pytest.raises(RuntimeError, match="simulated DAQ read failure"):
        controller.step()

    assert controller.phase == Phase.ERROR
    assert daq.ao_values[0] == 0.0
    assert controller.frozen_record is not None
    assert controller.frozen_record.end_voltage == 23000


def test_close_zeros_before_release() -> None:
    controller, daq, _clock = _controller()
    controller.start()
    assert daq.ao_values[0] != 0

    controller.close()

    assert daq.released
    assert daq.release_after_writes == len(daq.writes)
    assert daq.writes[-1][1] == 0.0
    assert all(value == 0.0 for value in daq.ao_values.values())
    assert controller.frozen_record is not None
    assert controller.frozen_record.end_voltage == 23000
    controller.close()
    assert daq.release_after_writes == len(daq.writes)


def test_overvoltage_guard_clamps_and_refuses() -> None:
    assert apply_ao_limits(2.76) == pytest.approx(2.76)
    assert apply_ao_limits(AO_SAFE_LIMIT_V) == AO_SAFE_LIMIT_V
    assert apply_ao_limits(-2) == 0.0
    assert apply_ao_limits(12, engineering_override=True) == AO_FULL_SCALE_V

    with pytest.raises(AoLimitError):
        apply_ao_limits(3.1)

    controller, daq, _clock = _controller(start_voltage=40000, end_voltage=40000)
    with pytest.raises(AoLimitError):
        controller.start()
    assert daq.ao_values[0] == 0.0
    assert controller.phase == Phase.ERROR

    allowed, allowed_daq, _allowed_clock = _controller(
        start_voltage=40000,
        end_voltage=40000,
        engineering_override=True,
    )
    allowed.start()
    assert allowed_daq.ao_values[0] == pytest.approx(40000 / 8333)


def test_default_scan_is_eight_stations_and_monitor_ai8() -> None:
    daq = FakeDaq()
    controller = RunController(daq, ManualClock())
    controller.start()
    daq.reads.clear()
    controller.step()

    assert set(daq.reads) == set(range(9))
    assert 8 in daq.reads
    assert all(channel <= 8 for channel in daq.reads)


def test_scan_never_reads_channels_the_board_does_not_have() -> None:
    daq = FakeDaq(ai_channels=16)
    clock = ManualClock()
    controller = RunController(daq, clock)
    controller.configure(_armed(active_stations=24, monitor_channel=8, output_armed=False, start_voltage=0, end_voltage=0))
    controller.start()
    daq.reads.clear()
    controller.step()

    assert daq.reads
    assert max(daq.reads) == 15
    assert 15 in daq.reads
    assert all(channel < 16 for channel in daq.reads)

    missing = RunController(FakeDaq(), ManualClock())
    missing.configure(_armed(monitor_channel=24, output_armed=True, start_voltage=5000))
    with pytest.raises(RuntimeError, match="AI24"):
        missing.start()
    assert missing.phase == Phase.ERROR


def test_legacy_pulse_counts_a_sample_above_threshold() -> None:
    daq = FakeDaq()
    daq.ai_values[0] = 5.0
    controller = RunController(daq, ManualClock())
    controller.configure(
        RunParams(
            start_voltage=0,
            end_voltage=0,
            up_thresh=3.5,
            pulse_width_ms=0.25,
            output_armed=False,
            active_stations=8,
            monitor_channel=8,
            q_thresh=2.5,
            period_s=60,
        )
    )
    controller.start()
    controller.step()
    daq.ai_values[0] = 0.0
    controller.step()
    assert controller.counts[0] == 1


def test_sim_connect_and_disconnect_zero_the_output() -> None:
    service = InstrumentService()
    service.connect(InstrumentConfig(resource="SIM::INSTR"))
    assert service.ao_history
    assert all(volts == 0.0 for _channel, volts in service.ao_history)

    service.write_analog(0, 2.0)
    assert service.ao_history[-1] == (0, 2.0)
    service.disconnect()
    assert service.ao_history[-1][1] == 0.0

    with pytest.raises(AoLimitError):
        service.connect(InstrumentConfig(resource="SIM::INSTR"))
        service.write_analog(0, 5.0)


def test_connect_writes_zero_before_returning(monkeypatch: pytest.MonkeyPatch) -> None:
    service = InstrumentService()
    events: list[tuple[str, int, float]] = []

    class UL:
        def v_out(self, board_num: int, channel: int, ao_range: object, volts: float) -> None:
            del board_num, ao_range
            events.append(("v_out", channel, volts))

        def release_daq_device(self, board_num: int) -> None:
            events.append(("release", board_num, 0.0))

    class AO:
        supported_ranges = [object()]
        num_chans = 2

    class Info:
        product_name = "USB-2627"

        def get_ao_info(self) -> AO:
            return AO()

        def get_ai_info(self) -> object:
            class AI:
                num_chans = 8

            return AI()

    def fake_connect(resource: str) -> str:
        service._mode = "mcc"
        service._connected_resource = resource
        service._mcc_ul = UL()
        service._mcc_device_info = Info()
        service._mcc_ao_range = object()
        return "connected"

    monkeypatch.setattr(service, "_connect_mcc", fake_connect)
    service.connect(InstrumentConfig(resource="MCC::USB-2627", allow_analog_output=True))

    assert events
    assert all(event[0] == "v_out" and event[2] == 0.0 for event in events)
    assert service.ai_channel_count == 16

    service.write_analog(0, 2.5, arm_output=True)
    service.disconnect()
    release_at = next(index for index, event in enumerate(events) if event[0] == "release")
    assert events[release_at - 1][0] == "v_out"
    assert events[release_at - 1][2] == 0.0
    assert all(event[0] != "release" or index == release_at for index, event in enumerate(events))


def test_mcc_write_refuses_above_the_safe_limit() -> None:
    class DummyRange:
        pass

    class DummyAOInfo:
        def __init__(self) -> None:
            self.supported_ranges = [DummyRange()]
            self.num_chans = 2

    class DummyDeviceInfo:
        def get_ao_info(self) -> DummyAOInfo:
            return DummyAOInfo()

    class DummyUL:
        def __init__(self) -> None:
            self.calls: list[float] = []

        def v_out(self, board_num: int, channel: int, ao_range: object, volts: float) -> None:
            del board_num, channel, ao_range
            self.calls.append(volts)

    service = InstrumentService()
    service._mode = "mcc"
    service._connected_resource = "MCC::USB-2627"
    service._config = InstrumentConfig(resource="MCC::USB-2627", allow_analog_output=True)
    service._mcc_device_info = DummyDeviceInfo()
    service._mcc_ul = DummyUL()

    with pytest.raises(AoLimitError):
        service.write_analog(0, 5.0, arm_output=True)
    assert service._mcc_ul.calls == []

    service._config.engineering_override = True
    service.write_analog(0, 12.0, arm_output=True)
    assert service._mcc_ul.calls[-1] == 10.0

    service.write_analog(0, -4.0, arm_output=True)
    assert service._mcc_ul.calls[-1] == 0.0
