"""Shared defaults for the HV tester.

Production runs and the legacy screen photo used 8333 volts of high
voltage per volt of analog I/O. The legacy source initialized 83333,
which is ten times the value operators actually ran.
"""

from __future__ import annotations

# HV volts per analog volt.
# AO volts = commanded HV / CAL_HV. Present voltage = AI volts * CAL_HV.
DEFAULT_CAL_HV = 8333.0

# USB-2627 class: 16 single-ended inputs. Stations are AI0-AI7.
# The legacy HV monitor was single-ended input 24 on a DT3003. On this
# board that signal is wired to AI8.
DEFAULT_AI_CHANNELS = 16
DEFAULT_AO_CHANNELS = 2
DEFAULT_ACTIVE_STATIONS = 8
DEFAULT_MONITOR_CHANNEL = 8
DEFAULT_AO_CHANNEL = 0
DISPLAY_ROWS = 24

# The USB-2627 analog outputs are 0-10 V. A command above about 3.0 V
# is 25 kV at the production calibration and is refused unless an
# engineering override is set.
AO_MIN_V = 0.0
AO_FULL_SCALE_V = 10.0
AO_SAFE_LIMIT_V = 3.0

# Work instruction: hold at least 15 minutes at the ending voltage.
DEFAULT_HOLD_MINUTES = 15.0
DEFAULT_HOLD_S = DEFAULT_HOLD_MINUTES * 60.0

# Hard timer: paused clears only after this many consecutive seconds of
# zero new counts across every active station.
PAUSE_CLEAR_S = 10.0

RESULTS_DIRNAME = "results"
