"""Windows service wrapper.

The service ("GateDockTracker") supervises a child process `GateDockTracker.exe run`:
 * restarts it when it exits with code 3 (restart requested from the Settings page),
 * restarts it after a crash with back-off,
 * stops it cleanly when the service is stopped.
"""
from __future__ import annotations

import logging
import os
import subprocess
import sys
import threading
import time

SERVICE_NAME = "GateDockTracker"
DISPLAY_NAME = "Gate & Dock Tracker"
DESCRIPTION = "Third-party vehicle gate entry and dock time tracking web server."
RESTART_EXIT_CODE = 3
CREATE_NO_WINDOW = 0x08000000

try:
    import servicemanager
    import win32event
    import win32service
    import win32serviceutil
    HAVE_WIN32 = True
except ImportError:  # non-Windows / development
    HAVE_WIN32 = False


def _child_cmd() -> list[str]:
    if getattr(sys, "frozen", False):
        return [sys.executable, "run"]
    return [sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "gdt_server.py"), "run"]


if HAVE_WIN32:
    class GateDockService(win32serviceutil.ServiceFramework):
        _svc_name_ = SERVICE_NAME
        _svc_display_name_ = DISPLAY_NAME
        _svc_description_ = DESCRIPTION

        def __init__(self, args):
            super().__init__(args)
            self.stop_event = win32event.CreateEvent(None, 0, 0, None)
            self.child: subprocess.Popen | None = None
            self.running = True

        def SvcStop(self):  # noqa: N802
            self.ReportServiceStatus(win32service.SERVICE_STOP_PENDING)
            self.running = False
            win32event.SetEvent(self.stop_event)
            self._kill_child()

        def _kill_child(self):
            if self.child and self.child.poll() is None:
                self.child.terminate()
                try:
                    self.child.wait(15)
                except subprocess.TimeoutExpired:
                    self.child.kill()

        def SvcDoRun(self):  # noqa: N802
            from gdt_server import setup_logging
            setup_logging("service")
            log = logging.getLogger("service")
            servicemanager.LogMsg(servicemanager.EVENTLOG_INFORMATION_TYPE, servicemanager.PYS_SERVICE_STARTED,
                                  (self._svc_name_, ""))
            backoff = 2
            while self.running:
                started = time.time()
                log.info("starting server process")
                self.child = subprocess.Popen(_child_cmd(), creationflags=CREATE_NO_WINDOW)
                while self.running and self.child.poll() is None:
                    if win32event.WaitForSingleObject(self.stop_event, 1000) == win32event.WAIT_OBJECT_0:
                        break
                if not self.running:
                    break
                code = self.child.returncode
                if code == RESTART_EXIT_CODE:
                    log.info("restart requested")
                    backoff = 2
                    continue
                log.warning("server process exited with code %s; restarting in %ss", code, backoff)
                time.sleep(backoff)
                backoff = 2 if time.time() - started > 300 else min(backoff * 2, 60)
            self._kill_child()


def dispatch_or_console(console_fn) -> int:
    """Called with no arguments: host the service if started by SCM, else run in the console."""
    if not HAVE_WIN32:
        return console_fn()
    try:
        servicemanager.Initialize()
        servicemanager.PrepareToHostSingle(GateDockService)
        servicemanager.StartServiceCtrlDispatcher()
        return 0
    except Exception as e:  # noqa: BLE001  error 1063 = not started by the SCM
        if getattr(e, "winerror", None) == 1063:
            return console_fn()
        raise


def service_command(action: str) -> int:
    if not HAVE_WIN32:
        print("Windows service commands are available on Windows only.")
        return 1
    exe = sys.executable
    if action == "install":
        try:
            win32serviceutil.InstallService(
                None, SERVICE_NAME, DISPLAY_NAME, startType=win32service.SERVICE_AUTO_START,
                exeName=f'"{exe}"', description=DESCRIPTION)
        except Exception as e:  # noqa: BLE001
            if getattr(e, "winerror", None) != 1073:  # already exists
                raise
            win32serviceutil.ChangeServiceConfig(None, SERVICE_NAME, exeName=f'"{exe}"',
                                                 startType=win32service.SERVICE_AUTO_START)
        # restart the service automatically if the supervisor itself fails
        subprocess.run(["sc.exe", "failure", SERVICE_NAME, "reset=", "86400", "actions=",
                        "restart/5000/restart/10000/restart/30000"], capture_output=True, creationflags=CREATE_NO_WINDOW)
        print("Service installed")
    elif action == "remove":
        try:
            win32serviceutil.StopService(SERVICE_NAME)
            time.sleep(2)
        except Exception:  # noqa: BLE001
            pass
        try:
            win32serviceutil.RemoveService(SERVICE_NAME)
        except Exception:  # noqa: BLE001
            pass
        print("Service removed")
    elif action == "start":
        win32serviceutil.StartService(SERVICE_NAME)
    elif action == "stop":
        try:
            win32serviceutil.StopService(SERVICE_NAME)
        except Exception:  # noqa: BLE001
            pass
    elif action == "restart":
        win32serviceutil.RestartService(SERVICE_NAME)
    return 0
