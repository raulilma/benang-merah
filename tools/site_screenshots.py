"""Take the pictures of the demo site that the top-level READMEs show.

For each page (Indonesian at /, English at /en/) it serves site/ locally,
opens the page in a headless Chromium at 1280 px wide, in the light scheme
and with reduced motion, and keeps its opening, from the top of the title
and the box beside it to the end of the loom of the synthetic Wikithon,
once the live loom is drawn. Each picture is reduced to 256 colours, like
the MediaWiki screenshots, and written to docs/img/site-id.png and
docs/img/site-en.png. A page that logs an error stops the run.

Run it from the repository root with the path to a Chromium headless shell:

    uv run --no-project --with playwright==1.64.1 --with pillow==12.3.0 \\
        python tools/site_screenshots.py --browser PATH/TO/chrome-headless-shell
"""

from __future__ import annotations

import argparse
import io
import re
import subprocess
import sys
from pathlib import Path

from PIL import Image
from playwright.sync_api import Browser, sync_playwright

ROOT = Path(__file__).resolve().parent.parent
PAGES = {"id": "/", "en": "/en/"}
WIDTH = 1280
MARGIN = 24
# The title and the box beside it; the box can reach higher than the title.
OPENING = "main .hero__head"
LOOM = "figure.loom"
# The live loom has drawn its threads and knots once these exist.
DRAWN = "figure.loom .loom-key"
# Python's own web server on a free port, on this machine only.
SERVER = [sys.executable, "-u", "-m", "http.server", "0", "--bind", "127.0.0.1"]


def serve(root: Path) -> tuple[subprocess.Popen[str], str]:
    """Serve root on a free local port and return the server and its origin."""
    server = subprocess.Popen(
        [*SERVER, "--directory", str(root)],
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
    )
    assert server.stdout is not None
    line = server.stdout.readline()
    port = re.search(r" port (\d+) ", line)
    if not port:
        server.kill()
        raise SystemExit(f"could not start the local server: {line.strip()}")
    return server, f"http://127.0.0.1:{port.group(1)}"


def shrink(png: bytes) -> Image.Image:
    """Reduce a screenshot to 256 colours, without dithering."""
    image = Image.open(io.BytesIO(png)).convert("RGB")
    return image.quantize(colors=256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)


def shoot(browser: Browser, url: str, target: Path) -> None:
    """Save the opening of the page at url, from its top to the end of the loom."""
    page = browser.new_page(
        viewport={"width": WIDTH, "height": 900},
        color_scheme="light",
        reduced_motion="reduce",
    )
    errors: list[str] = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on(
        "console", lambda message: errors.append(message.text) if message.type == "error" else None
    )
    page.goto(url, wait_until="networkidle")
    page.wait_for_selector(DRAWN, state="attached")
    top = page.locator(OPENING).bounding_box()
    loom = page.locator(LOOM).bounding_box()
    if not top or not loom:
        raise SystemExit(f"{url}: the loom did not render")
    x = max(loom["x"] - MARGIN, 0)
    clip = {
        "x": x,
        "y": max(top["y"] - MARGIN, 0),
        "width": min(loom["width"] + 2 * MARGIN, WIDTH - x),
        "height": loom["y"] + loom["height"] - top["y"] + 2 * MARGIN,
    }
    png = page.screenshot(clip=clip, full_page=True)
    page.close()
    if errors:
        raise SystemExit(f"{url}: {errors[0]}")
    shrink(png).save(target, optimize=True)
    print(f"{target}: {round(clip['width'])} x {round(clip['height'])} px")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--browser", required=True, help="path to a Chromium headless shell")
    parser.add_argument("--out", type=Path, default=ROOT / "docs" / "img", help="output folder")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    server, origin = serve(ROOT / "site")
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(executable_path=args.browser)
            for lang, path in PAGES.items():
                shoot(browser, origin + path, args.out / f"site-{lang}.png")
            browser.close()
    finally:
        server.kill()
        server.wait()
    return 0


if __name__ == "__main__":
    sys.exit(main())
