"""
file_io.py
----------
Thread-safe, crash-safe atomic JSON & workbook persistence helpers.
Guarantees concurrent HTTP requests never read partial files or corrupt state.
"""

import json
import os
import threading
import uuid
from typing import Any

_IO_LOCK = threading.RLock()


def atomic_write_json(path: str, payload: Any) -> None:
    """Writes JSON to a unique temp file in the same directory, fsyncs, and atomically replaces `path`."""
    parent = os.path.dirname(path) or "."
    with _IO_LOCK:
        os.makedirs(parent, exist_ok=True)
        tmp_path = f"{path}.tmp.{os.getpid()}.{uuid.uuid4().hex[:8]}"
        try:
            with open(tmp_path, "w", encoding="utf-8") as fh:
                json.dump(payload, fh, indent=2, ensure_ascii=False)
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp_path, path)
        except Exception:
            if os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass
            raise


def atomic_save_openpyxl(wb, path: str) -> None:
    """Atomically saves an openpyxl Workbook so readers never hit BadZipFile errors."""
    parent = os.path.dirname(path) or "."
    with _IO_LOCK:
        os.makedirs(parent, exist_ok=True)
        tmp_path = f"{path}.tmp.{os.getpid()}.{uuid.uuid4().hex[:8]}.xlsx"
        try:
            wb.save(tmp_path)
            os.replace(tmp_path, path)
        except Exception:
            if os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass
            raise
