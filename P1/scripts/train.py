import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.models.model_loader import load_runtime


def main():
    runtime = load_runtime()
    print({"model_version": runtime.version, "metrics": runtime.metrics})


if __name__ == "__main__":
    main()
