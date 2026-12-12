"""Fail when a link inside the repository points at something that is not there.

It reads the tracked Markdown, the demo site's HTML and the extension's message
files, and checks every link that stays inside the repository:

- relative links, and links to a heading or an id in the same file;
- links to this repository's main branch on GitHub (blob and tree);
- links to the demo site, which serves the folder site/.

The target must be a tracked file or folder, with the same case, since GitHub
tells case apart. A link with a #fragment must name a heading of the Markdown
file it points at (as GitHub makes them), an id or name in an HTML or SVG file,
or a line that exists in any other file (#L12 or #L12-L20). Links to other
sites, to issues and pull requests, and to other branches or commits are not
fetched, so the check needs no network.

Usage: python tools/check_links.py
"""

from __future__ import annotations

import os
import posixpath
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote

REPO = "https://github.com/raulilma/benang-merah"
SITE = "https://raulilma.github.io/benang-merah/"
SITE_DIR = "site"
SKIP_PREFIXES = ("LICENSES/", "eval/data/")
TEXT_SUFFIXES = (
    ".md",
    ".html",
    ".json",
    ".py",
    ".php",
    ".js",
    ".mjs",
    ".sh",
    ".yml",
    ".yaml",
    ".toml",
    ".cff",
    ".txt",
)

FENCE = re.compile(r"^\s*(```|~~~)")
INLINE_CODE = re.compile(r"`[^`]*`")
MD_LINK = re.compile(r"\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")
MD_DEFINITION = re.compile(r"^\s{0,3}\[[^\]]+\]:\s*<?(\S+?)>?(?:\s|$)")
ATTRIBUTE = re.compile(r"""\b(?:href|src)\s*=\s*["']([^"']+)["']""")
ABSOLUTE = re.compile(
    re.escape(REPO)
    + r"(?:[/#][^\s\"'<>()\[\]`{}|]*)?|"
    + re.escape(SITE)
    + r"[^\s\"'<>()\[\]`{}|]*"
)
HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
HTML_ANCHOR = re.compile(r"""\b(?:id|name)\s*=\s*["']([^"']+)["']""")
LINE_ANCHOR = re.compile(r"^L(\d+)(?:C\d+)?(?:-L(\d+)(?:C\d+)?)?$")


def tracked_files() -> list[str]:
    out = subprocess.run(["git", "ls-files", "-z"], check=True, capture_output=True).stdout
    return [p for p in out.decode("utf-8").split("\0") if p]


def slug(heading: str) -> str:
    """The id GitHub gives a Markdown heading, before it numbers repeats."""
    text = re.sub(r"<[^>]+>", "", heading)
    text = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"\*\*(.+?)\*\*|__(.+?)__", lambda m: m.group(1) or m.group(2), text)
    text = re.sub(
        r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])|(?<!\w)_(?!\s)(.+?)(?<!\s)_(?!\w)",
        lambda m: m.group(1) or m.group(2),
        text,
    )
    text = text.replace("`", "").strip().lower()
    text = re.sub(r"[^\w\- ]", "", text)
    return text.replace(" ", "-")


class Repository:
    def __init__(self, files: list[str]) -> None:
        self.files = set(files)
        self.folders = {""}
        for path in files:
            parts = path.split("/")[:-1]
            for i in range(1, len(parts) + 1):
                self.folders.add("/".join(parts[:i]))
        self._anchors: dict[str, set[str]] = {}
        self._lines: dict[str, int] = {}

    def read(self, path: str) -> str:
        return Path(path).read_text(encoding="utf-8")

    def anchors(self, path: str) -> set[str]:
        if path not in self._anchors:
            found: set[str] = set()
            text = self.read(path)
            if path.endswith(".md"):
                seen: dict[str, int] = {}
                in_code = False
                for line in text.splitlines():
                    if FENCE.match(line):
                        in_code = not in_code
                        continue
                    if in_code:
                        continue
                    match = HEADING.match(line)
                    if match:
                        base = slug(match.group(2))
                        count = seen.get(base, 0)
                        seen[base] = count + 1
                        found.add(base if count == 0 else f"{base}-{count}")
            found.update(HTML_ANCHOR.findall(text))
            self._anchors[path] = found
        return self._anchors[path]

    def line_count(self, path: str) -> int:
        if path not in self._lines:
            try:
                self._lines[path] = len(self.read(path).splitlines())
            except UnicodeDecodeError:
                self._lines[path] = 0
        return self._lines[path]

    def check_target(self, path: str, fragment: str, *, served: bool) -> str | None:
        """Return what is wrong with a link to path#fragment, or None.

        served is true for the demo site, where a folder means its index.html.
        """
        path = path.rstrip("/")
        if path in self.folders and path not in self.files:
            if served:
                index = posixpath.join(path, "index.html") if path else "index.html"
                if index not in self.files:
                    return "folder without index.html"
                path = index
            elif fragment:
                return "fragment on a folder"
            else:
                return None
        if path not in self.files:
            return "no such file"
        if not fragment:
            return None
        if path.endswith((".md", ".html", ".svg")):
            if fragment not in self.anchors(path):
                return f"no heading or id '{fragment}'"
            return None
        lines = LINE_ANCHOR.match(fragment)
        if lines:
            last = max(int(n) for n in lines.groups() if n)
            if last > self.line_count(path):
                return f"line {last} is past the end"
            return None
        return f"fragment '{fragment}' on a file without headings"


def links_in(path: str, text: str) -> list[tuple[int, str]]:
    """Every link target in a file, with its line number."""
    found: list[tuple[int, str]] = []
    in_code = False
    markdown = path.endswith(".md")
    markup = markdown or path.endswith(".html")
    for number, line in enumerate(text.splitlines(), 1):
        if markdown:
            if FENCE.match(line):
                in_code = not in_code
                continue
            if in_code:
                continue
            line = INLINE_CODE.sub("", line)
        targets: list[str] = []
        if markdown:
            targets += MD_LINK.findall(line)
            targets += MD_DEFINITION.findall(line)
        if markup:
            targets += ATTRIBUTE.findall(line)
        seen = set(targets)
        for url in ABSOLUTE.findall(line):
            url = url.rstrip(".,;:!?'\"")
            if url not in seen:
                targets.append(url)
                seen.add(url)
        found.extend((number, target) for target in targets)
    return found


def resolve(source: str, target: str) -> tuple[str, str, bool] | None:
    """Map a link to (path in the repository, fragment, served by the site).

    Returns None for links that this check does not follow.
    """
    target = target.strip()
    base, _, fragment = target.partition("#")
    fragment = unquote(fragment)
    if target.startswith(REPO):
        rest = base[len(REPO) :].strip("/")
        if not rest:
            return ("README.md", "" if fragment == "readme" else fragment, False)
        match = re.match(r"^(?:blob|tree)/main(?:/(.*))?$", rest)
        if not match:
            return None
        return (unquote(match.group(1) or ""), fragment, False)
    if target.startswith(SITE):
        rest = unquote(base[len(SITE) :].split("?")[0])
        return (posixpath.join(SITE_DIR, rest) if rest else SITE_DIR, fragment, True)
    if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", target) or target.startswith("//"):
        return None
    served = source.startswith(SITE_DIR + "/") and source.endswith(".html")
    if not base:
        return (source, fragment, served)
    if base.startswith("/"):
        if not served:
            return (posixpath.normpath(unquote(base.split("?")[0]).lstrip("/")), fragment, served)
        prefix = "/" + SITE.split("/", 3)[3]
        if not base.startswith(prefix):
            return ("\0" + base, fragment, served)
        return (
            posixpath.join(SITE_DIR, unquote(base[len(prefix) :].split("?")[0])).rstrip("/"),
            fragment,
            served,
        )
    path = posixpath.normpath(
        posixpath.join(posixpath.dirname(source), unquote(base.split("?")[0]))
    )
    if served and not (path == SITE_DIR or path.startswith(SITE_DIR + "/")):
        return ("\0" + base, fragment, served)
    return (path, fragment, served)


def is_source(path: str) -> bool:
    if path.startswith(SKIP_PREFIXES):
        return False
    if path.endswith(".md"):
        return True
    if path.startswith(SITE_DIR + "/") and path.endswith(".html"):
        return True
    return path.endswith(TEXT_SUFFIXES)


def main() -> int:
    os.chdir(Path(__file__).resolve().parent.parent)
    files = tracked_files()
    repo = Repository(files)
    problems: list[str] = []
    checked = 0
    for path in files:
        if not is_source(path):
            continue
        try:
            text = repo.read(path)
        except (UnicodeDecodeError, FileNotFoundError):
            continue
        relative_links = path.endswith(".md") or (
            path.startswith(SITE_DIR + "/") and path.endswith(".html")
        )
        for number, target in links_in(path, text):
            if not relative_links and not target.startswith((REPO, SITE)):
                continue
            resolved = resolve(path, target)
            if resolved is None:
                continue
            checked += 1
            where, fragment, served = resolved
            if where.startswith("\0"):
                problems.append(f"{path}:{number}: {target}: leaves the published site")
                continue
            problem = repo.check_target(where, fragment, served=served)
            if problem:
                problems.append(f"{path}:{number}: {target}: {problem}")
    for problem in problems:
        print(problem)
    if problems:
        print(f"{len(problems)} broken link(s) out of {checked} inside the repository.")
        return 1
    print(f"All {checked} links inside the repository resolve.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
