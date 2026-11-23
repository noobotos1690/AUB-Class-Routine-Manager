"""Entry point for the AUB Class Routine Manager desktop app."""

from __future__ import annotations

import sys
import traceback
from datetime import datetime

MIN_WIDTH = 1180
MIN_HEIGHT = 740
WINDOW_WIDTH = 1400
WINDOW_HEIGHT = 880


def configure_kivy() -> None:
    """Configure Kivy before any window or GL context is created."""
    from kivy.config import Config

    Config.set("graphics", "width", str(WINDOW_WIDTH))
    Config.set("graphics", "height", str(WINDOW_HEIGHT))
    Config.set("graphics", "minimum_width", str(MIN_WIDTH))
    Config.set("graphics", "minimum_height", str(MIN_HEIGHT))
    Config.set("graphics", "resizable", "1")
    Config.set("graphics", "multisamples", "2")
    Config.set("kivy", "exit_on_escape", "0")
    Config.set("input", "mouse", "mouse,multitouch_on_demand")


def install_exception_hook() -> None:
    """Log unexpected failures and show a native dialog (windowed builds have no console)."""

    def handle(exc_type, exc_value, exc_tb) -> None:
        log_path = None
        try:
            from aub_routine import config

            log_dir = config.data_dir()
            log_dir.mkdir(parents=True, exist_ok=True)
            log_path = log_dir / "crash.log"
            with log_path.open("a", encoding="utf-8") as handle_file:
                handle_file.write(f"\n=== {datetime.now():%Y-%m-%d %H:%M:%S} ===\n")
                traceback.print_exception(exc_type, exc_value, exc_tb, file=handle_file)
        except Exception:  # noqa: BLE001 - logging must never mask the original error
            log_path = None

        message = (
            "AUB Class Routine Manager hit an unexpected error.\n\n"
            f"{exc_type.__name__}: {exc_value}"
        )
        if log_path is not None:
            message += f"\n\nDetails were saved to:\n{log_path}"
        try:
            import ctypes

            ctypes.windll.user32.MessageBoxW(  # type: ignore[attr-defined]
                None, message, "AUB Class Routine Manager", 0x10
            )
        except Exception:  # noqa: BLE001 - not on Windows / no GUI available
            pass
        sys.__excepthook__(exc_type, exc_value, exc_tb)

    sys.excepthook = handle


def main() -> int:
    install_exception_hook()
    configure_kivy()
    from aub_routine.app import AUBRoutineApp

    app = AUBRoutineApp()
    app.run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
