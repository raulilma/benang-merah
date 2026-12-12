# SPDX-License-Identifier: GPL-2.0-or-later
"""Take the screenshots in docs/img from the development wiki.

Four views, each in English and Indonesian: the list on Special:BenangMerah;
the engine's result for the synthetic Wikithon as readers see it, from the
top to the end of its third group; the groups of that result as a curator
sees them, from the note on chance, with its numbers open, to the end of the
first group, with its controls open; and the merge page of the first group
that carries the borderline mark. First the curator marks the example's group
as a priority, so the list shows a curator's decision. The browser is a
headless Chromium; the pictures are reduced to 256 colours so each stays well
under 300 KB.

screenshots.sh starts the web server and runs this script:
uv run --no-project --with playwright==1.65.2 --with pillow==12.3.0 python \
    mediawiki/dev/screenshots.py ...
"""

from __future__ import annotations

import argparse
import io
import re
from pathlib import Path

from PIL import Image
from playwright.sync_api import Locator, Page, sync_playwright

EXAMPLE = "Wikithon:Contoh_Kesehatan_Mental_di_Sekolah"
RESULT = "Wikithon:Sintetis_Berani_Bercerita_di_Sekolah"
GROUP = "section.ext-benangmerah-group"
# The menus Vector 2022 can pin beside the content.
MENUS = ("vector-page-tools", "vector-appearance")
# How many groups the picture of a result shows.
GROUPS_SHOWN = 3
# Space kept below the last part a picture shows.
MARGIN = 16
LIMIT = 300 * 1024


def save(png: bytes, path: Path) -> int:
    image = Image.open(io.BytesIO(png)).convert("RGB")
    small = image.quantize(colors=256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    small.save(path, optimize=True)
    size = path.stat().st_size
    if size >= LIMIT:
        raise SystemExit(f"{path} is {size} bytes, over the 300 KB limit")
    return size


def unpin_menus(page: Page) -> None:
    """Move the menus that Vector 2022 pins beside the content into the header.

    Tools is pinned there for logged-in users, Appearance for everyone. A
    reader can move them, and the pictures then show the page itself at full
    width. The skin remembers the choice, though not always before the next
    page opens, so this runs on every page.
    """
    for menu in MENUS:
        unpin = page.locator(f"#{menu}-pinned-container .vector-pinnable-header-unpin-button")
        if not (unpin.count() and unpin.first.is_visible()):
            continue
        unpin.first.click()
        # Vector then points at the menu's new place with a popup, once it
        # has loaded OOUI, and hides it after four seconds. The popup's edge
        # can reach the top of #content, so wait for it and close it with
        # Escape, as a reader can, before taking the picture.
        popup = page.locator(".vector-popup-notification:visible").first
        popup.wait_for(state="visible")
        page.keyboard.press("Escape")
        popup.wait_for(state="hidden")
    # Vector gives the focus to the menu's button in the header; take it
    # away again, so that no focus ring shows.
    page.evaluate("document.activeElement && document.activeElement.blur()")


def picture(page: Page, top: Locator, bottom: Locator, side: Locator, margin: int = 0) -> bytes:
    """The page from the top of one part to the end of another, as wide as a third.

    The picture is cut from the whole page, so nothing scrolls and Vector's
    sticky header stays hidden.
    """
    start, end, edges = top.bounding_box(), bottom.bounding_box(), side.bounding_box()
    if start is None or end is None or edges is None:
        raise SystemExit(f"{page.url}: a part of the picture is not on the page")
    scrolled = page.evaluate("window.scrollY")
    clip = {
        "x": edges["x"],
        "y": start["y"] + scrolled,
        "width": edges["width"],
        "height": end["y"] + end["height"] - start["y"] + margin,
    }
    return page.screenshot(full_page=True, clip=clip)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--base", required=True)
    parser.add_argument("--work", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument(
        "--browser", help="Path to a Chromium headless shell; empty for Playwright's own"
    )
    args = parser.parse_args()
    credentials = dict(
        line.split("=", 1)
        for line in (args.work / "credentials.env").read_text().splitlines()
        if "=" in line
    )
    args.out.mkdir(parents=True, exist_ok=True)

    def view(page: Page, title: str, lang: str = "en", **params: str) -> None:
        query = "".join(f"&{key}={value}" for key, value in params.items())
        page.goto(
            f"{args.base}/index.php?title={title}&uselang={lang}{query}", wait_until="networkidle"
        )

    shots: list[tuple[str, bytes]] = []
    # The browser only takes the pictures and is closed straight after, even
    # when a page fails; the pictures are reduced once it is gone. Each page
    # has a context of its own, so the reader is never logged in.
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=args.browser or None, headless=True)
        try:
            size = {"viewport": {"width": 1200, "height": 900}, "device_scale_factor": 1}
            curator = browser.new_page(**size)
            view(curator, "Special:UserLogin")
            curator.fill("#wpName1", credentials["CURATOR_USER"])
            curator.fill("#wpPassword1", credentials["CURATOR_PASS"])
            curator.click("#wpLoginAttempt")
            curator.wait_for_url(lambda address: "Special:UserLogin" not in address)
            # A priority decision on the example, for the list to show.
            view(curator, f"Special:BenangMerah/{EXAMPLE}", **{"bm-group": "g1"})
            mark = curator.locator('#ext-benangmerah-g1 button[name="bm-op"][value="setpriority"]')
            if mark.count():
                mark.click()
                curator.wait_for_url(re.compile(r"bm-(saved|nochange)="), wait_until="networkidle")

            reader = browser.new_page(**size)
            content = reader.locator("#content")
            borderline = None
            for lang in ("en", "id"):
                view(reader, "Special:BenangMerah", lang)
                unpin_menus(reader)
                shots.append((f"mediawiki-list-{lang}", picture(reader, content, content, content)))

                view(reader, f"Special:BenangMerah/{RESULT}", lang)
                unpin_menus(reader)
                groups = reader.locator(GROUP)
                if groups.count() < GROUPS_SHOWN:
                    raise SystemExit(f"The result has fewer than {GROUPS_SHOWN} groups")
                last = groups.nth(GROUPS_SHOWN - 1)
                shots.append(
                    (f"mediawiki-result-{lang}", picture(reader, content, last, content, MARGIN))
                )
                marked = groups.filter(has=reader.locator("div.ext-benangmerah-borderline"))
                if borderline is None and marked.count():
                    borderline = str(marked.first.get_attribute("id")).removeprefix(
                        "ext-benangmerah-"
                    )
            if borderline is None:
                # Which groups carry the mark depends on the CPU (see the README).
                print("No group carries the borderline mark on this wiki; the merge page is g1's.")
                borderline = "g1"

            content = curator.locator("#content")
            for lang in ("en", "id"):
                view(curator, f"Special:BenangMerah/{RESULT}", lang, **{"bm-group": "g1"})
                unpin_menus(curator)
                # The numbers behind the note on chance, in their fold, opened
                # without a click, which would scroll the page.
                numbers = curator.locator("details.ext-benangmerah-chance-numbers")
                if numbers.count():
                    numbers.evaluate("details => { details.open = true; }")
                else:
                    print("This result has no note on chance.")
                heading = curator.locator("#ext-benangmerah-groups")
                first = curator.locator("#ext-benangmerah-g1")
                box = curator.locator("#content .ext-benangmerah").first
                shots.append(
                    (f"mediawiki-curate-{lang}", picture(curator, heading, first, box, MARGIN))
                )

                view(curator, f"Special:BenangMerah/{RESULT}", lang, **{"bm-merge": borderline})
                unpin_menus(curator)
                shots.append(
                    (f"mediawiki-merge-{lang}", picture(curator, content, content, content, MARGIN))
                )
        finally:
            browser.close()

    print(f"The merge page is that of group {borderline}.")
    for name, png in shots:
        path = args.out / f"{name}.png"
        print(f"{path.name}: {save(png, path) // 1024} KB")


if __name__ == "__main__":
    main()
