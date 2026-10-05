import subprocess
import logging
import psutil
import os
from collections import deque
from typing import Dict
from pathlib import Path

logger = logging.getLogger("gateway.process_manager")

LOG_LINES = 200  # ring-buffer size per service


class ProcessManager:
    def __init__(self):
        self.processes: Dict[str, subprocess.Popen] = {}
        self._log_buffers: Dict[str, deque] = {}
        self._log_files: Dict[str, object] = {}
        self._log_paths: Dict[str, Path] = {}

    # ------------------------------------------------------------------
    # Orphan detection: called once at gateway startup
    # ------------------------------------------------------------------
    def kill_orphans(self, patterns: list[str]) -> list[int]:
        """Kill any running processes whose cmdline matches a pattern.

        Called at startup so a gateway restart doesn't leave stale children
        that would cause duplicate-process bugs.
        """
        killed = []
        for proc in psutil.process_iter(["pid", "cmdline"]):
            try:
                cmdline = " ".join(proc.info["cmdline"] or [])
                if any(p in cmdline for p in patterns):
                    proc.kill()
                    killed.append(proc.pid)
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass
        return killed

    # ------------------------------------------------------------------
    # Core lifecycle
    # ------------------------------------------------------------------
    def start_service(self, service_name: str, command: list[str], cwd: Path, env: dict = None) -> dict:
        if self.is_running(service_name):
            return {"status": "already_running", "pid": self.processes[service_name].pid}

        log_path = Path(cwd) / f"logs/{service_name}.log"
        log_path.parent.mkdir(parents=True, exist_ok=True)

        try:
            merge_env = {**os.environ, "PYTHONUNBUFFERED": "1", **(env or {})}
            log_fh = open(log_path, "ab", buffering=0)
            process = subprocess.Popen(
                command,
                cwd=str(cwd),
                stdout=log_fh,
                stderr=log_fh,
                env=merge_env,
                preexec_fn=os.setsid if hasattr(os, "setsid") else None,
            )
            self.processes[service_name] = process
            self._log_files[service_name] = log_fh
            self._log_buffers[service_name] = deque(maxlen=LOG_LINES)
            self._log_paths[service_name] = log_path
            logger.info("started %s pid=%d log=%s", service_name, process.pid, log_path)
            return {"status": "started", "pid": process.pid, "log": str(log_path)}
        except Exception as e:
            logger.error("failed to start %s: %s", service_name, e)
            return {"status": "error", "message": str(e)}

    def stop_service(self, service_name: str) -> dict:
        process = self.processes.get(service_name)
        if not process:
            return {"status": "not_running"}

        pid = process.pid
        try:
            parent = psutil.Process(pid)
            children = parent.children(recursive=True)
            for child in children:
                try:
                    child.terminate()
                except psutil.NoSuchProcess:
                    pass
            parent.terminate()
            gone, alive = psutil.wait_procs(children + [parent], timeout=3)
            for p in alive:
                try:
                    p.kill()
                except psutil.NoSuchProcess:
                    pass
        except (psutil.NoSuchProcess, Exception) as e:
            logger.warning("stop %s: %s", service_name, e)
        finally:
            self._cleanup(service_name)

        return {"status": "stopped", "pid": pid}

    def is_running(self, service_name: str) -> bool:
        process = self.processes.get(service_name)
        if not process:
            return False
        if process.poll() is not None:
            self._cleanup(service_name)
            return False
        return True

    def get_status(self, service_name: str) -> dict:
        running = self.is_running(service_name)
        pid = self.processes[service_name].pid if running else None
        return {"service": service_name, "running": running, "pid": pid}

    def get_logs(self, service_name: str, lines: int = 50) -> list[str]:
        """Return the last N lines from the service log file."""
        log_paths = getattr(self, "_log_paths", {})
        log_path = log_paths.get(service_name)
        if not log_path or not log_path.exists():
            return []
        with open(log_path, "rb") as f:
            tail = deque(f, maxlen=lines)
        return [line.decode("utf-8", errors="replace").rstrip() for line in tail]

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------
    def _cleanup(self, service_name: str):
        self.processes.pop(service_name, None)
        fh = self._log_files.pop(service_name, None)
        if fh:
            try:
                fh.close()
            except Exception:
                pass
        self._log_buffers.pop(service_name, None)
        # Keep _log_paths so logs are readable after the process exits


manager = ProcessManager()
