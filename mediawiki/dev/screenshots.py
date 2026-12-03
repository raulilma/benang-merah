# SPDX-License-Identifier: GPL-2.0-or-later
"""Take the screenshots in docs/img from the development wiki.

Three views, each in English and Indonesian: the list on Special:BenangMerah,
the engine's result for the synthetic Wikithon as readers see it (from the
top to the end of its third group), and its first group with the curator
controls open, merge included. The browser is a headless Chromium in a
throwaway profile; the pictures are reduced to 256 colours so each stays well
under 300 KB.

screenshots.sh starts the web server and runs this script:
uv run --no-project --with playwright==1.64.1 --with pillow==12.3.0 python \
    mediawiki/dev/screenshots.py ...
"""

from __future__ import annotations

import argparse
import io
import shutil
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

RESULT = "Wikithon:Sintetis_Berani_Bercerita_di_Sekolah"
# How many groups the picture of a result shows.
GROUPS_SHOWN = 3
LIMIT = 300 * 1024


def save(png: bytes, path: Path) -> int:
    image = Image.open(io.BytesIO(png)).convert("RGB")
    small = image.quantize(colors=256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    small.save(path, optimize=True)
    size = path.stat().st_size
    if size >= LIMIT:
        raise SystemExit(f"{path} is {size} bytes, over the 300 KB limit")
    return size


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--base", required=True)
    parser.add_argument("--work", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--browser", required=True, help="Path to chrome-headless-shell")
    args = parser.parse_args()
    credentials = dict(
        line.split("=", 1)
        for line in (args.work / "credentials.env").read_text().splitlines()
        if "=" in line
    )
    profile = args.work / "browser-profile"
    shutil.rmtree(profile, ignore_errors=True)
    args.out.mkdir(parents=True, exist_ok=True)

    shots: list[tuple[str, bytes]] = []
    # The browser only takes the pictures and is closed straight after, even
    # when a page fails; the pictures are reduced once it is gone.
    try:
        with sync_playwright() as playwright:
            context = playwright.chromium.launch_persistent_context(
                str(profile),
                executable_path=args.browser,
                headless=True,
                viewport={"width": 1200, "height": 900},
                device_scale_factor=1,
            )
            try:
                page = context.new_page()

                def shot(name: str, url: str, selector: str, groups: int = 0) -> None:
                    page.goto(f"{args.base}/index.php?{url}", wait_until="networkidle")
                    # Vector 2022 pins its Appearance menu beside the content.
                    # Move it into the header, as a reader can, so the
                    # pictures show the page itself at full width.
                    unpin = page.locator(
                        "#vector-appearance-pinned-container .vector-pinnable-header-unpin-button"
                    )
                    if unpin.count() and unpin.first.is_visible():
                        unpin.first.click()
                        # Vector then points at the menu's new place with a
                        # popup, once it has loaded OOUI, and hides it after
                        # four seconds. The popup's edge reaches the top of
                        # #content, so wait for it and close it with Escape,
                        # as a reader can, before taking the picture.
                        popup = page.locator(".vector-popup-notification")
                        popup.wait_for(state="visible")
                        page.keyboard.press("Escape")
                        popup.wait_for(state="hidden")
                    element = page.locator(selector)
                    if not groups:
                        shots.append((name, element.screenshot()))
                        return
                    # A whole result is long: show it from the top to the end
                    # of its first few groups.
                    box = element.bounding_box()
                    last = page.locator("section.ext-benangmerah-group").nth(groups - 1)
                    end = last.bounding_box() if last.count() else None
                    if box is None or end is None:
                        raise SystemExit(f"{name}: the page has fewer than {groups} groups")
                    top = box["y"] + page.evaluate("window.scrollY")
                    height = end["y"] + end["height"] - box["y"] + 16
                    clip = {"x": box["x"], "y": top, "width": box["width"], "height": height}
                    shots.append((name, page.screenshot(full_page=True, clip=clip)))

                for lang in ("en", "id"):
                    shot(
                        f"mediawiki-list-{lang}",
                        f"title=Special:BenangMerah&uselang={lang}",
                        "#content",
                    )
                    shot(
                        f"mediawiki-result-{lang}",
                        f"title=Special:BenangMerah/{RESULT}&uselang={lang}",
                        "#content",
                        GROUPS_SHOWN,
                    )

                page.goto(
                    f"{args.base}/index.php?title=Special:UserLogin&uselang=en",
                    wait_until="networkidle",
                )
                page.fill("#wpName1", credentials["CURATOR_USER"])
                page.fill("#wpPassword1", credentials["CURATOR_PASS"])
                page.click("#wpLoginAttempt")
                page.wait_for_load_state("networkidle")
                for lang in ("en", "id"):
                    shot(
                        f"mediawiki-curate-{lang}",
                        f"title=Special:BenangMerah/{RESULT}&bm-group=g1&uselang={lang}",
                        "#ext-benangmerah-g1",
                    )
            finally:
                context.close()
    finally:
        shutil.rmtree(profile, ignore_errors=True)

    for name, png in shots:
        path = args.out / f"{name}.png"
        print(f"{path.name}: {save(png, path) // 1024} KB")


if __name__ == "__main__":
    main()
