"""Optional JSON history snapshot. One process owns the file; not a shared DB."""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from threading import RLock


class HistoryStore:
    def __init__(self, path):
        self.path = Path(path)
        self.lock = RLock()

    def load(self):
        if not self.path.exists():
            return {}
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if data["version"] != "1.0.0" or not isinstance(data["records"], dict):
                raise ValueError
            if not all(
                isinstance(k, str) and isinstance(v, dict) for k, v in data["records"].items()
            ):
                raise ValueError
            return data["records"]
        except (ValueError, KeyError, TypeError) as exc:
            raise ValueError("Invalid or unsupported history file.") from exc

    def save(self, records):
        # Serialize before touching the old file; unsupported records fail explicitly.
        content = json.dumps(
            {"version": "1.0.0", "records": records}, ensure_ascii=False, allow_nan=False
        )
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, name = tempfile.mkstemp(prefix=".history-", dir=self.path.parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                stream.write(content)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(name, self.path)
        finally:
            if os.path.exists(name):
                os.unlink(name)
