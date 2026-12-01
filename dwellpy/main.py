#!/usr/bin/env python3
"""Main application entry point for Dwellpy."""

import os
import sys

from PyQt6.QtCore import QLockFile
from PyQt6.QtWidgets import QApplication, QMessageBox

from . import __version__
from .bootstrap import create_linux_desktop_file, setup_signal_handlers
from .config.constants import APP_NAME
from .managers.lifecycle import ApplicationLifecycle, ComponentInitializer
from .utils.helpers import get_user_data_directory
from .utils.logging_config import (
    setup_logging,
    get_logger,
    log_application_start
)
from .utils.platform import ensure_windows_dpi_awareness


def acquire_single_instance_lock(lock_path=None):
    """
    Try to become the only running Dwellpy.

    Two instances would both click on every dwell. Returns the held
    QLockFile (keep a reference for the life of the process), or None if
    another instance already holds it.
    """
    if lock_path is None:
        directory = get_user_data_directory()
        os.makedirs(directory, exist_ok=True)
        lock_path = os.path.join(directory, "dwellpy.lock")

    lock = QLockFile(lock_path)
    # Never treat a lock as stale by age; Qt still reclaims it if the
    # process that created it is no longer running.
    lock.setStaleLockTime(0)
    if lock.tryLock(0):
        return lock
    return None


def install_exception_hook(logger, get_ui):
    """
    Log unhandled exceptions instead of letting them kill the process.

    PyQt aborts the whole application when a slot raises and no hook is
    installed. For a tool someone depends on to use their computer, a
    logged error is far better than vanishing - and if a dwell drag was in
    progress the mouse button must not be left held down.
    """
    def hook(exc_type, exc_value, exc_traceback):
        if issubclass(exc_type, KeyboardInterrupt):
            sys.__excepthook__(exc_type, exc_value, exc_traceback)
            return
        logger.critical("Unhandled exception", exc_info=(exc_type, exc_value, exc_traceback))
        try:
            ui = get_ui()
            if ui is not None:
                ui.release_held_drag()
        except Exception:
            logger.exception("Could not release a held drag after an unhandled exception")

    sys.excepthook = hook
    return hook


class DwellpyApplication:
    """Main application class that coordinates all components."""
    
    def __init__(self):
        """Initialize the application."""
        # Setup logging first
        setup_logging()
        self.logger = get_logger(__name__)
        log_application_start(__version__)
        
        self.logger.info("Initializing Dwellpy application...")
        
        # Create Linux desktop file for system integration
        create_linux_desktop_file()
        
        # Configure DPI awareness before Qt creates any windows
        ensure_windows_dpi_awareness()

        # Create Qt application
        self.app = QApplication(sys.argv)
        self.app.setApplicationName(APP_NAME)
        self.app.setApplicationVersion(__version__)

        # Refuse to run twice: two instances would both click on every dwell
        self.instance_lock = acquire_single_instance_lock()
        if self.instance_lock is None:
            self.logger.warning("Another Dwellpy instance is already running; exiting")
            QMessageBox.information(None, APP_NAME, "Dwellpy is already running.")
            sys.exit(0)

        # From here on, an unexpected error is logged rather than fatal
        self.ui = None
        install_exception_hook(self.logger, lambda: self.ui)
        
        # Quit cleanly on Ctrl+C / termination signals
        setup_signal_handlers(self.app)
        
        # Initialize lifecycle and component managers
        self.lifecycle = ApplicationLifecycle(self.app, self.logger)
        self.component_initializer = ComponentInitializer(self.logger)
        
        # Initialize core managers
        self.components = self.component_initializer.initialize_managers()
        
        # Create UI components
        self.ui = self.component_initializer.initialize_ui(self.components)
        
        # Connect all components
        self.component_initializer.connect_components(self.ui, self.components)
        
        # Configure adaptive polling
        self.component_initializer.configure_adaptive_polling(
            self.components['input_manager'], 
            self.components['settings_manager']
        )
        
        # Setup application icon
        self.lifecycle.setup_application_icon()
        
        # Setup application state
        self.running = False
        
        self.logger.info("Application initialization completed")
    
    def _cleanup(self) -> None:
        """Clean up application resources."""
        self.lifecycle._cleanup(
            self.ui,
            self.components['input_manager'],
            self.components['settings_manager'],
            self.components['feedback_manager']
        )
    
    def start(self) -> None:
        """Start the dwell clicker application."""
        self.lifecycle.start(
            self.ui,
            self.components['input_manager'],
            self.components['window_manager'],
            self.components['settings_manager'],
            self.components['feedback_manager']
        )
    
    def stop(self) -> None:
        """Stop the application gracefully."""
        self.lifecycle.stop(
            self.ui,
            self.components['input_manager'],
            self.components['settings_manager'],
            self.components['feedback_manager']
        )


def main() -> None:
    """Main entry point for the application."""
    try:
        # Create and start the dwell clicker application
        app = DwellpyApplication()
        app.start()
    except Exception as e:
        # If logging isn't set up yet, fall back to basic error handling
        try:
            logger = get_logger(__name__)
            logger.critical(f"Fatal error in main(): {e}", exc_info=True)
        except Exception:
            # Last resort - print to stderr
            import traceback
            print(f"FATAL ERROR: {e}", file=sys.stderr)
            traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
