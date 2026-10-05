import json
import csv
from collections import deque
from pathlib import Path


def count_lines(file_path: Path, header: bool = False) -> int:
    """Fast total row count for an append-only JSONL/CSV file, read in binary
    chunks so huge files never load into memory. `header=True` discounts the
    CSV header row. Returns 0 if the file is absent."""
    if not file_path.exists():
        return 0
    total = 0
    with open(file_path, "rb") as f:
        while True:
            chunk = f.read(1024 * 1024)
            if not chunk:
                break
            total += chunk.count(b"\n")
    # files may not end in a newline; this is a close-enough streaming count
    rows = max(0, total - 1) if header else total
    return rows


def tally_csv(file_path: Path, specs: dict) -> dict:
    """Single streaming pass over a CSV, counting rows that match each spec.

    `specs` maps a result key -> predicate(row_dict) -> bool. Returns the count
    per key plus "total" rows. Reads row-by-row so a large file never loads
    into memory. Values compared as the raw CSV strings ("True"/"BLOCK"/…).
    """
    out = {k: 0 for k in specs}
    out["total"] = 0
    if not file_path.exists():
        return out
    with open(file_path, "r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            out["total"] += 1
            for key, pred in specs.items():
                try:
                    if pred(row):
                        out[key] += 1
                except Exception:
                    pass
    return out


def tally_jsonl(file_path: Path, specs: dict) -> dict:
    """Single streaming pass over a JSONL file, counting rows matching each spec.
    `specs` maps result key -> predicate(obj) -> bool. Returns count per key plus
    "total". Malformed lines are skipped. Reads line-by-line (memory-safe)."""
    out = {k: 0 for k in specs}
    out["total"] = 0
    if not file_path.exists():
        return out
    with open(file_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            out["total"] += 1
            for key, pred in specs.items():
                try:
                    if pred(obj):
                        out[key] += 1
                except Exception:
                    pass
    return out


def read_tail_jsonl(file_path: Path, lines: int = 100) -> list:
    if not file_path.exists():
        return []
    
    with open(file_path, "r", encoding="utf-8") as f:
        # deque keeps only the last `lines` strings in memory, 
        # saving us from Out-of-Memory crashes on huge streaming files!
        tail = deque(f, maxlen=lines)
        
    result = []
    for line in tail:
        if line.strip():
            try:
                result.append(json.loads(line))
            except json.JSONDecodeError:
                pass
    return result

def read_tail_csv(file_path: Path, lines: int = 100) -> list:
    if not file_path.exists():
        return []
        
    with open(file_path, "r", encoding="utf-8") as f:
        # csv.DictReader yields dictionaries. deque keeps only the last `lines` dicts.
        reader = csv.DictReader(f)
        tail = deque(reader, maxlen=lines)
        
    return list(tail)
