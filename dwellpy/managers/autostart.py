"""Start-at-login integration for each operating system.

Linux uses an XDG autostart entry, Windows a Task Scheduler task and macOS
a launchd Launch Agent. Every function returns ``(success, error_message)``;
``error_message`` is empty on success and suitable for showing to the user.
"""

import logging

logger = logging.getLogger(__name__)


def apply_auto_start(enabled: bool) -> tuple[bool, str]:
    """
    Apply auto-start setting to the operating system.
    Currently supports Linux (XDG autostart), Windows (Task Scheduler), and macOS (launchd).
    
    Args:
        enabled: Whether to enable or disable auto-start
        
    Returns:
        Tuple of (success: bool, error_message: str). error_message is empty on success.
    """
    import platform
    if platform.system() == 'Linux':
        return _apply_linux_autostart(enabled)
    elif platform.system() == 'Windows':
        return _apply_windows_autostart(enabled)
    elif platform.system() == 'Darwin':
        return _apply_macos_autostart(enabled)
    else:
        error_message = f"Auto-start not supported on {platform.system()}"
        logger.warning(error_message)
        return False, error_message
        

def _apply_linux_autostart(enabled: bool) -> tuple[bool, str]:
    """
    Apply Linux XDG autostart configuration.
    
    Args:
        enabled: Whether to enable or disable auto-start
        
    Returns:
        Tuple of (success: bool, error_message: str). error_message is empty on success.
    """
    import os
    
    autostart_dir = os.path.expanduser("~/.config/autostart")
    autostart_file = os.path.join(autostart_dir, "dwellpy.desktop")
    desktop_file = os.path.expanduser("~/.local/share/applications/dwellpy.desktop")
    
    try:
        if enabled:
            # Create autostart directory if it doesn't exist
            os.makedirs(autostart_dir, exist_ok=True)
            
            # Check if the main desktop file exists
            if os.path.exists(desktop_file):
                # Copy the main desktop file to autostart
                import shutil
                shutil.copy2(desktop_file, autostart_file)
                logger.info(f"Auto-start enabled: copied {desktop_file} to {autostart_file}")
            else:
                # Create a basic autostart entry using the current executable path
                import sys
                
                # Get the executable path
                if getattr(sys, 'frozen', False):
                    # Running as PyInstaller executable
                    executable_path = sys.executable
                else:
                    # Running from source or a pip install
                    executable_path = f"{sys.executable} -m dwellpy"
                
                autostart_content = f"""[Desktop Entry]
Type=Application
Name=Dwellpy
Comment=Accessibility dwell clicker for motor disabilities
Exec={executable_path}
Icon=accessibility
Terminal=false
NoDisplay=false
Hidden=false
X-GNOME-Autostart-enabled=true
StartupNotify=false
Categories=Accessibility;Utility;
Keywords=accessibility;dwell;click;motor;disability;
"""
                with open(autostart_file, 'w', encoding='utf-8') as f:
                    f.write(autostart_content)
                logger.info(f"Auto-start enabled: created {autostart_file} with executable: {executable_path}")
            return True, ""
        else:
            # Remove autostart file
            if os.path.exists(autostart_file):
                os.remove(autostart_file)
                logger.info(f"Auto-start disabled: removed {autostart_file}")
            return True, ""
    except Exception as e:
        error_message = f"Failed to configure auto-start: {str(e)}"
        logger.error(f"Error applying auto-start setting: {e}", exc_info=True)
        return False, error_message


def _apply_windows_autostart(enabled: bool) -> tuple[bool, str]:
    """
    Apply Windows auto-start configuration using Task Scheduler COM interface.
    Creates a scheduled task with highest privileges for optimal accessibility support.
    
    Args:
        enabled: Whether to enable or disable auto-start
        
    Returns:
        Tuple of (success: bool, error_message: str). error_message is empty on success.
    """
    import os
    import sys
    try:
        import win32com.client
    except ImportError:
        message = "Auto-start needs the 'pywin32' package, which is not installed."
        logger.error(message)
        return False, message
    
    task_name = "Dwellpy"
    try:
        if enabled:
            # Create a permanent batch file for all installation types
            # This provides a consistent, reliable approach that works for:
            # - PyInstaller executables
            # - Source installs 
            # - Pip installs
            batch_dir = os.path.join(os.path.expanduser("~"), ".dwellpy")
            os.makedirs(batch_dir, exist_ok=True)
            batch_file = os.path.join(batch_dir, "dwellpy_autostart.bat")
            vbs_file = os.path.join(batch_dir, "dwellpy_autostart.vbs")
                    # Determine the appropriate command based on installation type
            if getattr(sys, 'frozen', False):
                # PyInstaller executable - run the exe directly
                command = sys.executable
            else:
                # Source install or pip install - use python -m dwellpy
                command = f'{sys.executable} -m dwellpy'
            
            # Create VBScript that runs the command completely silently (no window at all)
            # In VBScript, we need to escape quotes by doubling them
            escaped_command = command.replace('"', '""')
            vbs_content = f'CreateObject("Wscript.Shell").Run """{escaped_command}""", 0, False'
            
            # Write the VBScript file
            with open(vbs_file, 'w') as f:
                f.write(vbs_content)
            
            # Create a batch file that calls the VBScript (for fallback)
            batch_content = f'@echo off\ncscript //nologo "{vbs_file}"\n'
            
            # Write the batch file
            with open(batch_file, 'w') as f:
                f.write(batch_content)
            
            # Use the VBScript file for Task Scheduler (most reliable)
            exec_path = vbs_file
            start_dir = batch_dir
            arguments = ""
            
            try:
                # Initialize the scheduler
                scheduler = win32com.client.Dispatch('Schedule.Service')
                scheduler.Connect()
                
                # Get the root task folder
                root_folder = scheduler.GetFolder('\\')
                
                # Create a new task definition
                task_def = scheduler.NewTask(0)
                
                # Set registration info
                task_def.RegistrationInfo.Description = 'Dwellpy Auto-start'
                task_def.RegistrationInfo.Author = 'code0nwheels'
                task_def.Principal.UserId = ""  # Empty string means current user
                
                # Set principal (run with highest privileges)
                task_def.Principal.RunLevel = 1  # 1 = Highest privileges
                
                # Set task settings
                task_def.Settings.Enabled = True
                task_def.Settings.StartWhenAvailable = True
                task_def.Settings.DisallowStartIfOnBatteries = False
                task_def.Settings.StopIfGoingOnBatteries = False
                task_def.Settings.ExecutionTimeLimit = "PT0S"  # No time limit
                
                # Create a logon trigger
                trigger = task_def.Triggers.Create(9)  # 9 = TASK_TRIGGER_LOGON
                trigger.Enabled = True
                
                # Create the action
                action = task_def.Actions.Create(0)  # 0 = TASK_ACTION_EXEC
                action.Path = exec_path
                action.Arguments = arguments
                action.WorkingDirectory = start_dir  # Set working directory to executable/script directory
                
                # Register the task (create or update if exists)
                root_folder.RegisterTaskDefinition(
                    task_name,
                    task_def,
                    6,  # 6 = TASK_CREATE_OR_UPDATE
                    None,  # User - defaults to current user
                    None,  # Password
                    3      # 3 = TASK_LOGON_INTERACTIVE_TOKEN
                )
                
                logger.info(f"Auto-start enabled: created scheduled task '{task_name}' using VBScript: {exec_path}")
                return True, ""
                
            except Exception as e:
                user_message = f"Failed to enable auto-start using Windows Task Scheduler.\n\nError details: {str(e)}"
                logger.error(f"Error creating Windows scheduled task: {e}", exc_info=True)
                return False, user_message
        else:
            # Remove the scheduled task
            try:
                # Initialize the scheduler
                scheduler = win32com.client.Dispatch('Schedule.Service')
                scheduler.Connect()
                root_folder = scheduler.GetFolder('\\')
                
                # Check if the task exists before trying to delete
                try:
                    root_folder.DeleteTask(task_name, 0)
                    logger.info(f"Auto-start disabled: removed scheduled task '{task_name}'")
                            # Also clean up batch and VBScript files if they exist
                    batch_dir = os.path.join(os.path.expanduser("~"), ".dwellpy")
                    batch_file = os.path.join(batch_dir, "dwellpy_autostart.bat")
                    vbs_file = os.path.join(batch_dir, "dwellpy_autostart.vbs")
                    
                    # Clean up batch file
                    if os.path.exists(batch_file):
                        try:
                            os.remove(batch_file)
                            logger.info(f"Auto-start disabled: cleaned up batch file {batch_file}")
                        except Exception as cleanup_error:
                            logger.warning(f"Could not clean up batch file {batch_file}: {cleanup_error}")
                    
                    # Clean up VBScript file
                    if os.path.exists(vbs_file):
                        try:
                            os.remove(vbs_file)
                            logger.info(f"Auto-start disabled: cleaned up VBScript file {vbs_file}")
                        except Exception as cleanup_error:
                            logger.warning(f"Could not clean up VBScript file {vbs_file}: {cleanup_error}")
                    
                    return True, ""
                except Exception as e:
                    # Task might not exist, which is fine
                    if "cannot find" in str(e).lower() or "not found" in str(e).lower():
                        logger.info(f"Auto-start disabled: scheduled task '{task_name}' was not found (already disabled)")
                                # Still try to clean up batch and VBScript files if they exist
                        batch_dir = os.path.join(os.path.expanduser("~"), ".dwellpy")
                        batch_file = os.path.join(batch_dir, "dwellpy_autostart.bat")
                        vbs_file = os.path.join(batch_dir, "dwellpy_autostart.vbs")
                        
                        # Clean up batch file
                        if os.path.exists(batch_file):
                            try:
                                os.remove(batch_file)
                                logger.info(f"Auto-start disabled: cleaned up batch file {batch_file}")
                            except Exception as cleanup_error:
                                logger.warning(f"Could not clean up batch file {batch_file}: {cleanup_error}")
                        
                        # Clean up VBScript file
                        if os.path.exists(vbs_file):
                            try:
                                os.remove(vbs_file)
                                logger.info(f"Auto-start disabled: cleaned up VBScript file {vbs_file}")
                            except Exception as cleanup_error:
                                logger.warning(f"Could not clean up VBScript file {vbs_file}: {cleanup_error}")
                        
                        return True, ""
                    else:
                        # Re-raise other errors
                        user_message = f"Failed to disable auto-start.\n\nError details: {str(e)}"
                        logger.error(f"Error removing scheduled task: {e}", exc_info=True)
                        return False, user_message
            except Exception as e:
                user_message = f"An unexpected error occurred while disabling auto-start.\n\nError details: {str(e)}"
                logger.error(f"Error removing Windows scheduled task: {e}", exc_info=True)
                return False, user_message
    except PermissionError as e:
        user_message = "Permission denied when configuring auto-start.\n\nPlease run Dwellpy as Administrator to modify scheduled tasks."
        logger.error(f"Permission denied when configuring Windows auto-start. Please run Dwellpy as Administrator to modify scheduled tasks. Error: {e}")
        return False, user_message
    except win32com.client.pywintypes.com_error as e:
        user_message = f"COM error when configuring auto-start. Error code: {e.hresult}\n\nPlease run Dwellpy as Administrator to modify scheduled tasks."
        logger.error(f"COM error when configuring Windows auto-start: {e}", exc_info=True)
        return False, user_message
    except Exception as e:
        user_message = f"An unexpected error occurred while configuring auto-start.\n\nError details: {str(e)}"
        logger.error(f"Error applying Windows auto-start setting: {e}", exc_info=True)
        return False, user_message


def _apply_macos_autostart(enabled: bool) -> tuple[bool, str]:
    """
    Apply macOS auto-start configuration using launchd.
    Creates a Launch Agent plist file for user login.
    
    Args:
        enabled: Whether to enable or disable auto-start
        
    Returns:
        Tuple of (success: bool, error_message: str). error_message is empty on success.
    """
    import os
    import sys
    import plistlib
    
    launchagents_dir = os.path.expanduser("~/Library/LaunchAgents")
    plist_filename = "com.dwellpy.accessibility.plist"
    plist_path = os.path.join(launchagents_dir, plist_filename)
    
    try:
        if enabled:
            # Get the executable path
            if getattr(sys, 'frozen', False):
                # Running as PyInstaller executable
                executable_path = sys.executable
                program_arguments = [executable_path]
            else:
                # Running from source or a pip install
                program_arguments = [sys.executable, '-m', 'dwellpy']
            
            # Create launch agent plist data
            plist_data = {
                'Label': 'com.dwellpy.accessibility',
                'ProgramArguments': program_arguments,
                'RunAtLoad': True,
                'KeepAlive': False,
                'ProcessType': 'Interactive'  # Allows GUI applications
            }
            
            # Ensure the LaunchAgents directory exists
            os.makedirs(launchagents_dir, exist_ok=True)
            
            # Write the plist file
            with open(plist_path, 'wb') as f:
                plistlib.dump(plist_data, f)
            
            logger.info(f"Auto-start enabled: created Launch Agent at {plist_path} with executable: {' '.join(program_arguments)}")
        else:
            # Remove the plist file
            if os.path.exists(plist_path):
                os.remove(plist_path)
                logger.info(f"Auto-start disabled: removed Launch Agent {plist_path}")
            else:
                logger.info(f"Auto-start disabled: Launch Agent {plist_path} was not found (already disabled)")
        return True, ""
                
    except Exception as e:
        error_message = f"Error applying macOS auto-start setting: {e}"
        logger.error(error_message, exc_info=True)
        return False, error_message
