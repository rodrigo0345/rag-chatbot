import os
import tempfile
import errno
from threading import RLock
from typing import Optional
from pathlib import Path


class Cache:
    def __init__(self, output_dir: str = "./logs"):
        # ensure and store absolute output directory
        self._dir = str(Path(output_dir).resolve())
        Path(self._dir).mkdir(parents=True, exist_ok=True)
        self._lock = RLock()

    def _safe_name(self, *parts: str) -> str:
        # create a filesystem-safe filename from parts
        joined = "_".join(p for p in parts if p is not None)
        # remove path separators and null bytes
        safe = joined.replace(os.sep, "_").replace("\x00", "")
        return safe[:255]

    def _path_for(self, caller: str, key: str) -> str:
        filename = f"{self._safe_name(caller, key)}.txt"
        return os.path.join(self._dir, filename)

    def set(self, caller: str, key: str, value: str) -> None:
        """Write value for caller/key atomically (utf-8).
        Creates the output directory if missing.
        """
        with self._lock:
            Path(self._dir).mkdir(parents=True, exist_ok=True)
            path = self._path_for(caller, key)
            # remove existing file so previous contents are deleted before writing
            try:
                os.remove(path)
            except FileNotFoundError:
                pass
            # write to a temporary file in the same directory then atomically replace
            dir_name = os.path.dirname(path)
            fd, tmp_path = tempfile.mkstemp(dir=dir_name)
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as fh:
                    fh.write(str(value))
                os.replace(tmp_path, path)
            except Exception:
                # ensure temporary file is removed on error
                try:
                    os.remove(tmp_path)
                except Exception:
                    pass
                raise

    def get(self, caller: str, key: str) -> Optional[str]:
        """Return stored value or None if missing."""
        path = self._path_for(caller, key)
        with self._lock:
            try:
                with open(path, "r", encoding="utf-8") as fh:
                    return fh.read()
            except FileNotFoundError:
                return None

    def exists(self, caller: str, key: str) -> bool:
        return os.path.exists(self._path_for(caller, key))

    def delete(self, caller: str, key: str) -> bool:
        """Delete a stored entry. Returns True if removed, False if it did not exist."""
        path = self._path_for(caller, key)
        with self._lock:
            try:
                os.remove(path)
                return True
            except FileNotFoundError:
                return False
            except Exception:
                raise

    def keys(self) -> list[str]:
        """Return stored keys (filenames without extension) in the cache directory."""
        with self._lock:
            try:
                items = [f for f in os.listdir(self._dir) if f.endswith('.txt')]
                return [os.path.splitext(f)[0] for f in items]
            except FileNotFoundError:
                return []
