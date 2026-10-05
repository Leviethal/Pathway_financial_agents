"""Incrementally read rows appended to a CSV output file."""

import csv
import io
import os
from pathlib import Path


class CsvTail:
    def __init__(self, path: Path):
        self.path = path
        self.identity: tuple[int, int] | None = None
        self.offset = 0
        self.header: list[str] | None = None
        self.pending = b""

    def read_new_rows(self) -> list[dict[str, str]]:
        try:
            stat = self.path.stat()
        except FileNotFoundError:
            self.identity = None
            self.offset = 0
            self.header = None
            self.pending = b""
            return []

        identity = (stat.st_dev, stat.st_ino)
        if identity != self.identity or stat.st_size < self.offset:
            self.identity = identity
            self.offset = 0
            self.header = None
            self.pending = b""

        with self.path.open("rb") as file:
            if self.header is None:
                first_line = file.readline()
                if not first_line.endswith(b"\n"):
                    self.offset = 0
                    return []
                self.header = next(csv.reader([first_line.decode("utf-8").rstrip("\r\n")]), [])
                # Start at the last complete row so new subscribers get a live
                # feed while the dashboard's HTTP snapshot supplies history.
                file.seek(0, os.SEEK_END)
                end = file.tell()
                file.seek(max(0, end - 4096))
                tail = file.read()
                last_newline = tail.rfind(b"\n")
                self.offset = max(len(first_line), end - len(tail) + last_newline + 1)
                return []

            file.seek(self.offset)
            chunk = file.read()
            self.offset = file.tell()

        data = self.pending + chunk
        lines = data.split(b"\n")
        self.pending = lines.pop()  # Keep a potentially incomplete final row.
        if not lines:
            return []

        text = b"\n".join(lines).decode("utf-8", errors="replace")
        return list(csv.DictReader(io.StringIO(",".join(self.header) + "\n" + text)))
