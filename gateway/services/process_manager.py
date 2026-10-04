import subprocess
import psutil
import os
import signal
from typing import Dict
from pathlib import Path

class ProcessManager:
    def __init__(self):
        self.processes: Dict[str, subprocess.Popen] = {}

    def start_service(self, service_name: str, command: list[str], cwd: Path) -> dict:
        if self.is_running(service_name):
            return {"status": "already_running", "pid": self.processes[service_name].pid}
        try:
            # Start in a new process group so we can cleanly terminate the entire tree
            process = subprocess.Popen(
                command,
                cwd=str(cwd),
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                preexec_fn=os.setsid if hasattr(os, 'setsid') else None
            )
            self.processes[service_name] = process
            return {"status": "started", "pid": process.pid}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def stop_service(self, service_name: str) -> dict:
        process = self.processes.get(service_name)
        if not process:
            # Also try to clean up by port or lingering process if needed
            self.processes.pop(service_name, None)
            return {"status": "not_running"}
        
        try:
            pid = process.pid
            parent = psutil.Process(pid)
            children = parent.children(recursive=True)
            
            # Terminate process group or children + parent
            for child in children:
                try:
                    child.terminate()
                except psutil.NoSuchProcess:
                    pass
            parent.terminate()
            
            # Wait for them to exit
            gone, alive = psutil.wait_procs(children + [parent], timeout=3)
            for p in alive:
                try:
                    p.kill()
                except psutil.NoSuchProcess:
                    pass
            
            self.processes.pop(service_name, None)
            return {"status": "stopped", "pid": pid}
        except (psutil.NoSuchProcess, Exception) as e:
            self.processes.pop(service_name, None)
            return {"status": "stopped_with_warning", "message": str(e)}

    def is_running(self, service_name: str) -> bool:
        process = self.processes.get(service_name)
        if not process:
            return False
        if process.poll() is not None:
            self.processes.pop(service_name, None)
            return False
        return True

    def get_status(self, service_name: str) -> dict:
        running = self.is_running(service_name)
        pid = self.processes[service_name].pid if running and service_name in self.processes else None
        return {"service": service_name, "running": running, "pid": pid}

manager = ProcessManager()
