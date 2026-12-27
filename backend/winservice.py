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


_setup_logging = None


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
            if _setup_logging:
                try:
                    _setup_logging("service")
                except Exception:  # noqa: BLE001  logging must never stop the service
                    pass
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


def dispatch_or_console(console_fn, setup_logging=None) -> int:
    """Called with no arguments: host the service if started by SCM, else run in the console."""
    global _setup_logging
    _setup_logging = setup_logging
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


def _sc(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["sc.exe", *args], capture_output=True, text=True, creationflags=CREATE_NO_WINDOW)


def service_state() -> str:
    """'missing', 'running', 'stopped', 'pending' or 'unknown'."""
    if sys.platform != "win32":
        return "unknown"
    r = _sc("query", SERVICE_NAME)
    out = (r.stdout or "") + (r.stderr or "")
    if r.returncode == 1060 or "1060" in out:
        return "missing"
    if "RUNNING" in out:
        return "running"
    if "STOPPED" in out:
        return "stopped"
    if "PENDING" in out:
        return "pending"
    return "unknown"


def _wait_state(want: str, seconds: int = 30) -> bool:
    end = time.time() + seconds
    while time.time() < end:
        if service_state() == want:
            return True
        time.sleep(1)
    return service_state() == want


def service_command(action: str) -> int:
    """Install/remove/start/stop the service with Windows' own sc.exe (no pywin32 helpers)."""
    if sys.platform != "win32":
        print("Windows service commands are available on Windows only.")
        return 1
    exe = sys.executable if getattr(sys, "frozen", False) else os.path.abspath(sys.executable)
    bin_path = f'"{exe}"'
    if action == "install":
        if service_state() == "missing":
            r = _sc("create", SERVICE_NAME, "binPath=", bin_path, "start=", "auto", "DisplayName=", DISPLAY_NAME)
        else:
            r = _sc("config", SERVICE_NAME, "binPath=", bin_path, "start=", "auto", "DisplayName=", DISPLAY_NAME)
        if r.returncode != 0:
            print("Service install failed:", (r.stdout or r.stderr).strip())
            return 1
        _sc("description", SERVICE_NAME, DESCRIPTION)
        # restart the service automatically if the supervisor itself fails
        _sc("failure", SERVICE_NAME, "reset=", "86400", "actions=", "restart/5000/restart/10000/restart/30000")
        print("Service installed")
        return 0
    if action == "remove":
        if service_state() != "missing":
            _sc("stop", SERVICE_NAME)
            _wait_state("stopped", 20)
            _sc("delete", SERVICE_NAME)
        print("Service removed")
        return 0
    if action == "start":
        if service_state() == "running":
            return 0
        r = _sc("start", SERVICE_NAME)
        if r.returncode not in (0, 1056):  # 1056 = already running
            print("Service start failed:", (r.stdout or r.stderr).strip())
            return 1
        return 0 if _wait_state("running", 30) else 1
    if action == "stop":
        if service_state() == "running":
            _sc("stop", SERVICE_NAME)
            _wait_state("stopped", 30)
        return 0
    if action == "restart":
        service_command("stop")
        return service_command("start")
    return 2
