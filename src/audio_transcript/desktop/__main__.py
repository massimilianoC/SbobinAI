"""Launch with python -m audio_transcript.desktop --config config.local.toml."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Callable
from pathlib import Path

from .ending import end_process


def main() -> int:
    parser = argparse.ArgumentParser(description="SbobinAI guided desktop transcription")
    parser.add_argument("--config", type=Path, default=Path("config.local.toml"))
    args = parser.parse_args()
    try:
        import webview  # noqa: F401
    except ImportError:
        print(
            "Desktop dependencies are missing. Install them in the project environment with: "
            f'"{sys.executable}" -m pip install -e ".[desktop]"',
            file=sys.stderr,
        )
        return 1
    return end_process(open_window(args.config))


def open_window(
    config: Path,
    storage: Path | None = None,
    icon: str | None = None,
    on_loaded: Callable[[], None] | None = None,
) -> int:
    """Open the app; the desktop package also passes a private web view folder and its icon."""
    import webview

    from .bridge import DesktopBridge

    try:
        bridge = DesktopBridge(config)
    except (OSError, ValueError) as exc:
        print(f"Could not open the desktop app: {exc}", file=sys.stderr)
        if not config.exists():
            print(
                "Create the configuration by following the README installation "
                "(setup), or pass an existing file with --config PATH.",
                file=sys.stderr,
            )
        return 1
    window = webview.create_window(
        "SbobinAI",
        str(Path(__file__).with_name("assets") / "index.html"),
        js_api=bridge,
        width=1100,
        height=830,
        min_size=(820, 700),
        background_color="#fff4dc",
    )
    bridge._window = window
    window.events.closing += bridge.can_close
    window.events.closed += bridge.shutdown
    if on_loaded is not None:
        window.events.loaded += lambda: on_loaded()
    try:
        # Windows takes the icon from its shortcut; pywebview would need an .ico there.
        if icon is None and sys.platform != "win32":
            icon = str(Path(__file__).with_name("assets") / "sbobina-icon.png")
        webview.start(icon=icon, storage_path=str(storage) if storage else None)
    finally:
        bridge.shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
