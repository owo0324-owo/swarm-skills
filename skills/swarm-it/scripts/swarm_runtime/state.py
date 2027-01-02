"""原子 JSON 狀態儲存；只保存身分與狀態，不保存對話內容。"""
from __future__ import annotations

from contextlib import contextmanager
import json
import os
from pathlib import Path
import tempfile
import threading

try:
    import fcntl
except ImportError:  # pragma: no cover - macOS 與 Linux 使用 fcntl
    fcntl = None


class StateError(RuntimeError):
    """狀態檔損毀時停止，避免錯誤重用 Session。"""


class StateStore:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.lock_path = self.path.with_name(self.path.name + ".lock")
        self._thread_lock = threading.RLock()

    def _empty(self) -> dict:
        return {"tasks": {}, "sessions": {}, "workers": {}, "workspaces": {}, "reservations": {}}

    def _read(self) -> dict:
        if not self.path.exists():
            return self._empty()
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            raise StateError(f"無法讀取狀態檔，已停止分配：{error}") from error
        for key in self._empty():
            data.setdefault(key, {})
        return data

    def _write(self, data: dict) -> None:
        descriptor, temporary_name = tempfile.mkstemp(prefix=self.path.name + ".", dir=self.path.parent)
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
                json.dump(data, handle, ensure_ascii=False, indent=2, sort_keys=True)
                handle.flush()
                os.fsync(handle.fileno())
            os.chmod(temporary_name, 0o600)
            os.replace(temporary_name, self.path)
        finally:
            if os.path.exists(temporary_name):
                os.unlink(temporary_name)

    @contextmanager
    def transaction(self):
        """跨執行緒與跨程序都串行狀態變更，Host 呼叫不放在鎖內。"""
        with self._thread_lock:
            with self.lock_path.open("a+") as lock_handle:
                if fcntl is not None:
                    fcntl.flock(lock_handle.fileno(), fcntl.LOCK_EX)
                try:
                    data = self._read()
                    yield data
                    self._write(data)
                finally:
                    if fcntl is not None:
                        fcntl.flock(lock_handle.fileno(), fcntl.LOCK_UN)

    def snapshot(self) -> dict:
        with self._thread_lock:
            return self._read()
