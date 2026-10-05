"""Safe, scoped deletion for dashboard 'reset simulation' actions.

Each product resets by clearing a fixed set of output/model directories. To
avoid any chance of path traversal or deleting the wrong tree, every target is
validated to live under the project ROOT_DIR and is cleared in-place: regular
files and sub-directories are removed, but `.gitkeep` sentinels are preserved
so the (tracked) directory survives and re-populates cleanly on the next run.
"""

import shutil
from pathlib import Path

from gateway.config import ROOT_DIR

KEEP = {".gitkeep"}


def _clear_dir(target: Path) -> dict:
    # Guard: never operate outside the project root.
    resolved = target.resolve()
    if ROOT_DIR.resolve() not in resolved.parents and resolved != ROOT_DIR.resolve():
        return {"dir": str(target), "status": "refused_out_of_root"}

    if not resolved.exists():
        resolved.mkdir(parents=True, exist_ok=True)
        return {"dir": str(target), "status": "created", "removed": 0}

    removed = 0
    for entry in resolved.iterdir():
        if entry.name in KEEP:
            continue
        try:
            if entry.is_dir() and not entry.is_symlink():
                shutil.rmtree(entry)
            else:
                entry.unlink()
            removed += 1
        except FileNotFoundError:
            pass
    return {"dir": str(target), "status": "cleared", "removed": removed}


def reset_dirs(targets: list[Path]) -> dict:
    """Clear each target directory (preserving .gitkeep). Returns a per-dir report."""
    results = [_clear_dir(t) for t in targets]
    return {"status": "reset", "details": results}
