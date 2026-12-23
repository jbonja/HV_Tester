from dataclasses import dataclass


@dataclass
class InstrumentConfig:
    resource: str
    timeout_ms: int = 2000
    baud_rate: int = 9600
    board_num: int = 0
    allow_analog_output: bool = False
    engineering_override: bool = False
