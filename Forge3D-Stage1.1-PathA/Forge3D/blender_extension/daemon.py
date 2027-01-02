"""Managed local lifecycle for the Forge3D AI orchestrator daemon."""
from __future__ import annotations

import atexit
import json
from pathlib import Path
import subprocess
import sys
import shutil
import threading
import time
import urllib.error
import urllib.request

from ._compat import shared_config


def check_daemon_health(host: str = shared_config.DEFAULT_HOST,
                        port: int = shared_config.DEFAULT_PORT,
                        timeout: float = 0.6) -> dict | None:
    """Return health payload dict if a Forge3D daemon is reachable, else None."""
    url = f"http://{host}:{port}/health"
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            if isinstance(data, dict) and data.get("ok"):
                return data
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError, ValueError):
        return None
    return None


def _default_python_executable() -> str:
    """Find a real Python interpreter; Blender's sys.executable may be blender.exe."""
    candidates = (
        Path(sys.prefix) / "bin" / "python.exe",
        Path(sys.prefix) / "bin" / "python3.exe",
    )
    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)
    discovered = shutil.which("python") or shutil.which("python3")
    if discovered:
        return discovered
    executable = Path(sys.executable)
    if executable.name.lower().startswith(("python", "pythonw")):
        return str(executable)
    # Last resort: retain the current executable so the daemon can report a
    # useful startup error rather than failing during extension registration.
    return str(executable)


class DaemonManager:
    """Starts, monitors, reuses, and cleanly stops a local orchestrator subprocess."""

    def __init__(self, repo_root: Path | None = None, python_executable: str | None = None):
        self.repo_root = Path(repo_root) if repo_root else Path(__file__).resolve().parent
        self.python_executable = python_executable or _default_python_executable()
        self._process: subprocess.Popen | None = None
        self._lock = threading.RLock()
        self._owned_target: tuple[str, int] | None = None
        atexit.register(self.stop)

    @property
    def is_running(self) -> bool:
        with self._lock:
            return self._process is not None and self._process.poll() is None

    def ensure_started(self, *, host: str = shared_config.DEFAULT_HOST,
                       port: int = shared_config.DEFAULT_PORT,
                       provider: str = "mock",
                       wait_seconds: float = 5.0) -> tuple[bool, str]:
        """Reuse an already-healthy daemon or spawn one and wait for /health."""
        existing = check_daemon_health(host, port)
        if existing is not None:
            return True, f"Connected ({existing.get('provider', provider)})"

        with self._lock:
            # Avoid starting a duplicate while our own child is still booting.
            if self._process is not None and self._process.poll() is None and self._owned_target == (host, port):
                pass
            else:
                if not (self.repo_root / "orchestrator" / "__main__.py").is_file():
                    return False, (
                        "Local orchestrator not found next to extension. "
                        "Start it manually with: python3 -m orchestrator"
                    )
                cmd = [
                    self.python_executable, "-m", "orchestrator",
                    "--host", str(host),
                    "--port", str(int(port)),
                    "--provider", str(provider),
                ]
                try:
                    self._process = subprocess.Popen(
                        cmd,
                        cwd=str(self.repo_root),
                        stdin=subprocess.DEVNULL,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.PIPE,
                    )
                    self._owned_target = (host, int(port))
                except OSError as exc:
                    return False, f"Could not start daemon: {exc}"

        deadline = time.monotonic() + max(0.5, wait_seconds)
        while time.monotonic() < deadline:
            health = check_daemon_health(host, port, timeout=0.4)
            if health is not None:
                return True, f"Online ({health.get('provider', provider)})"
            with self._lock:
                if self._process is not None and self._process.poll() is not None:
                    err = ""
                    if self._process.stderr is not None:
                        err = self._process.stderr.read().decode("utf-8", "replace").strip()[-300:]
                    self._process = None
                    self._owned_target = None
                    return False, f"Daemon exited early: {err or 'unknown error'}"
            time.sleep(0.1)

        return False, f"Timed out waiting for daemon on {host}:{port}"

    def stop(self, timeout: float = 2.5) -> None:
        """Terminate the owned daemon subprocess cleanly (never kills external daemons)."""
        with self._lock:
            proc = self._process
            self._process = None
            self._owned_target = None
        if proc is None:
            return
        if proc.poll() is None:
            try:
                proc.terminate()
                proc.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=1.0)
            except OSError:
                pass
        if proc.stderr is not None:
            try:
                proc.stderr.close()
            except OSError:
                pass
