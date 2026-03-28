from __future__ import annotations

from PIL import Image

from vienna_eink.config import AppConfig


class EinkDisplay:
    def __init__(self, cfg: AppConfig) -> None:
        self._enabled = bool(cfg.eink.enabled)
        self._driver = cfg.eink.driver
        self._model = cfg.eink.model

    def try_update(self, img: Image.Image) -> None:
        if not self._enabled:
            return

        # Placeholder: wiring and model-specific driver differs by display.
        # For now we avoid hard dependency on Waveshare libraries so the app runs everywhere.
        raise NotImplementedError(
            "eInk output is not enabled in this scaffold. Set eink.enabled: false or add a driver implementation."
        )
