import json
import csv
from collections import deque
from pathlib import Path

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
