def run() -> int:
    # Imported lazily so the process can import this module without Tk or a display.
    from hv_tester_gui.ui.main_window import MainWindow

    window = MainWindow()
    window.show()
    return 0
