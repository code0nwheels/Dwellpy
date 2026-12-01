"""Exit functionality for the Dwellpy application."""

import logging
import os
import signal
import sys
import threading

import psutil
from PyQt6.QtWidgets import QApplication

from ..ui.dialogs.exit_dialog import ExitDialog

logger = logging.getLogger(__name__)

# If the process is somehow still alive this long after a confirmed exit,
# it is killed. Normal shutdown takes well under a second.
EXIT_WATCHDOG_SECONDS = 5.0


class ExitManager:
    """Manages exit confirmation dialog and exit functionality."""

    def __init__(self, settings_manager, button_manager, parent_window=None):
        self.settings_manager = settings_manager
        self.button_manager = button_manager
        self.parent_window = parent_window
        self.ui_manager = None      # Set by the UI manager once it exists
        self.confirm_dialog = None  # Track confirmation dialog

        # Register button commands
        self.button_manager.register_command("EXIT", self.show_exit_dialog)
        self.button_manager.register_command("EXIT_YES", self.confirm_exit)
        self.button_manager.register_command("EXIT_NO", self.cancel_exit)

    def _force_kill_process_tree(self):
        """Forcefully kill the current process and all its children (last resort)."""
        try:
            current_pid = os.getpid()
            parent_process = psutil.Process(current_pid)

            # Terminate children first
            children = parent_process.children(recursive=True)
            for child in children:
                try:
                    child.terminate()
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    pass

            # Wait a bit for graceful termination, then force the rest
            _, alive = psutil.wait_procs(children, timeout=1)
            for p in alive:
                try:
                    p.kill()
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    pass

            # Finally, kill this process
            if sys.platform == "win32":
                os.kill(current_pid, signal.SIGTERM)
            else:
                os.kill(current_pid, signal.SIGKILL)

        except Exception:
            os._exit(1)

    def _start_exit_watchdog(self):
        """Guarantee the process ends even if normal shutdown hangs."""
        watchdog = threading.Timer(EXIT_WATCHDOG_SECONDS, self._force_kill_process_tree)
        watchdog.daemon = True  # Never keeps a cleanly exiting process alive
        watchdog.start()

    def show_exit_dialog(self):
        """Show exit confirmation dialog."""
        # Check if dialog is already open
        if self.confirm_dialog is not None and self.confirm_dialog.isVisible():
            self.confirm_dialog.raise_()
            self.confirm_dialog.activateWindow()
            return

        # Create confirmation dialog using the ExitDialog class
        self.confirm_dialog = ExitDialog(self.parent_window)

        # Connect signals
        self.confirm_dialog.yes_button.clicked.connect(self.confirm_exit)
        self.confirm_dialog.no_button.clicked.connect(self.cancel_exit)

        # Show the dialog
        self.confirm_dialog.show()

    def confirm_exit(self):
        """
        Exit the application after confirmation.

        Quits the Qt event loop so the normal shutdown path runs (stop
        polling, save settings, write the shutdown log entry). A watchdog
        kills the process if that has not finished within a few seconds.
        """
        self._start_exit_watchdog()

        try:
            if self.confirm_dialog and self.confirm_dialog.isVisible():
                self.confirm_dialog.close()
        except Exception:
            logger.exception("Error closing the exit dialog")

        # Never leave the mouse button held down by an unfinished dwell drag
        try:
            if self.ui_manager is not None:
                self.ui_manager.release_held_drag()
        except Exception:
            logger.exception("Error releasing a held drag on exit")

        try:
            if self.settings_manager:
                self.settings_manager.save_settings()
        except Exception:
            logger.exception("Error saving settings on exit")

        app = QApplication.instance()
        if app is not None:
            app.quit()
        else:
            sys.exit(0)

    def cancel_exit(self):
        """Cancel exit and close confirmation dialog."""
        if self.confirm_dialog and self.confirm_dialog.isVisible():
            self.confirm_dialog.close()
            self.confirm_dialog = None
