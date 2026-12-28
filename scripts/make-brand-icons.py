"""Turn the brand SVG icons into PNG, ICNS and ICO (macOS only: Chrome, FFmpeg, iconutil).

Run after scripts/make-brand.py, from any folder. No window is opened.
"""

import shutil
import struct
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BRAND = ROOT / "docs" / "brand"
ASSETS = ROOT / "src" / "audio_transcript" / "desktop" / "assets"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
SIZES = (16, 24, 32, 48, 64, 128, 256, 512, 1024)


def render(work: Path, size: int) -> None:
    name = "icon-tiny" if size <= 24 else "icon-small" if size <= 64 else "icon"
    page = work / f"{size}.html"
    page.write_text(
        f'<body style="margin:0"><img src="{(BRAND / name).as_uri()}.svg" '
        f'width="{size}" height="{size}" style="display:block">',
        encoding="utf-8",
    )
    window = max(size, 600)  # Chrome has a minimum width: draw in a corner, then crop
    raw = work / f"raw{size}.png"
    subprocess.run(
        [CHROME, "--headless", "--disable-gpu", "--no-first-run",
         f"--user-data-dir={work / f'profile{size}'}", "--default-background-color=00000000",
         f"--window-size={window},{window + 90}", f"--screenshot={raw}", page.as_uri()],
        capture_output=True, timeout=60, check=True,
    )  # fmt: skip
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-i", str(raw), "-vf", f"crop={size}:{size}:0:0",
         "-pix_fmt", "rgba", str(work / f"{size}.png")],
        check=True,
    )  # fmt: skip


def main() -> None:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        work = Path(folder)
        with ThreadPoolExecutor(5) as pool:
            list(pool.map(lambda size: render(work, size), SIZES))
        iconset = work / "sbobina.iconset"
        iconset.mkdir()
        for size in (16, 32, 128, 256, 512):
            shutil.copy(work / f"{size}.png", iconset / f"icon_{size}x{size}.png")
            shutil.copy(work / f"{size * 2}.png", iconset / f"icon_{size}x{size}@2x.png")
        subprocess.run(
            ["iconutil", "-c", "icns", "-o", str(BRAND / "sbobina.icns"), str(iconset)], check=True
        )
        images = [(size, (work / f"{size}.png").read_bytes()) for size in SIZES if size <= 256]
        offset = 6 + 16 * len(images)
        entries = b""
        for size, data in images:
            entries += struct.pack(
                "<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(data), offset
            )
            offset += len(data)
        header = struct.pack("<HHH", 0, 1, len(images))
        (BRAND / "sbobina.ico").write_bytes(header + entries + b"".join(d for _, d in images))
        shutil.copy(work / "512.png", BRAND / "icon-512.png")
        shutil.copy(work / "512.png", ASSETS / "sbobina-icon.png")


if __name__ == "__main__":
    main()
