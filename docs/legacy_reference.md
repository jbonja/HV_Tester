# Legacy Reference Notes

Legacy hardware implementation is deprecated for active runtime use.
This note keeps migration references only.

## Reference Files
- ../HV Tester/Background/win95/src/DTACQ32.CPP
- ../HV Tester/Background/win95/src/DTACQ32.H
- ../HV Tester/Background/win95/src/Try1view.cpp
- ../HV Tester/Background/grok_report-7.pdf

## Migration Policy
- Do not add new production dependencies on DT/PCI-era APIs.
- Treat legacy code as behavior reference and test oracle only.
- Implement and validate all new I/O paths through MCC Universal Library.
