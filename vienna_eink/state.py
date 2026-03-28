from __future__ import annotations

import threading
from dataclasses import asdict
from typing import Any

from PIL import Image

from vienna_eink.models import Snapshot


class AppState:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._snapshot: Snapshot | None = None
        self._image: Image.Image | None = None
        self._error: str | None = None

    def set_snapshot(self, snapshot: Snapshot) -> None:
        with self._lock:
            self._snapshot = snapshot
            self._error = None

    def set_image(self, image: Image.Image) -> None:
        with self._lock:
            self._image = image

    def set_error(self, msg: str) -> None:
        with self._lock:
            self._error = msg

    def get_snapshot(self) -> Snapshot | None:
        with self._lock:
            return self._snapshot

    def get_snapshot_dict(self) -> dict[str, Any] | None:
        snap = self.get_snapshot()
        if snap is None:
            return None
        return asdict(snap)

    def get_image(self) -> Image.Image | None:
        with self._lock:
            return self._image

    def get_error(self) -> str | None:
        with self._lock:
            return self._error
