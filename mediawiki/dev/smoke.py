# SPDX-License-Identifier: GPL-2.0-or-later
"""End to end checks for the Benang Merah development wiki.

smoke.sh starts the web server and runs this script. It checks, over HTTP:

- the list and result views, in English and Indonesian, for readers, and the
  styles they load;
- that each wide table of the extension, the list of results and the table of
  groups on a result page, sits in a box that scrolls on a narrow screen,
  with role="region", a tab stop and a name, and that this check fails when
  the box loses any of them;
- curator actions with login and CSRF token, through the API and through the
  form on Special:BenangMerah: each makes a new revision with the right edit
  summary, user and tag, a stale base revision is refused as a conflict, an
  undo works, and readers without the right are refused;
- that an issue page with {{#benangmerah:}} follows a curator decision once
  the job queue has run;
- on the engine's result for the synthetic Wikithon: that it accounts for
  every response, that a merge through the form on Special:BenangMerah
  changes nothing but the merged group's status, and that Undo merge brings
  the result back exactly. Groups near the threshold differ between CPUs, so
  these checks pick their groups from the result and never expect a count;
- that opting a response out hides its words on Special:BenangMerah at once;

and on the command line, that exportResponses.php writes one valid record per
synthetic response, skips the response in the opt-out category and only counts
it, and gives back the same text and dates as data/synthetic/responses.jsonl.
Last, that neither these checks nor setup.sh made the extension raise a PHP
warning or a deprecation notice, since what one release deprecates, a later
one removes.

With --without-smw, for the MediaWiki 1.47 wiki, which has no Semantic
MediaWiki, the export checks are replaced by a check that exportResponses.php
writes nothing and says it needs Semantic MediaWiki.

Needs the jsonschema package: uv run --no-project --with jsonschema
--with rfc3339-validator python mediawiki/dev/smoke.py ...
"""

from __future__ import annotations

import argparse
import http.cookiejar
import json
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

EXAMPLE = "Wikithon:Contoh_Kesehatan_Mental_di_Sekolah"
SYNTHETIC = "Wikithon:Sintetis_Berani_Bercerita_di_Sekolah"
RESULT_PAGE = f"BenangMerah:{EXAMPLE}"
SYNTHETIC_RESULT_PAGE = f"BenangMerah:{SYNTHETIC}"
ISSUE_PAGE = "Mental_health_at_school"
OPTED_OUT_PAGE = "WikithonResponse:Sintetis_opt_out"
# The Javanese words of an example response, shown as a quote on the result.
QUOTED_RESPONSE = "WikithonResponse:Contoh_ruang_curhat"
QUOTED_WORDS = "Aku pengin ruang BK sing kepenak"
GROUP_LABEL = "ruang BK yang nyaman"
# The tables with too many columns for a narrow screen, which scroll in a box.
WIDE_TABLES = ("ext-benangmerah-list", "ext-benangmerah-grouptable")
SCROLL_BOX = re.compile(r"<div\b[^>]*\bclass=[\"']?ext-benangmerah-scroll\b[^>]*>")
# Elements without an end tag.
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "wbr"}
# Each entry in the PHP notice log starts with the time it was logged.
LOG_ENTRY = re.compile(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d ")

checks = 0


def check(condition: bool, what: str, detail: str = "") -> None:
    """Count a passed check, or stop with what failed and, if given, why."""
    global checks
    if not condition:
        raise SystemExit(f"FAILED: {what}" + (f" ({detail})" if detail else ""))
    checks += 1
    print(f"ok {checks}: {what}")


class Session:
    """A browser-like client with its own cookies."""

    def __init__(self, base: str) -> None:
        self.base = base
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())
        )

    def get(self, path: str, **params: str) -> tuple[int, str, str]:
        url = f"{self.base}/{path}"
        if params:
            url += ("&" if "?" in url else "?") + urllib.parse.urlencode(params)
        return self._open(urllib.request.Request(url))

    def post(self, path: str, data: dict[str, str]) -> tuple[int, str, str]:
        body = urllib.parse.urlencode(data).encode("utf-8")
        return self._open(urllib.request.Request(f"{self.base}/{path}", data=body))

    def _open(self, request: urllib.request.Request) -> tuple[int, str, str]:
        try:
            with self.opener.open(request, timeout=60) as response:
                return response.status, response.geturl(), response.read().decode("utf-8")
        except urllib.error.HTTPError as error:
            return error.code, error.geturl(), error.read().decode("utf-8")

    def api(self, **params: str) -> dict:
        params = {"format": "json", "formatversion": "2", "errorformat": "plaintext", **params}
        if params.get("action") == "query":
            status, _, body = self.get("api.php", **params)
        else:
            status, _, body = self.post("api.php", params)
        if status != 200:
            raise SystemExit(f"FAILED: API answered {status}")
        return json.loads(body)

    def token(self, kind: str = "csrf") -> str:
        return self.api(action="query", meta="tokens", type=kind)["query"]["tokens"][f"{kind}token"]

    def login(self, user: str, password: str) -> None:
        answer = self.api(
            action="clientlogin",
            username=user,
            password=password,
            logintoken=self.token("login"),
            loginreturnurl=f"{self.base}/",
        )
        check(
            answer.get("clientlogin", {}).get("status") == "PASS",
            f"{user} logs in with clientlogin",
        )


class Forms(HTMLParser):
    """Collect the forms of a page with their fields, menus and buttons."""

    def __init__(self) -> None:
        super().__init__()
        self.forms: list[dict] = []
        self.menu: str | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = {name: value or "" for name, value in attrs}
        if tag == "form":
            self.forms.append({"attrs": values, "fields": {}, "buttons": [], "menus": {}})
        elif not self.forms:
            return
        elif tag == "input" and "name" in values:
            self.forms[-1]["fields"][values["name"]] = values.get("value", "")
        elif tag == "button" and values.get("name"):
            self.forms[-1]["buttons"].append((values["name"], values.get("value", "")))
        elif tag == "select" and values.get("name"):
            self.menu = values["name"]
            self.forms[-1]["menus"][self.menu] = []
        elif tag == "option" and self.menu:
            self.forms[-1]["menus"][self.menu].append(values.get("value", ""))

    def handle_endtag(self, tag: str) -> None:
        if tag == "select":
            self.menu = None


def forms_of(html: str) -> list[dict]:
    parser = Forms()
    parser.feed(html)
    return parser.forms


class ScrollBoxes(HTMLParser):
    """Find the extension's wide tables, the scroll box around each, and the text of every id."""

    def __init__(self) -> None:
        super().__init__()
        self.open: list[tuple[str, dict[str, str]]] = []
        self.tables: list[tuple[str, dict[str, str] | None]] = []
        self.text: dict[str, str] = {}

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = {name: value or "" for name, value in attrs}
        classes = values.get("class", "").split()
        if tag == "table":
            for name in set(WIDE_TABLES) & set(classes):
                boxes = [
                    box
                    for element, box in self.open
                    if element == "div" and "ext-benangmerah-scroll" in box.get("class", "").split()
                ]
                self.tables.append((name, boxes[-1] if boxes else None))
        if "id" in values:
            self.text.setdefault(values["id"], "")
        if tag not in VOID:
            self.open.append((tag, values))

    def handle_endtag(self, tag: str) -> None:
        for depth in range(len(self.open) - 1, -1, -1):
            if self.open[depth][0] == tag:
                del self.open[depth:]
                return

    def handle_data(self, data: str) -> None:
        for _, values in self.open:
            if "id" in values:
                self.text[values["id"]] += data


def scroll_box_problems(html: str) -> list[str]:
    """What keeps a wide table on the page from scrolling in a named box that takes focus."""
    parser = ScrollBoxes()
    parser.feed(html)
    parser.close()
    if not parser.tables:
        return ["no wide table of the extension on the page"]
    problems = []
    for name, box in parser.tables:
        if box is None:
            problems.append(f"{name} is not in a scroll box")
            continue
        if box.get("role") != "region":
            problems.append(f"the box of {name} has no role region")
        if box.get("tabindex") != "0":
            problems.append(f"the box of {name} is not a tab stop")
        label = box.get("aria-label", "").strip()
        target = box.get("aria-labelledby", "")
        if not label and not (target and parser.text.get(target, "").strip()):
            problems.append(f"the box of {name} has no name")
    return problems


def box_without(html: str, attribute: str) -> str:
    """The page with one attribute taken out of the first scroll box."""
    return SCROLL_BOX.sub(
        lambda box: re.sub(
            rf"\s{attribute}(?=[\s=/>])(=(\"[^\"]*\"|'[^']*'|[^\s>]*))?", "", box.group(0)
        ),
        html,
        count=1,
    )


def latest_revision(session: Session, title: str) -> dict:
    page = session.api(
        action="query",
        prop="revisions",
        titles=title,
        rvprop="ids|user|comment|tags|content",
        rvslots="main",
    )["query"]["pages"][0]
    revision = page["revisions"][0]
    revision["data"] = json.loads(revision["slots"]["main"]["content"])
    return revision


def group(revision: dict, group_id: str) -> dict:
    return next(g for g in revision["data"]["groups"] if g["id"] == group_id)


def status_of(entry: dict) -> str:
    return entry.get("curation", {}).get("status", "auto")


def form_for(html: str, op: str, group_id: str) -> dict | None:
    """The curator form for one operation on one group, if the page has it."""
    return next(
        (
            f
            for f in forms_of(html)
            if f"ext-benangmerah-form--{op}" in f["attrs"].get("class", "").split()
            and f["fields"].get("bm-group") == group_id
        ),
        None,
    )


def submit(session: Session, base: str, form: dict, **values: str) -> tuple[int, str, str]:
    """Post a form as a browser would, with some of its values chosen."""
    action = urllib.parse.urljoin(base + "/", form["attrs"]["action"])
    return session.post(action[len(base) + 1 :], {**form["fields"], **values})


def section(html: str, group_id: str) -> str:
    """The HTML of one group's section on a result view, or "" without one."""
    start = html.find(f'id="ext-benangmerah-{group_id}"')
    return "" if start < 0 else html[start : html.find("</section>", start)]


def run_maintenance(mw: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["php", "maintenance/run.php", *args], cwd=mw, capture_output=True, text=True, check=True
    )


def check_reader_views(anon: Session) -> None:
    status, _, html = anon.get("index.php", title="Special:BenangMerah", uselang="en")
    check(status == 200 and "ext-benangmerah-list" in html, "the list of results loads")
    check(f"Special:BenangMerah/{EXAMPLE}" in html, "the list links to the example result")
    check("Synthetic" in html, "the list marks the example result as synthetic")
    check(
        f"Special:BenangMerah/{SYNTHETIC}" in html,
        "the list links to the engine's result for the synthetic Wikithon",
    )

    status, _, html = anon.get("index.php", title=f"Special:BenangMerah/{EXAMPLE}", uselang="en")
    check(status == 200 and 'id="ext-benangmerah-g1"' in html, "the result view shows group g1")
    quote = html.find(QUOTED_WORDS)
    gloss = html.find("The author's own version in Indonesian")
    check(
        0 < quote < gloss, "the original Javanese words come before the labelled Indonesian version"
    )
    check('lang="jv"' in html, "the quote carries its language")
    check(
        "WikithonResponse:Contoh_judul_templat" in html and "No text in any language" in html,
        "the flagged response is listed with its reason",
    )
    check("wpEditToken" not in html, "readers get no curator controls")
    check("ext.benangMerah.styles" in html, "the result view asks for the extension's styles")

    status, _, css = anon.get(
        "load.php", modules="ext.benangMerah.styles", only="styles", lang="en", skin="vector-2022"
    )
    check(
        status == 200
        and ".ext-benangmerah-group" in css
        and ".cdx-info-chip" in css
        and "Exception" not in css,
        "ResourceLoader serves the extension's styles with the Codex components they use",
    )

    status, _, html = anon.get("index.php", title=f"Special:BenangMerah/{EXAMPLE}", uselang="id")
    check(
        status == 200 and "Ringkasan" in html and "Dengan kata-kata mereka sendiri" in html,
        "the result view speaks Indonesian with uselang=id",
    )

    status, _, _ = anon.get("index.php", title="Special:BenangMerah/Wikithon:Tidak_Ada")
    check(status == 404, "a Wikithon without a result answers 404")

    # The result page itself is cached like any page, so it shows the groups
    # but never quotes anyone.
    status, _, html = anon.get("index.php", title=RESULT_PAGE, uselang="en")
    check(
        status == 200
        and 'class="ext-benangmerah"' in html
        and GROUP_LABEL in html
        and QUOTED_WORDS not in html,
        "the result page shows its groups without quoting anyone",
    )


def check_scroll_boxes(anon: Session) -> None:
    """Each wide table scrolls in its own box, which has a name and takes keyboard focus."""
    # A result page parsed before the boxes existed keeps that HTML in the
    # parser cache until it is parsed again, so parse both again first.
    anon.api(action="purge", titles=f"{RESULT_PAGE}|{SYNTHETIC_RESULT_PAGE}")
    pages = {}
    for what, title, table in (
        ("the list of results", "Special:BenangMerah", "ext-benangmerah-list"),
        ("the example's result page", RESULT_PAGE, "ext-benangmerah-grouptable"),
        ("the synthetic result page", SYNTHETIC_RESULT_PAGE, "ext-benangmerah-grouptable"),
    ):
        for lang in ("en", "id"):
            status, _, html = anon.get("index.php", title=title, uselang=lang)
            problems = scroll_box_problems(html)
            check(
                status == 200 and f"wikitable {table}" in html and not problems,
                f"{what} ({lang}): its wide table scrolls in a named box that takes focus",
                "; ".join(problems),
            )
            pages[table] = html

    # The check must be able to fail: take the role, the tab stop or the
    # name away from the box, point its name at nothing, or drop the box.
    listing, result = pages["ext-benangmerah-list"], pages["ext-benangmerah-grouptable"]
    broken = {
        "the box has no role": box_without(listing, "role"),
        "the box is not a tab stop": box_without(listing, "tabindex"),
        "the box has no aria-labelledby": box_without(listing, "aria-labelledby"),
        "the box takes its name from a missing id": re.sub(
            r"\bid=[\"']?ext-benangmerah-list-caption\b[\"']?",
            'id="ext-benangmerah-elsewhere"',
            listing,
            count=1,
        ),
        "the table has no box": SCROLL_BOX.sub("<div>", listing, count=1),
        "the box on a result page has no aria-label": box_without(result, "aria-label"),
    }
    for how, html in broken.items():
        check(bool(scroll_box_problems(html)), f"the scroll box check fails when {how}")


def check_curation(base: str, mw: Path, credentials: dict[str, str]) -> None:
    curator = Session(base)
    curator.login(credentials["CURATOR_USER"], credentials["CURATOR_PASS"])

    # Start from a known state, so a second run counts the same checks: g1 is
    # not a priority.
    revision = latest_revision(curator, RESULT_PAGE)
    if group(revision, "g1")["curation"].get("priority"):
        answer = curator.api(
            action="benangmerah",
            wikithon=EXAMPLE,
            op="clearpriority",
            group="g1",
            token=curator.token(),
        )
        if answer.get("benangmerah", {}).get("result") != "Success":
            raise SystemExit(f"FAILED: could not clear an earlier priority mark: {answer}")
    run_maintenance(mw, "runJobs")
    anon = Session(base)
    _, _, html = anon.get("index.php", title=ISSUE_PAGE)
    check("No group is marked as a priority yet." in html, "the issue page shows no priority group")
    # MediaWiki compares page and parser cache times in whole seconds, as it
    # does for any template, so a decision in the same second as the render
    # above could leave that render cached. Start the decision a second later.
    time.sleep(1.1)

    # A decision through the form on Special:BenangMerah.
    status, _, html = curator.get("index.php", title=f"Special:BenangMerah/{EXAMPLE}", uselang="en")
    review = next(
        f
        for f in forms_of(html)
        if "ext-benangmerah-form--review" in f["attrs"].get("class", "")
        and f["fields"].get("bm-group") == "g1"
    )
    check(
        ("bm-op", "setpriority") in review["buttons"], "a curator sees the priority button for g1"
    )
    check(
        review["fields"].get("wpEditToken", "") not in ("", "+\\"),
        "the form carries the curator's CSRF token",
    )
    before = latest_revision(curator, RESULT_PAGE)
    action = urllib.parse.urljoin(base + "/", review["attrs"]["action"])
    status, final_url, html = curator.post(
        action[len(base) + 1 :], {**review["fields"], "bm-op": "setpriority"}
    )
    after = latest_revision(curator, RESULT_PAGE)
    check(status == 200 and "bm-saved=" in final_url, "the form action saves and redirects back")
    check(after["revid"] > before["revid"], "the form action made a new revision")
    check(
        after["comment"] == "Benang Merah: marked group g1 as a priority",
        "the edit summary says what changed",
    )
    check(after["user"] == credentials["CURATOR_USER"], "the revision is by the curator")
    check("benangmerah-curation" in after["tags"], "the revision is tagged benangmerah-curation")
    check(
        group(after, "g1")["curation"]["priority"] is True, "g1 is a priority in the saved result"
    )
    check("Saved, with the edit summary" in html, "the result view confirms the save")

    # The embed follows once the job queue has run.
    run_maintenance(mw, "runJobs")
    _, _, html = anon.get("index.php", title=ISSUE_PAGE)
    embed = html[html.find("ext-benangmerah-embed-list") :]
    check(GROUP_LABEL in embed, "the issue page shows g1 after the curator's decision")

    # A decision through the API, then undone like any edit.
    note = f"Smoke test note {int(time.time())}"
    answer = curator.api(
        action="benangmerah",
        wikithon=EXAMPLE,
        op="note",
        group="g1",
        note=note,
        baserevid=str(after["revid"]),
        token=curator.token(),
    )["benangmerah"]
    noted = latest_revision(curator, RESULT_PAGE)
    check(
        answer["result"] == "Success" and answer["newrevid"] == noted["revid"],
        "the API saves a note",
    )
    check(answer["oldrevid"] == after["revid"], "the API reports the revision it changed")
    check(
        noted["comment"].startswith("Benang Merah:") and "note" in noted["comment"],
        "the note has an edit summary",
    )
    check(group(noted, "g1")["curation"]["note"] == note, "the note is in the saved result")

    answer = curator.api(
        action="benangmerah",
        wikithon=EXAMPLE,
        op="confirm",
        group="g1",
        baserevid=str(after["revid"]),
        token=curator.token(),
    )
    codes = [error["code"] for error in answer.get("errors", [])]
    check(
        "benangmerah-error-conflict" in codes,
        "a decision based on an old revision is refused as a conflict",
    )

    answer = curator.api(
        action="edit", title=RESULT_PAGE, undo=str(noted["revid"]), token=curator.token()
    )
    undone = latest_revision(curator, RESULT_PAGE)
    check(answer.get("edit", {}).get("result") == "Success", "the note can be undone like any edit")
    check(
        group(undone, "g1")["curation"].get("note") == group(after, "g1")["curation"].get("note"),
        "undo brings back the earlier result",
    )

    answer = curator.api(action="benangmerah", wikithon=EXAMPLE, op="confirm", group="g1")
    check(
        any(error["code"] in ("missingparam", "notoken") for error in answer.get("errors", [])),
        "the API refuses a call without a token",
    )
    reader = Session(base)
    answer = reader.api(
        action="benangmerah", wikithon=EXAMPLE, op="confirm", group="g1", token=reader.token()
    )
    check(
        any(error["code"] == "benangmerah-error-permission" for error in answer.get("errors", [])),
        "the API refuses a reader without the curator right",
    )
    check(
        latest_revision(curator, RESULT_PAGE)["revid"] == undone["revid"],
        "refused calls changed nothing",
    )


def check_merge(base: str, root: Path, work: Path, credentials: dict[str, str]) -> None:
    """Merge two groups of the engine's result and undo it, through the forms."""
    curator = Session(base)
    curator.login(credentials["CURATOR_USER"], credentials["CURATOR_PASS"])
    anon = Session(base)
    path = f"Special:BenangMerah/{SYNTHETIC}"

    # Start from a known state, so a second run counts the same checks: no
    # group of this result is merged.
    for entry in latest_revision(curator, SYNTHETIC_RESULT_PAGE)["data"]["groups"]:
        if status_of(entry) == "merged":
            answer = curator.api(
                action="benangmerah",
                wikithon=SYNTHETIC,
                op="unmerge",
                group=entry["id"],
                token=curator.token(),
            )
            if answer.get("benangmerah", {}).get("result") != "Success":
                raise SystemExit(f"FAILED: could not undo an earlier merge: {answer}")

    before = latest_revision(curator, SYNTHETIC_RESULT_PAGE)
    data = before["data"]
    engine = json.loads((work / "synthetic.clusters.json").read_text(encoding="utf-8"))
    check(
        {g["id"]: g["members"] for g in data["groups"]}
        == {g["id"]: g["members"] for g in engine["groups"]}
        and data["summary"] == engine["summary"],
        "the wiki holds the groups and counts the engine wrote for the synthetic Wikithon",
    )
    placed = (
        [member for g in data["groups"] for member in g["members"]]
        + [u["response_id"] for u in data["unique"]]
        + [f["response_id"] for f in data["flags"] if "empty" in f["reasons"]]
    )
    source = [r["id"] for r in read_jsonl(root / "data/synthetic/responses.jsonl")]
    check(
        sorted(placed) == sorted(source) and data["summary"]["responses_total"] == len(source),
        f"the engine's result places each of the {len(source)} synthetic responses exactly once",
    )
    groups = [g for g in data["groups"] if status_of(g) != "merged"]
    check(len(groups) >= 2, f"the engine made {len(groups)} groups, so two can be merged")
    status, _, html = anon.get("index.php", title=path, uselang="en")
    check(
        status == 200 and all(section(html, g["id"]) for g in groups),
        "the result view shows every group of the engine's result",
    )

    # Merge the smallest group into the largest through the form, as a
    # curator would. The engine lists groups from largest to smallest.
    target, merged_id = groups[0]["id"], groups[-1]["id"]
    _, _, html = curator.get("index.php", title=path, uselang="en", **{"bm-group": merged_id})
    merge = form_for(html, "merge", merged_id)
    check(
        merge is not None
        and sorted(merge["menus"].get("bm-into", []))
        == sorted(g["id"] for g in groups if g["id"] != merged_id and status_of(g) != "rejected"),
        f"the merge control of {merged_id} offers every other group",
    )
    assert merge is not None
    status, final_url, html = submit(curator, base, merge, **{"bm-into": target})
    merged = latest_revision(curator, SYNTHETIC_RESULT_PAGE)
    check(
        status == 200 and "bm-saved=" in final_url and merged["revid"] > before["revid"],
        f"merging {merged_id} into {target} saves a new revision",
    )
    check(
        merged["comment"] == f"Benang Merah: merged group {merged_id} into group {target}"
        and merged["user"] == credentials["CURATOR_USER"]
        and "benangmerah-curation" in merged["tags"],
        "the merge is by the curator, with its edit summary and tag",
    )
    curation = group(merged, merged_id)["curation"]
    check(
        curation.get("status") == "merged" and curation.get("merged_into") == target,
        "the merged group points at the group it joined",
    )

    def without(document: dict, group_id: str) -> dict:
        """The document without one group's curation."""
        copy = json.loads(json.dumps(document))
        for entry in copy["groups"]:
            if entry["id"] == group_id:
                entry.pop("curation", None)
        return copy

    check(
        without(merged["data"], merged_id) == without(data, merged_id),
        "nothing else changed: every group keeps its members, and the counts stay",
    )
    _, _, html = anon.get("index.php", title=path, uselang="en")
    joined = section(html, target)
    size = group(merged, target)["size"] + group(merged, merged_id)["size"]
    check(
        not section(html, merged_id)
        and 'class="ext-benangmerah-merged"' in joined
        and re.search(rf"Group {re.escape(merged_id)}[,( ]", joined) is not None
        and f"<li>{size} proposals</li>" in joined,
        "readers see the merged group inside the one it joined, which counts both",
    )

    # Undo merge, next to the merged group.
    _, _, html = curator.get("index.php", title=path, uselang="en")
    undo = form_for(html, "unmerge", merged_id)
    check(
        undo is not None and ("bm-op", "unmerge") in undo["buttons"],
        "the curator sees Undo merge next to the merged group",
    )
    assert undo is not None
    status, final_url, html = submit(curator, base, undo, **{"bm-op": "unmerge"})
    undone = latest_revision(curator, SYNTHETIC_RESULT_PAGE)
    check(
        status == 200
        and "bm-saved=" in final_url
        and undone["revid"] > merged["revid"]
        and undone["comment"]
        == f"Benang Merah: undid the merge of group {merged_id} into group {target}"
        and "benangmerah-curation" in undone["tags"],
        "Undo merge saves a new revision with its edit summary and tag",
    )
    check(undone["data"] == data, "after Undo merge the result is exactly as before the merge")
    _, _, html = anon.get("index.php", title=path, uselang="en")
    check(
        section(html, merged_id) and 'class="ext-benangmerah-merged"' not in html,
        "readers see the group on its own again",
    )


def check_opt_out_display(base: str, mw: Path, credentials: dict[str, str]) -> None:
    admin = Session(base)
    admin.login(credentials["ADMIN_USER"], credentials["ADMIN_PASS"])
    anon = Session(base)
    path = f"Special:BenangMerah/{EXAMPLE}"
    answer = admin.api(
        action="edit",
        title=QUOTED_RESPONSE,
        appendtext="\n[[Category:Benang Merah opt-out]]",
        summary="Smoke test: opt out",
        token=admin.token(),
    )
    edit = answer["edit"]
    run_maintenance(mw, "runJobs")
    _, _, html = anon.get("index.php", title=path, uselang="en")
    check(
        QUOTED_WORDS not in html and "This contributor opted out" in html,
        "once a response opts out, its words leave Special:BenangMerah",
    )
    admin.api(
        action="edit",
        title=QUOTED_RESPONSE,
        undo=str(edit["newrevid"]),
        summary="Smoke test: opt back in",
        token=admin.token(),
    )
    run_maintenance(mw, "runJobs")
    _, _, html = anon.get("index.php", title=path, uselang="en")
    check(QUOTED_WORDS in html, "opting back in shows the words again")


def read_jsonl(path: Path) -> list[dict]:
    return [
        json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()
    ]


def texts(record: dict, field: str) -> dict[str, str]:
    return {lang: text.strip() for lang, text in record.get(field, {}).items() if text.strip()}


def moment(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def check_export(mw: Path, root: Path, work: Path) -> None:
    output = work / "export.jsonl"
    result = run_maintenance(
        mw, "BenangMerah:exportResponses", "--wikithon", SYNTHETIC, "--output", str(output)
    )
    report = result.stderr
    check(
        "Exported responses: 72" in report, "exportResponses.php exports the 72 synthetic responses"
    )
    check(
        "Skipped, opted out: 1 " in report,
        "exportResponses.php skips the response in the opt-out category",
    )
    check(OPTED_OUT_PAGE not in report, "without --verbose, the opted-out title is not printed")
    check(output.stat().st_mode & 0o077 == 0, "the export file is readable by its owner only")

    verbose = run_maintenance(
        mw, "BenangMerah:exportResponses", "--wikithon", SYNTHETIC, "--verbose"
    )
    check(OPTED_OUT_PAGE in verbose.stderr, "with --verbose, the opted-out title is listed")
    check(
        verbose.stdout == output.read_text(encoding="utf-8"),
        "standard output carries the same records",
    )

    records = read_jsonl(output)
    schema = json.loads((root / "schema/responses.schema.json").read_text(encoding="utf-8"))
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    problems = [f"{r.get('id')}: {e.message}" for r in records for e in validator.iter_errors(r)]
    check(
        not problems,
        f"all {len(records)} records fit responses.schema.json",
        "; ".join(problems[:3]),
    )
    ids = [r["id"] for r in records]
    check(ids == sorted(ids) and len(set(ids)) == len(ids), "records are sorted by id, each once")
    check(OPTED_OUT_PAGE not in ids, "the opted-out response is not in the file")
    check(all("meta" not in r for r in records), "no meta is exported by default")

    source = {r["id"]: r for r in read_jsonl(root / "data/synthetic/responses.jsonl")}
    check(
        set(ids) == set(source),
        "the file holds exactly the responses in data/synthetic/responses.jsonl",
    )
    different = [
        record["id"]
        for record in records
        if record["wikithon"] != source[record["id"]]["wikithon"]
        or texts(record, "title") != texts(source[record["id"]], "title")
        or texts(record, "text") != texts(source[record["id"]], "text")
        or moment(record["created"]) != moment(source[record["id"]]["created"])
    ]
    check(
        not different,
        "every record comes back with the same Wikithon, titles, texts and time",
        ", ".join(different[:5]),
    )
    blank = sum(1 for record in records if not record["text"])
    check(
        blank == 2,
        f"the {blank} responses without text are still exported, with an empty text object",
    )

    everything = run_maintenance(mw, "BenangMerah:exportResponses")
    check(
        "Exported responses: 75 (every Wikithon)" in everything.stderr,
        "without --wikithon, both Wikithons export",
    )


def check_extensions(anon: Session, smw: bool) -> None:
    """The wiki runs Benang Merah, with or without Semantic MediaWiki as expected."""
    extensions = anon.api(action="query", meta="siteinfo", siprop="extensions")
    names = {extension.get("name") for extension in extensions["query"]["extensions"]}
    check(
        "BenangMerah" in names and ("SemanticMediaWiki" in names) == smw,
        "the wiki runs Benang Merah " + ("with" if smw else "without") + " Semantic MediaWiki",
    )


def check_export_needs_smw(mw: Path) -> None:
    """Without Semantic MediaWiki, the export stops before it reads anything."""
    result = subprocess.run(
        ["php", "maintenance/run.php", "BenangMerah:exportResponses"],
        cwd=mw,
        capture_output=True,
        text=True,
        check=False,
    )
    check(
        result.returncode != 0
        and not result.stdout.strip()
        and '"SemanticMediaWiki" extension must be installed' in result.stderr,
        "exportResponses.php writes nothing and says it needs Semantic MediaWiki",
        result.stderr.strip()[:200],
    )


def notices_from_extension(log: Path) -> list[str]:
    """First lines of the PHP warnings and deprecation notices the extension caused.

    MediaWiki logs each notice as a line with the request URL and the message,
    then a backtrace. The URL can name BenangMerah whatever caused the notice,
    so only the message counts: for a deprecation, MediaWiki names the caller
    there, or the extension that handles a deprecated hook. A warning belongs
    to the file of the first frame that has one, where it was raised.
    """
    entries: list[list[str]] = []
    for line in log.read_text(errors="replace").splitlines() if log.exists() else []:
        if LOG_ENTRY.match(line):
            entries.append([line])
        elif entries:
            entries[-1].append(line)
    ours = []
    for head, *trace in entries:
        message = head.partition("   PHP ")[2]
        if message.startswith("Deprecated:"):
            caused = "BenangMerah" in message
        else:
            frames = [f for f in trace if f.startswith("#") and "[internal function]" not in f]
            caused = bool(frames) and "/BenangMerah/" in frames[0]
        if caused:
            ours.append(head)
    return ours


def check_notices(mw: Path, work: Path) -> None:
    """Since setup.sh started, the extension raised no PHP warning or deprecation notice."""
    log = work / "logs" / "error.log"
    # A notice of the smoke test's own shows that notices do reach the log, so
    # an empty log means there were none.
    subprocess.run(
        ["php", "maintenance/run.php", "eval"],
        cwd=mw,
        input='trigger_error( "Smoke test notice", E_USER_NOTICE );\n',
        capture_output=True,
        text=True,
        check=False,
    )
    logged = log.read_text(errors="replace") if log.exists() else ""
    check("PHP Notice: Smoke test notice" in logged, "MediaWiki logs PHP notices to logs/error.log")
    ours = notices_from_extension(log)
    check(
        not ours,
        "MediaWiki logged no PHP warning or deprecation notice from the extension",
        "\n".join(ours[:3])[:600],
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument(
        "--base", required=True, help="Base URL of the wiki, such as http://127.0.0.1:8080"
    )
    parser.add_argument("--mw", required=True, type=Path, help="MediaWiki folder")
    parser.add_argument("--root", required=True, type=Path, help="Repository root")
    parser.add_argument("--work", required=True, type=Path, help="The work folder of the wiki")
    smw = parser.add_mutually_exclusive_group(required=True)
    smw.add_argument(
        "--with-smw",
        dest="smw",
        action="store_true",
        help="the wiki has Semantic MediaWiki: check the export",
    )
    smw.add_argument(
        "--without-smw",
        dest="smw",
        action="store_false",
        help="it has not: check that the export says it needs it",
    )
    args = parser.parse_args()
    credentials = dict(
        line.split("=", 1)
        for line in (args.work / "credentials.env").read_text().splitlines()
        if "=" in line
    )

    check_extensions(Session(args.base), args.smw)
    check_reader_views(Session(args.base))
    check_scroll_boxes(Session(args.base))
    check_curation(args.base, args.mw, credentials)
    check_merge(args.base, args.root, args.work, credentials)
    check_opt_out_display(args.base, args.mw, credentials)
    if args.smw:
        check_export(args.mw, args.root, args.work)
    else:
        check_export_needs_smw(args.mw)
    check_notices(args.mw, args.work)
    print(f"All {checks} checks passed.")


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as error:
        sys.stderr.write(error.stdout + error.stderr)
        command = " ".join(error.cmd)
        raise SystemExit(f"FAILED: {command} exited with {error.returncode}") from None
