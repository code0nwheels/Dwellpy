"""Bootstrap module for platform-specific setup and initialization."""

from .platform_setup import create_linux_desktop_file, setup_signal_handlers

__all__ = ['create_linux_desktop_file', 'setup_signal_handlers']
