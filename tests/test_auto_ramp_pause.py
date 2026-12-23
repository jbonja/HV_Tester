"""Auto-ramp pause, hold-freeze, and pass/fail with a fake clock."""

from __future__ import annotations

import pytest

from hv_tester_gui.constants import (
    DEFAULT_ACTIVE_STATIONS,
    DEFAULT_CAL_HV,
    DEFAULT_HOLD_S,
    DEFAULT_MONITOR_CHANNEL,
    PAUSE_CLEAR_S,
)
from hv_tester_gui.services.clocks import ManualClock
from hv_tester_gui.services.fake_daq import FakeDaq
from hv_tester_gui.services.run_controller import Phase, RunController, RunParams


def _armed(**overrides: object) -> RunParams:
    params = RunParams(
        cal_hv=DEFAULT_CAL_HV,
        start_voltage=10000,
        end_voltage=23000,
        hold_s=DEFAULT_HOLD_S,
        output_armed=True,
        active_stations=DEFAULT_ACTIVE_STATIONS,
        monitor_channel=DEFAULT_MONITOR_CHANNEL,
        volt_incr=500,
        rate_incr=100,
        up_thresh=3.5,
        pulse_width_ms=2.5,
        q_thresh=2.5,
        period_s=600,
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


def _pulse(daq: FakeDaq, controller: RunController, station: int = 0) -> None:
    """Drive one legacy pulse so the selected station registers a count."""

    daq.ai_values[station] = 5.0
    controller.step()
    daq.ai_values[station] = 0.0
    controller.step()


def _wait_and_step(controller: RunController, clock: ManualClock, seconds: float) -> None:
    clock.advance(seconds)
    controller.step()


def test_single_count_on_any_active_station_pauses_the_ramp() -> None:
    controller, daq, clock = _controller()
    controller.start()
    _wait_and_step(controller, clock, PAUSE_CLEAR_S)
    assert controller.view().destination_hv == pytest.approx(10500)

    _wait_and_step(controller, clock, 1.0)
    assert controller.view().setpoint_hv > 10000
    assert controller.view().paused is False

    dest_before = controller.view().destination_hv
    _pulse(daq, controller, station=2)

    view = controller.view()
    assert controller.counts[2] == 1
    assert view.paused is True
    paused_setpoint = view.setpoint_hv
    assert view.destination_hv == pytest.approx(dest_before)
    assert view.counts_per_min[2] < 2.5

    _wait_and_step(controller, clock, 5.0)
    held = controller.view()
    assert held.paused is True
    assert held.setpoint_hv == pytest.approx(paused_setpoint)
    assert held.destination_hv == pytest.approx(dest_before)


def test_ten_seconds_of_zero_counts_clears_pause_and_steps_one_increment() -> None:
    controller, daq, clock = _controller(start_voltage=10000, end_voltage=23000)
    controller.start()
    _wait_and_step(controller, clock, PAUSE_CLEAR_S)
    dest_after_first = controller.view().destination_hv
    assert dest_after_first == pytest.approx(10500)

    # Reach the current destination so the next resume is a voltage increment.
    for _ in range(20):
        if controller.view().setpoint_hv + 1e-6 >= dest_after_first:
            break
        _wait_and_step(controller, clock, 1.0)
    assert controller.view().setpoint_hv == pytest.approx(dest_after_first)

    _pulse(daq, controller, station=0)
    assert controller.view().paused is True
    paused_dest = controller.view().destination_hv

    _wait_and_step(controller, clock, PAUSE_CLEAR_S - 0.1)
    still_paused = controller.view()
    assert still_paused.paused is True
    assert still_paused.destination_hv == pytest.approx(paused_dest)

    _wait_and_step(controller, clock, 0.1)
    resumed = controller.view()
    assert resumed.paused is False
    assert resumed.destination_hv == pytest.approx(paused_dest + 500)


def test_new_count_resets_the_ten_second_clear_timer() -> None:
    controller, daq, clock = _controller()
    controller.start()
    _wait_and_step(controller, clock, PAUSE_CLEAR_S)
    _pulse(daq, controller, station=1)
    assert controller.view().paused is True

    _wait_and_step(controller, clock, 9.0)
    assert controller.view().paused is True

    _pulse(daq, controller, station=1)
    assert controller.counts[1] == 2
    assert controller.view().paused is True

    _wait_and_step(controller, clock, 9.0)
    assert controller.view().paused is True

    _wait_and_step(controller, clock, 1.0)
    assert controller.view().paused is False


def test_count_during_hold_freezes_timer_and_resumes_from_elapsed() -> None:
    controller, daq, clock = _controller(start_voltage=17000, end_voltage=17000, hold_s=900)
    controller.start()
    assert controller.phase == Phase.HOLDING
    assert controller.hold_remaining_s == pytest.approx(900)

    _wait_and_step(controller, clock, 120)
    remaining_before = controller.hold_remaining_s
    assert remaining_before == pytest.approx(780)

    _pulse(daq, controller, station=3)
    frozen = controller.hold_remaining_s
    assert controller.view().paused is True
    assert frozen == pytest.approx(remaining_before)
    assert frozen != pytest.approx(900)

    clock.advance(5)
    assert controller.hold_remaining_s == pytest.approx(frozen)
    controller.step()
    assert controller.phase == Phase.HOLDING
    assert controller.view().paused is True
    assert controller.hold_remaining_s == pytest.approx(frozen)

    _wait_and_step(controller, clock, PAUSE_CLEAR_S - 5)
    assert controller.view().paused is False
    assert controller.phase == Phase.HOLDING
    assert controller.hold_remaining_s == pytest.approx(frozen)

    clock.advance(30)
    assert controller.hold_remaining_s == pytest.approx(frozen - 30)
    controller.step()
    assert controller.phase == Phase.HOLDING
    assert controller.hold_remaining_s == pytest.approx(frozen - 30)


def test_count_during_hold_does_not_fail_or_reset_the_hold() -> None:
    controller, daq, clock = _controller(start_voltage=17000, end_voltage=17000, hold_s=900)
    controller.start()
    _wait_and_step(controller, clock, 200)
    remaining_before = controller.hold_remaining_s
    assert remaining_before == pytest.approx(700)

    _pulse(daq, controller, station=0)
    assert controller.phase == Phase.HOLDING
    assert controller.view().paused is True
    assert controller.hold_remaining_s == pytest.approx(remaining_before)
    assert controller.result is None

    _wait_and_step(controller, clock, PAUSE_CLEAR_S)
    assert controller.view().paused is False
    assert controller.phase == Phase.HOLDING
    assert controller.hold_remaining_s == pytest.approx(remaining_before)
    assert controller.result is None

    clock.advance(remaining_before)
    controller.step()
    assert controller.phase == Phase.COMPLETE
    assert controller.result == "PASS"
    assert controller.frozen_record is not None
    assert controller.frozen_record.result == "PASS"
    assert controller.frozen_record.hold_duration_s == pytest.approx(900)
    assert controller.frozen_record.counts[0] == 1
    assert daq.ao_values[0] == 0.0


def test_clean_max_voltage_and_full_hold_evaluates_as_pass() -> None:
    controller, daq, clock = _controller(start_voltage=17000, end_voltage=17000, hold_s=900)
    controller.start()
    assert controller.phase == Phase.HOLDING

    clock.advance(900)
    controller.step()

    assert controller.phase == Phase.COMPLETE
    assert controller.result == "PASS"
    assert controller.frozen_record is not None
    assert controller.frozen_record.result == "PASS"
    assert "m_result PASS" in controller.frozen_record.render()
    assert daq.ao_values[0] == 0.0


def test_stopped_early_evaluates_as_fail() -> None:
    controller, _daq, clock = _controller(start_voltage=17000, end_voltage=17000, hold_s=900)
    controller.start()
    _wait_and_step(controller, clock, 60)
    record = controller.stop()

    assert controller.phase == Phase.STOPPED
    assert controller.result == "FAIL"
    assert record.result == "FAIL"


def test_stop_while_paused_with_unresolved_counts_is_fail() -> None:
    controller, daq, clock = _controller(start_voltage=17000, end_voltage=17000, hold_s=900)
    controller.start()
    _wait_and_step(controller, clock, 30)
    _pulse(daq, controller, station=4)
    assert controller.view().paused is True

    record = controller.stop()
    assert controller.phase == Phase.STOPPED
    assert record.result == "FAIL"
    assert record.counts[4] == 1
