import json
import os
import shutil
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from threading import RLock


PROJECT_ROOT = Path(__file__).resolve().parents[3]


def project_path(path) -> Path:
    path = Path(path)
    return path if path.is_absolute() else PROJECT_ROOT / path


class ModelRegistry:
    def __init__(self, root=None):
        self.root = project_path(root or "models")
        self.production = self.root / "production"
        self.candidates = self.root / "candidates"
        self.metadata = self.root / "metadata"
        for path in (self.production, self.candidates, self.metadata):
            path.mkdir(parents=True, exist_ok=True)
        self._lock = RLock()

    def _metadata_path(self, version: str) -> Path:
        return self.metadata / f"{version}.json"

    def current_version(self) -> str | None:
        active = self.metadata / "active.json"
        if not active.exists():
            return None
        return json.loads(active.read_text(encoding="utf-8"))["version"]

    def model_path(self, version: str | None = None, candidate: bool = False) -> Path:
        version = version or self.current_version()
        if not version:
            raise FileNotFoundError("No production model is registered")
        folder = self.candidates if candidate else self.production
        path = folder / f"{version}.joblib"
        if not path.exists():
            raise FileNotFoundError(f"Model artifact is missing: {path}")
        return path

    def metadata_for(self, version: str | None = None) -> dict:
        version = version or self.current_version()
        if not version:
            return {}
        path = self._metadata_path(version)
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}

    def register_candidate(self, model, metrics: dict, feature_schema: list[str], parent_version: str | None = None) -> dict:
        from joblib import dump
        with self._lock:
            versions = [int(p.stem[1:]) for p in self.candidates.glob("v*.joblib") if p.stem[1:].isdigit()]
            versions += [int(p.stem[1:]) for p in self.production.glob("v*.joblib") if p.stem[1:].isdigit()]
            version = f"v{max(versions, default=0) + 1}"
            target = self.candidates / f"{version}.joblib"
            dump(model, target)
            metadata = {"version": version, "parent_version": parent_version,
                        "trained_at": datetime.now(timezone.utc).isoformat(),
                        "feature_schema": list(feature_schema), "metrics": metrics, "status": "candidate"}
            self._metadata_path(version).write_text(json.dumps(metadata, indent=2), encoding="utf-8")
            return metadata

    def register_initial(self, model, version: str, metrics: dict, feature_schema: list[str]) -> dict:
        """Persist the first known-good model as production version metadata."""
        from joblib import dump
        with self._lock:
            destination = self.production / f"{version}.joblib"
            if not destination.exists():
                dump(model, destination)
            metadata = {"version": version, "parent_version": None,
                        "trained_at": datetime.now(timezone.utc).isoformat(),
                        "feature_schema": list(feature_schema), "metrics": metrics,
                        "status": "production"}
            self._metadata_path(version).write_text(json.dumps(metadata, indent=2), encoding="utf-8")
            active_tmp = self.metadata / "active.tmp"
            active_tmp.write_text(json.dumps({"version": version}), encoding="utf-8")
            os.replace(active_tmp, self.metadata / "active.json")
            return metadata

    def promote(self, version: str) -> dict:
        with self._lock:
            candidate = self.model_path(version, candidate=True)
            metadata = self.metadata_for(version)
            destination = self.production / candidate.name
            os.replace(candidate, destination)
            metadata["status"] = "production"
            self._metadata_path(version).write_text(json.dumps(metadata, indent=2), encoding="utf-8")
            active_tmp = self.metadata / "active.tmp"
            active_tmp.write_text(json.dumps({"version": version}), encoding="utf-8")
            os.replace(active_tmp, self.metadata / "active.json")
            return metadata

    def discard(self, version: str) -> None:
        with self._lock:
            self.model_path(version, candidate=True).unlink(missing_ok=True)
            metadata = self.metadata_for(version)
            if metadata:
                metadata["status"] = "discarded"
                self._metadata_path(version).write_text(json.dumps(metadata, indent=2), encoding="utf-8")

    def production_metadata(self) -> dict:
        return self.metadata_for()
