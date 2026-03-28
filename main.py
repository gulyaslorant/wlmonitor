import argparse
import os
import threading

from vienna_eink.config import load_config
from vienna_eink.eink import EinkDisplay
from vienna_eink.fetch import fetch_snapshot
from vienna_eink.render import render_dashboard
from vienna_eink.state import AppState
from vienna_eink.web import create_app


def worker_loop(config_path: str, state: AppState, stop_event: threading.Event) -> None:
    refresh_seconds = 60
    eink: EinkDisplay | None = None

    while not stop_event.is_set():
        try:
            cfg = load_config(config_path)
            refresh_seconds = cfg.refresh_seconds

            if eink is None:
                eink = EinkDisplay(cfg)

            snapshot = fetch_snapshot(cfg)
            state.set_snapshot(snapshot)
            img = render_dashboard(cfg, snapshot)
            state.set_image(img)

            out_dir = os.path.join(os.path.dirname(config_path), "out")
            os.makedirs(out_dir, exist_ok=True)
            img_path = os.path.join(out_dir, "current.png")
            img.save(img_path, format="PNG")

            if eink is not None:
                eink.try_update(img)
        except Exception as e:
            state.set_error(f"{type(e).__name__}: {e}")

        stop_event.wait(refresh_seconds)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="config.yaml")
    args = parser.parse_args()

    state = AppState()
    stop_event = threading.Event()

    t = threading.Thread(target=worker_loop, args=(args.config, state, stop_event), daemon=True)
    t.start()

    cfg = load_config(args.config)
    app = create_app(state)
    app.run(host=cfg.bind_host, port=cfg.bind_port, threaded=True)


if __name__ == "__main__":
    main()
