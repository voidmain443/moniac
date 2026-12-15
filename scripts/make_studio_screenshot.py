"""Take the studio pictures for the READMEs and the docs.

    docs/{en,ko}/assets/studio.png   a still of the stock management model
    docs/{en,ko}/assets/studio.gif   the same run played from start to end

The script starts the studio for the stock management model on a free port without
opening a browser, then points headless Google Chrome (or Chromium) at it with the
thought experiment, the selected variable and the time set in the address.

    python scripts/make_studio_screenshot.py            # stills and animations
    python scripts/make_studio_screenshot.py --no-gif   # stills only
    CHROME=/path/to/chrome python scripts/make_studio_screenshot.py

The pictures depend on the fonts installed, so no test compares them.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import moniac as mn  # noqa: E402
from moniac.viz.studio import Studio  # noqa: E402

MODEL = "stock_management"
QUERY = "?exp=full_pipeline&sel=net_inventory"
STILL = {"size": (1440, 860), "scale": 1.25, "t": 0.55}
ANIMATION = {"size": (1280, 760), "frames": 22, "frame_ms": 140, "hold_ms": 1600}


def chrome() -> str:
    candidates = [
        os.environ.get("CHROME"),
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Chromium.app/Contents/MacOS/Chromium",
        shutil.which("google-chrome"),
        shutil.which("chromium"),
        shutil.which("chromium-browser"),
    ]
    for c in candidates:
        if c and Path(c).exists():
            return c
    raise SystemExit("Google Chrome or Chromium is needed; set CHROME=/path/to/chrome")


def shoot(exe: str, url: str, target: Path, size, scale: float, profile: Path) -> None:
    subprocess.run(
        [
            exe,
            "--headless=new",
            "--hide-scrollbars",
            "--no-first-run",
            "--no-default-browser-check",
            f"--user-data-dir={profile}",
            f"--window-size={size[0]},{size[1]}",
            f"--force-device-scale-factor={scale}",
            "--virtual-time-budget=6000",
            f"--screenshot={target}",
            url,
        ],
        check=True,
        capture_output=True,
        timeout=120,
    )


def animate(frames: list[Path], target: Path) -> None:
    """Join the frames into a looping GIF with one shared palette, so colours do not flicker."""
    from PIL import Image

    images = [Image.open(f).convert("RGB") for f in frames]
    # the palette comes from the first and the last frame side by side
    w, h = images[0].size
    sample = Image.new("RGB", (w * 2, h))
    sample.paste(images[0], (0, 0))
    sample.paste(images[-1], (w, 0))
    palette = sample.quantize(colors=128, method=Image.Quantize.MEDIANCUT)
    gif = [im.quantize(palette=palette, dither=Image.Dither.NONE) for im in images]
    durations = [ANIMATION["frame_ms"]] * len(gif)
    durations[0] = durations[-1] = ANIMATION["hold_ms"]
    gif[0].save(target, save_all=True, append_images=gif[1:], duration=durations, loop=0)


def main() -> int:
    exe = chrome()
    with_gif = "--no-gif" not in sys.argv
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        for lang in ("en", "ko"):
            st = Studio(mn.load(MODEL), lang=lang, layout_file=tmp / "layout.json")
            st.start(port=0, open_browser=False)
            folder = ROOT / "docs" / lang / "assets"
            folder.mkdir(parents=True, exist_ok=True)
            try:
                still = folder / "studio.png"
                url = f"{st.url}{QUERY}&t={STILL['t']}"
                shoot(exe, url, still, STILL["size"], STILL["scale"], tmp / "chrome")
                print("wrote", still.relative_to(ROOT))
                if with_gif:
                    n = ANIMATION["frames"]
                    frames = []
                    for i in range(n):
                        frame = tmp / f"{lang}_{i:02d}.png"
                        url = f"{st.url}{QUERY}&t={i / (n - 1):.3f}"
                        shoot(exe, url, frame, ANIMATION["size"], 1.0, tmp / "chrome")
                        frames.append(frame)
                    target = folder / "studio.gif"
                    animate(frames, target)
                    print(
                        "wrote", target.relative_to(ROOT), f"({target.stat().st_size // 1024} KB)"
                    )
            finally:
                st.stop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
