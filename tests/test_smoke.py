from hv_tester_gui.models.instrument import InstrumentConfig
from hv_tester_gui.services.instrument_service import InstrumentService


def test_instrument_service_roundtrip() -> None:
    service = InstrumentService()
    service.connect(InstrumentConfig(resource="SIM::INSTR"))
    result = service.send_command("*IDN?")
    assert "SIM::INSTR" in result


def test_analog_output_requires_arming() -> None:
    service = InstrumentService()
    service._config = InstrumentConfig(resource="MCC::USB-2627", allow_analog_output=False)

    try:
        service._ensure_output_armed(False)
    except RuntimeError as exc:
        assert "safety-gated" in str(exc)
    else:
        raise AssertionError("Expected RuntimeError when output is not armed")


def test_set_allow_analog_output_updates_gate() -> None:
    service = InstrumentService()
    service._connected_resource = "MCC::USB-2627"
    service._config = InstrumentConfig(resource="MCC::USB-2627", allow_analog_output=False)

    service.set_allow_analog_output(True)

    service._ensure_output_armed(True)


def test_write_analog_zeros_other_channels() -> None:
    class DummyRange:
        pass

    class DummyAOInfo:
        def __init__(self) -> None:
            self.supported_ranges = [DummyRange()]
            self.num_chans = 4

    class DummyDeviceInfo:
        def get_ao_info(self) -> DummyAOInfo:
            return DummyAOInfo()

    class DummyUL:
        def __init__(self) -> None:
            self.calls: list[tuple[int, int, object, float]] = []

        def v_out(self, board_num: int, channel: int, ao_range: object, volts: float) -> None:
            self.calls.append((board_num, channel, ao_range, volts))

    service = InstrumentService()
    service._mode = "mcc"
    service._connected_resource = "MCC::USB-2627"
    service._config = InstrumentConfig(resource="MCC::USB-2627", board_num=0, allow_analog_output=True)
    service._mcc_device_info = DummyDeviceInfo()
    service._mcc_ul = DummyUL()

    service.write_analog(ao_channel=1, volts=2.5, arm_output=True)

    dummy_ul = service._mcc_ul
    assert dummy_ul is not None
    assert len(dummy_ul.calls) == 4
    assert (0, 1, dummy_ul.calls[0][2], 2.5) in dummy_ul.calls
    zeroed = [(board, ch, volts) for board, ch, _rng, volts in dummy_ul.calls if ch != 1]
    assert zeroed == [(0, 0, 0.0), (0, 2, 0.0), (0, 3, 0.0)]
