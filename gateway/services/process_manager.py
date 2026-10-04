import subprocess
import psutil
from typing import Dict
from pathlib import Path

class ProcessManager:
    def __init__(self):
        self.processes: Dict[str, subprocess.Popen] = {}

    def start_service(self, service_name: str, command: list[str], cwd: Path) -> dict:
        if self.is_running(service_name):
            return {"status": "already_running", "pid": self.processes[service_name].pid}
        try:
            process = subprocess.Popen(command, cwd=str(cwd), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            self.processes[service_name] = process
            return {"status": "started", "pid": process.pid}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def stop_service(self, service_name: str) -> dict:
        process = self.processes.get(service_name)
        if not process or process.poll() is not None:
            self.processes.pop(service_name, None)
            return {"status": "not_running"}
        try:
            parent = psutil.Process(process.pid)
            for child in parent.children(recursive=True):
                child.terminate()
            parent.terminate()
            self.processes.pop(service_name, None)
            return {"status": "stopped"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def is_running(self, service_name: str) -> bool:
        process = self.processes.get(service_name)
        return process is not None and process.poll() is None

    def get_status(self, service_name: str) -> dict:
        running = self.is_running(service_name)
        return {"service": service_name, "running": running, "pid": self.processes[service_name].pid if running else None}

manager = ProcessManager()
