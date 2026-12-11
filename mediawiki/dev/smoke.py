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
- that the result pages point to proposals and keep none of their words,
  however a result arrives: importClusters.php leaves the words out, an edit
  that puts them back is refused, so is importTextFiles.php, and an XML
  import drops them;
- that once a quoted proposal is opted out, and once its page is deleted,
  Special:BenangMerah shows that it was withdrawn, without its words or its
  name, and that no new revision, raw view, diff or API answer carries the
  words; then that the words come back when it is restored, and that no
  revision of either result page ever held them;

and on the command line, that exportResponses.php writes one valid record per
synthetic response, leaves out the response that says no and only counts it,
and gives back the same text and dates as data/synthetic/responses.jsonl.

Then consent, on a proposal that the Writer account writes and a result that
quotes it: it is used once its author says yes, and withdrawn at once when the
author takes the yes back, when the Classmate account says yes on the
author's page, or when the author says no; in opt-out mode it is used without
the author's yes; only a curator can record consent given outside the wiki,
on Special:BenangMerahConsent, in a log that readers cannot see, and a
recorded withdrawal wins over the author's yes; a moved proposal is followed,
with or without a redirect; and a consent setting that cannot be used keeps
every proposal out of the views and stops the export, saying why. With
Semantic MediaWiki, the export is checked to agree in each mode. Other
consent settings go in a file that LocalSettings.dev.php reads, removed
again whether the checks pass or not.

Last, that neither these checks nor setup.sh made the extension raise a PHP
warning or a deprecation notice, since what one release deprecates, a later
one removes.

With --without-smw, for the MediaWiki 1.47 wiki, which has no Semantic
MediaWiki, the export checks are replaced by a check that exportResponses.php
writes nothing and says it needs Semantic MediaWiki. Special:BenangMerah reads
the words it quotes through Semantic MediaWiki too, so there it is checked to
link to each proposal instead of quoting it.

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
from datetime import UTC, datetime
from html.parser import HTMLParser
from pathlib import Path
from xml.sax.saxutils import escape

from jsonschema import Draft202012Validator, FormatChecker

EXAMPLE = "Wikithon:Contoh_Kesehatan_Mental_di_Sekolah"
SYNTHETIC = "Wikithon:Sintetis_Berani_Bercerita_di_Sekolah"
RESULT_PAGE = f"BenangMerah:{EXAMPLE}"
SYNTHETIC_RESULT_PAGE = f"BenangMerah:{SYNTHETIC}"
ISSUE_PAGE = "Mental_health_at_school"
OPTED_OUT_PAGE = "WikithonResponse:Sintetis_opt_out"
# The Javanese words of an example response, shown as a quote on the result,
# and its author's own Indonesian version, shown after them as a reading aid.
QUOTED_RESPONSE = "WikithonResponse:Contoh_ruang_curhat"
QUOTED_WORDS = "Aku pengin ruang BK sing kepenak"
QUOTED_GLOSS = "Saya ingin ruang BK yang nyaman"
GROUP_LABEL = "ruang BK yang nyaman"
# What readers see instead of a withdrawn proposal's words, and instead of its
# name; and, without Semantic MediaWiki, instead of the words of one that is not.
WITHDRAWN = "This proposal was withdrawn, so its words are not shown."
WITHDRAWN_SHORT = "a withdrawn proposal"
ELSEWHERE = "Read the author's own words on the proposal's page."
# A result brought in by an XML import, and taken out again afterwards.
IMPORTED_WIKITHON = "Wikithon:Smoke_test_import"
IMPORTED_PAGE = f"BenangMerah:{IMPORTED_WIKITHON}"
# A Wikithon that the consent checks make a result for, a proposal that Writer
# writes for it, and the titles it is moved to. No title is part of another,
# so names() tells them apart.
CONSENT_WIKITHON = "Wikithon:Smoke_test_consent"
CONSENT_RESULT_PAGE = f"BenangMerah:{CONSENT_WIKITHON}"
WRITER_PAGE = "WikithonResponse:Smoke_test_proposal_by_Writer"
MOVED_PAGE = "WikithonResponse:Smoke_test_proposal_moved"
RENAMED_PAGE = "WikithonResponse:Smoke_test_proposal_renamed"
# Its synthetic words in Javanese, and its author's own Indonesian version.
WRITER_WORDS = "Iki usulan sintetis kanggo nguji persetujuan"
WRITER_GLOSS = "Ini usulan sintetis untuk menguji persetujuan"
# The file in the work folder where LocalSettings.dev.php finds other consent
# settings, and what the views say about consent.
CONSENT_SETTINGS = "consent-settings.json"
CONSENT_NOTE = "only with consent"
OPT_OUT_NOTE = "are left out of every export"
CONSENT_ERROR = "ext-benangmerah-consent-error"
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


def words_in(document: dict) -> list[str]:
    """Where a result carries proposals' words: each excerpt with text or a reading aid."""
    excerpts = [
        (f"/groups/{g}/representatives/{r}", excerpt)
        for g, entry in enumerate(document.get("groups", []))
        for r, excerpt in enumerate(entry.get("representatives", []))
    ] + [(f"/unique/{u}", excerpt) for u, excerpt in enumerate(document.get("unique", []))]
    return [path for path, excerpt in excerpts if "text" in excerpt or "gloss" in excerpt]


def quotes(text: str) -> bool:
    """Whether some text holds the quoted proposal's words or its author's own version."""
    return QUOTED_WORDS in text or QUOTED_GLOSS in text


def names(html: str, title: str) -> bool:
    """Whether a page names or links a wiki page, with underscores or spaces in its title."""
    key = title.split(":", 1)[1]
    return key in html or key.replace("_", " ") in html


def every_revision(session: Session, title: str) -> list[dict]:
    """Every revision of a page, oldest first, with its content."""
    params = {
        "action": "query",
        "prop": "revisions",
        "titles": title,
        "rvprop": "ids|content",
        "rvslots": "main",
        "rvlimit": "50",
        "rvdir": "newer",
    }
    revisions: list[dict] = []
    while True:
        answer = session.api(**params)
        revisions += answer["query"]["pages"][0].get("revisions", [])
        if "continue" not in answer:
            return revisions
        params.update(answer["continue"])


def check_reader_views(anon: Session, smw: bool) -> None:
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
    if smw:
        quote = html.find(QUOTED_WORDS)
        label = html.find("The author's own version in Indonesian")
        check(
            0 < quote < label < html.find(QUOTED_GLOSS),
            "the original Javanese words, read from the proposal's page, come before the labelled "
            "Indonesian version",
        )
        check('lang="jv"' in html, "the quote carries its language")
    else:
        check(
            not quotes(html) and ELSEWHERE in html and names(html, QUOTED_RESPONSE),
            "without Semantic MediaWiki to read the words, the view links to the proposal instead",
        )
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
        and not quotes(html),
        "the result page shows its groups without quoting anyone",
    )
    # What it stores are pointers to proposals, never their words.
    for title in (RESULT_PAGE, SYNTHETIC_RESULT_PAGE):
        stored = latest_revision(anon, title)
        status, _, raw = anon.get("index.php", title=title, action="raw")
        check(
            status == 200 and not words_in(stored["data"]) and not quotes(raw),
            f"{title} points to proposals without their words, in the API and the raw view",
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


def check_pointers_only(
    base: str, mw: Path, root: Path, work: Path, credentials: dict[str, str]
) -> None:
    """However a result arrives, the wiki keeps pointers to proposals and none of their words."""
    curator = Session(base)
    curator.login(credentials["CURATOR_USER"], credentials["CURATOR_PASS"])
    admin = Session(base)
    admin.login(credentials["ADMIN_USER"], credentials["ADMIN_PASS"])

    example = json.loads((root / "docs/examples/clusters.json").read_text(encoding="utf-8"))
    stored = latest_revision(curator, RESULT_PAGE)
    check(
        bool(words_in(example)) and not words_in(stored["data"]),
        "importClusters.php saved the pointers of the engine's file and left the words out",
    )

    # An edit that copies the words back in is refused.
    data = json.loads(json.dumps(stored["data"]))
    data["groups"][0]["representatives"][0]["text"] = QUOTED_WORDS
    answer = curator.api(
        action="edit",
        title=RESULT_PAGE,
        text=json.dumps(data, ensure_ascii=False, indent="\t"),
        summary="Smoke test: copy a proposal's words into the result",
        token=curator.token(),
    )
    codes = [str(error.get("code")) for error in answer.get("errors", [])]
    check(
        "benangmerah-validation-words" in codes
        and latest_revision(curator, RESULT_PAGE)["revid"] == stored["revid"],
        "an edit that copies a proposal's words into a result page is refused",
        ", ".join(codes),
    )

    # A script that stores revisions without the checks on save is refused too:
    # the content model itself does not take words.
    folder = work / "smoke-text-files"
    folder.mkdir(exist_ok=True)
    text_file = folder / f"{EXAMPLE}.json"
    text_file.write_text(json.dumps(example, ensure_ascii=False), encoding="utf-8")
    done = subprocess.run(
        [
            "php",
            "maintenance/run.php",
            "importTextFiles",
            "--prefix=BenangMerah:",
            "--overwrite",
            str(text_file),
        ],
        cwd=mw,
        capture_output=True,
        text=True,
        check=False,
    )
    text_file.unlink()
    folder.rmdir()
    said = done.stdout + done.stderr
    check(
        done.returncode != 0
        and "is not valid" in said
        and latest_revision(curator, RESULT_PAGE)["revid"] == stored["revid"],
        "importTextFiles.php, which skips the checks on save, cannot store the words either",
        said[-400:],
    )

    # An XML import skips the checks on save, so the words are dropped on the way in.
    imported = json.loads(json.dumps(example))
    imported["wikithon"]["id"] = IMPORTED_WIKITHON
    dump = work / "smoke-import.xml"
    content = escape(json.dumps(imported, ensure_ascii=False))
    dump.write_text(
        '<mediawiki xmlns="http://www.mediawiki.org/xml/export-0.11/"'
        ' version="0.11" xml:lang="en">\n'
        "  <page>\n"
        f"    <title>{escape(IMPORTED_PAGE)}</title>\n"
        "    <revision>\n"
        f"      <timestamp>{datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ')}</timestamp>\n"
        "      <contributor><username>Smoke test</username></contributor>\n"
        "      <comment>Smoke test: a result that still quotes proposals</comment>\n"
        "      <model>BenangMerahClusters</model>\n"
        "      <format>application/json</format>\n"
        f'      <text xml:space="preserve">{content}</text>\n'
        "    </revision>\n"
        "  </page>\n"
        "</mediawiki>\n",
        encoding="utf-8",
    )
    run_maintenance(mw, "importDump", "--username-prefix=smoke", str(dump))
    dump.unlink()
    revision = latest_revision(admin, IMPORTED_PAGE)
    expected = json.loads(json.dumps(imported))
    for entry in expected["groups"]:
        for excerpt in entry["representatives"]:
            excerpt.pop("text", None)
            excerpt.pop("gloss", None)
    for excerpt in expected["unique"]:
        excerpt.pop("text", None)
        excerpt.pop("gloss", None)
    check(
        revision["data"] == expected and not quotes(revision["slots"]["main"]["content"]),
        "an XML import keeps a result's pointers and drops the proposals' words",
    )
    answer = admin.api(
        action="delete", title=IMPORTED_PAGE, reason="Smoke test: clean up", token=admin.token()
    )
    if "delete" not in answer:
        raise SystemExit(f"FAILED: could not delete {IMPORTED_PAGE}: {answer}")


def check_withdrawal(base: str, mw: Path, credentials: dict[str, str], smw: bool) -> None:
    """A quoted proposal that is opted out, or whose page is deleted, is withdrawn at once."""
    admin = Session(base)
    admin.login(credentials["ADMIN_USER"], credentials["ADMIN_PASS"])
    curator = Session(base)
    curator.login(credentials["CURATOR_USER"], credentials["CURATOR_PASS"])
    anon = Session(base)
    path = f"Special:BenangMerah/{EXAMPLE}"

    def view(lang: str = "en") -> str:
        status, _, html = anon.get("index.php", title=path, uselang=lang)
        if status != 200:
            raise SystemExit(f"FAILED: {path} answered {status}")
        return html

    def shown(when: str) -> None:
        html = view()
        if smw:
            check(
                QUOTED_WORDS in html and QUOTED_GLOSS in html and names(html, QUOTED_RESPONSE),
                f"{when}, Special:BenangMerah quotes the proposal again, from its page",
            )
        else:
            check(
                not quotes(html) and ELSEWHERE in html and names(html, QUOTED_RESPONSE),
                f"{when}, Special:BenangMerah links to the proposal again",
            )

    def withdrawn(when: str) -> None:
        html = view()
        check(
            WITHDRAWN in html
            and WITHDRAWN_SHORT in html
            and not quotes(html)
            and not names(html, QUOTED_RESPONSE),
            f"{when}, Special:BenangMerah says the proposal was withdrawn, "
            "without its words or its name",
        )
        # A curator decision now makes a new revision; neither it, its diff, the
        # raw page nor any API answer carries the words.
        before = latest_revision(curator, RESULT_PAGE)
        answer = curator.api(
            action="benangmerah",
            wikithon=EXAMPLE,
            op="note",
            group="g1",
            note=f"Smoke test: {when}",
            baserevid=str(before["revid"]),
            token=curator.token(),
        )
        after = latest_revision(curator, RESULT_PAGE)
        compared = curator.api(
            action="compare", fromrev=str(before["revid"]), torev=str(after["revid"])
        )
        _, _, diff = anon.get(
            "index.php", title=RESULT_PAGE, diff=str(after["revid"]), oldid=str(before["revid"])
        )
        _, _, raw = anon.get("index.php", title=RESULT_PAGE, action="raw")
        parsed = anon.api(action="parse", page=RESULT_PAGE, prop="text")
        _, _, issue = anon.get("index.php", title=ISSUE_PAGE, uselang="en")
        texts = {
            "the new revision": after["slots"]["main"]["content"],
            "action=benangmerah": json.dumps(answer, ensure_ascii=False),
            "action=compare": json.dumps(compared, ensure_ascii=False),
            "the diff page": diff,
            "the raw page": raw,
            "action=parse": json.dumps(parsed, ensure_ascii=False),
            "the issue page with {{#benangmerah:}}": issue,
        }
        carried = [what for what, text in texts.items() if quotes(text)]
        check(
            answer.get("benangmerah", {}).get("result") == "Success"
            and after["revid"] > before["revid"]
            and not words_in(after["data"])
            and not carried,
            f"{when}, no new revision, diff, raw view, embed or API answer carries the words",
            ", ".join(carried),
        )
        undone = curator.api(
            action="edit",
            title=RESULT_PAGE,
            undo=str(after["revid"]),
            summary="Smoke test: take the note back",
            token=curator.token(),
        )
        if undone.get("edit", {}).get("result") != "Success":
            raise SystemExit(f"FAILED: could not take the note back: {undone}")

    # The author opts out.
    edit = admin.api(
        action="edit",
        title=QUOTED_RESPONSE,
        appendtext="\n[[Category:Benang Merah opt-out]]",
        summary="Smoke test: opt out",
        token=admin.token(),
    )["edit"]
    run_maintenance(mw, "runJobs")
    withdrawn("once its author opts out")
    html = view("id")
    check(
        "Usulan ini sudah ditarik" in html and "usulan yang sudah ditarik" in html,
        "the withdrawn notes speak Indonesian with uselang=id",
    )
    admin.api(
        action="edit",
        title=QUOTED_RESPONSE,
        undo=str(edit["newrevid"]),
        summary="Smoke test: opt back in",
        token=admin.token(),
    )
    run_maintenance(mw, "runJobs")
    shown("once its author opts back in")

    # An admin deletes the proposal, as for safeguarding, then restores it.
    answer = admin.api(
        action="delete",
        title=QUOTED_RESPONSE,
        reason="Smoke test: delete a quoted proposal",
        token=admin.token(),
    )
    check("delete" in answer, "an admin deletes the quoted proposal")
    run_maintenance(mw, "runJobs")
    withdrawn("once its page is deleted")
    answer = admin.api(
        action="undelete",
        title=QUOTED_RESPONSE,
        reason="Smoke test: restore the proposal",
        token=admin.token(),
    )
    check("undelete" in answer, "an admin restores the proposal")
    admin.api(action="purge", titles=QUOTED_RESPONSE, forcelinkupdate="1")
    if smw:
        run_maintenance(mw, "SemanticMediaWiki:rebuildData", f"--page={QUOTED_RESPONSE}")
    run_maintenance(mw, "runJobs")
    shown("once the page is restored")

    # Nothing above, nor any import or curator action before it, ever put the
    # words into either result page.
    for title in (RESULT_PAGE, SYNTHETIC_RESULT_PAGE):
        revisions = every_revision(curator, title)
        carrying = [
            str(revision["revid"])
            for revision in revisions
            if quotes(revision["slots"]["main"].get("content", ""))
            or words_in(json.loads(revision["slots"]["main"].get("content") or "{}"))
        ]
        check(
            bool(revisions) and not carrying,
            f"no revision of {title} carries a proposal's words",
            "revisions " + ", ".join(carrying),
        )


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
        "Consent mode: opt-in." in report and "Left out: 1 (opted out: 1, " in report,
        "exportResponses.php leaves out the response that says no, and counts it",
    )
    check(OPTED_OUT_PAGE not in report, "without --verbose, the opted-out title is not printed")
    check(output.stat().st_mode & 0o077 == 0, "the export file is readable by its owner only")

    verbose = run_maintenance(
        mw, "BenangMerah:exportResponses", "--wikithon", SYNTHETIC, "--verbose"
    )
    check(
        f"opted out: {OPTED_OUT_PAGE}" in verbose.stderr,
        "with --verbose, the opted-out title is listed, with the reason",
    )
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


def check_consent(
    base: str, mw: Path, root: Path, work: Path, credentials: dict[str, str], smw: bool
) -> None:
    """Benang Merah uses a proposal only with its author's own yes, or a curator's record."""
    admin = Session(base)
    admin.login(credentials["ADMIN_USER"], credentials["ADMIN_PASS"])
    curator = Session(base)
    curator.login(credentials["CURATOR_USER"], credentials["CURATOR_PASS"])
    writer = Session(base)
    writer.login(credentials["WRITER_USER"], credentials["WRITER_PASS"])
    classmate = Session(base)
    classmate.login(credentials["CLASSMATE_USER"], credentials["CLASSMATE_PASS"])
    anon = Session(base)
    path = f"Special:BenangMerah/{CONSENT_WIKITHON}"
    settings = work / CONSENT_SETTINGS
    titles = (WRITER_PAGE, MOVED_PAGE, RENAMED_PAGE)

    def use_settings(values: dict[str, str] | None) -> None:
        """Other consent settings, which LocalSettings.dev.php reads; None for the defaults."""
        if values is None:
            settings.unlink(missing_ok=True)
        else:
            settings.write_text(json.dumps(values), encoding="utf-8")

    def clean_up() -> None:
        use_settings(None)
        for title in (*titles, CONSENT_RESULT_PAGE):
            admin.api(
                action="delete", title=title, reason="Smoke test: clean up", token=admin.token()
            )

    def write(session: Session, title: str, consent: str, summary: str) -> int:
        params = {
            "wikithon": CONSENT_WIKITHON,
            "title_jv": "Usulan sintetis",
            "text_jv": f"{WRITER_WORDS}.",
            "title_id": "Usulan sintetis",
            "text_id": f"{WRITER_GLOSS}.",
            "consent": consent,
            "synthetic": "yes",
        }
        text = "{{WikithonResponse\n" + "".join(f"|{k}={v}\n" for k, v in params.items()) + "}}"
        answer = session.api(
            action="edit", title=title, text=text, summary=summary, token=session.token()
        )
        if "newrevid" not in answer.get("edit", {}):
            raise SystemExit(f"FAILED: {summary}: {answer}")
        return int(answer["edit"]["pageid"])

    def view() -> str:
        status, _, html = anon.get("index.php", title=path, uselang="en")
        if status != 200:
            raise SystemExit(f"FAILED: {path} answered {status}")
        return html

    def shown(title: str, when: str) -> str:
        html = view()
        if smw:
            ok = WRITER_WORDS in html and WRITER_GLOSS in html
        else:
            ok = ELSEWHERE in html and WRITER_WORDS not in html
        check(
            ok and names(html, title) and WITHDRAWN not in html,
            f"{when}, Special:BenangMerah "
            + ("quotes the proposal" if smw else "links to the proposal"),
        )
        return html

    def withdrawn(when: str) -> str:
        html = view()
        check(
            WITHDRAWN in html
            and WRITER_WORDS not in html
            and WRITER_GLOSS not in html
            and not any(names(html, title) for title in titles),
            f"{when}, Special:BenangMerah says the proposal was withdrawn, "
            "without its words or its name",
        )
        return html

    def export(*args: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            ["php", "maintenance/run.php", "BenangMerah:exportResponses"]
            + ["--wikithon", CONSENT_WIKITHON, *args],
            cwd=mw,
            capture_output=True,
            text=True,
            check=False,
        )

    def records(session: Session) -> list[dict]:
        """The log entries about the proposal that a user may see, newest first, by page id."""
        answer = session.api(
            action="query",
            list="logevents",
            letype="benangmerah",
            leprop="ids|title|type|comment",
            lelimit="50",
        )
        return [entry for entry in answer["query"]["logevents"] if entry["logpage"] == page_id]

    def record(title: str, kind: str, reason: str) -> None:
        """A curator records consent or its withdrawal through Special:BenangMerahConsent."""
        status, _, html = curator.get("index.php", title=f"Special:BenangMerahConsent/{title}")
        form = next((f for f in forms_of(html) if "wpReason" in f["fields"]), None)
        check(
            status == 200
            and form is not None
            and form["fields"].get("wpPage", "").replace("_", " ") == title.replace("_", " "),
            "a curator gets the form on Special:BenangMerahConsent, with the page filled in",
        )
        assert form is not None
        _, _, html = submit(curator, base, form, wpRecord=kind, wpReason=reason)
        check("ext-benangmerah-consent-saved" in html, f"the curator records {kind}, with a reason")

    def moved(source: str, target: str, redirect: bool) -> None:
        params = {"action": "move", "from": source, "to": target, "token": admin.token()}
        params["reason"] = "Smoke test: move a proposal"
        if not redirect:
            params["noredirect"] = "1"
        answer = admin.api(**params)
        if "move" not in answer:
            raise SystemExit(f"FAILED: could not move {source}: {answer}")
        if smw:
            run_maintenance(mw, "SemanticMediaWiki:rebuildData", f"--page={target}")
        run_maintenance(mw, "runJobs")

    page_id = 0
    clean_up()
    try:
        # Writer writes a proposal and says yes; a result quotes it.
        page_id = write(writer, WRITER_PAGE, "yes", "Smoke test: write a proposal and say yes")
        run_maintenance(mw, "runJobs")
        example = (root / "docs/examples/clusters.json").read_text(encoding="utf-8")
        result = json.loads(example.replace(QUOTED_RESPONSE, WRITER_PAGE))
        result["wikithon"]["id"] = CONSENT_WIKITHON
        result_file = work / "consent.clusters.json"
        result_file.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
        run_maintenance(mw, "BenangMerah:importClusters", str(result_file))
        result_file.unlink()
        run_maintenance(mw, "runJobs")
        html = shown(WRITER_PAGE, "once its author says yes")
        check(CONSENT_NOTE in html, "the note on the result says that consent is needed")

        # No job runs between an edit and the view that follows it: a change of
        # mind counts at once.
        write(writer, WRITER_PAGE, "", "Smoke test: take the yes back")
        withdrawn("as soon as its author takes the yes back")
        write(classmate, WRITER_PAGE, "yes", "Smoke test: say yes on someone else's page")
        withdrawn("when another user says yes on the author's page")
        if smw:
            answer = export("--verbose")
            check(
                answer.returncode == 0
                and "Exported responses: 0 (" in answer.stderr
                and "Consent mode: opt-in." in answer.stderr
                and "Left out: 1 (" in answer.stderr
                and f"consent not given by the author: {WRITER_PAGE}" in answer.stderr,
                "exportResponses.php leaves it out too, as consent not given by the author",
                answer.stderr.strip()[-300:],
            )

        # An adult-only Wikithon may run in opt-out mode instead.
        use_settings({"BenangMerahConsentMode": "opt-out"})
        html = shown(WRITER_PAGE, "in opt-out mode, without its author's yes")
        check(OPT_OUT_NOTE in html, "in opt-out mode, the note says which proposals are left out")
        if smw:
            answer = export()
            check(
                "Exported responses: 1 (" in answer.stderr
                and "Consent mode: opt-out." in answer.stderr,
                "in opt-out mode, exportResponses.php exports it",
                answer.stderr.strip()[-300:],
            )
        write(writer, WRITER_PAGE, "no", "Smoke test: say no")
        withdrawn("in opt-out mode, once its author says no")
        use_settings(None)
        write(writer, WRITER_PAGE, "yes", "Smoke test: say yes again")
        shown(WRITER_PAGE, "back in opt-in mode, once its author says yes again")

        # Only a curator records consent given outside the wiki.
        write(classmate, WRITER_PAGE, "", "Smoke test: take someone else's yes away")
        withdrawn("once another user takes the author's yes away")
        form_page = f"Special:BenangMerahConsent/{WRITER_PAGE}"
        _, _, html = classmate.get("index.php", title=form_page)
        offered = any("wpReason" in f["fields"] for f in forms_of(html))
        classmate.post(
            "index.php",
            {
                "title": "Special:BenangMerahConsent",
                "wpPage": WRITER_PAGE,
                "wpRecord": "consent",
                "wpReason": "Smoke test: not a curator",
                "wpEditToken": classmate.token(),
            },
        )
        check(
            not offered and not records(curator),
            "a user without the curator right gets no consent form, and a post records nothing",
        )
        record(WRITER_PAGE, "consent", "Smoke test: a guardian's consent, given on paper")
        shown(WRITER_PAGE, "once a curator records consent given outside the wiki")
        entries = records(curator)
        check(
            len(entries) == 1
            and entries[0]["action"] == "consent"
            and "guardian" in entries[0].get("comment", ""),
            "the record is in the Benang Merah log, with its reason",
        )
        check(not records(anon), "readers without the curator right do not see the log")

        # A moved proposal is followed, with or without a redirect.
        moved(WRITER_PAGE, MOVED_PAGE, redirect=True)
        shown(MOVED_PAGE, "once the proposal is moved, leaving a redirect")
        moved(MOVED_PAGE, RENAMED_PAGE, redirect=False)
        shown(RENAMED_PAGE, "once it is moved again, without a redirect")

        # The author's no wins over any record; a recorded withdrawal over any yes.
        write(writer, RENAMED_PAGE, "no", "Smoke test: say no")
        withdrawn("once its author says no, whatever a curator recorded")
        write(writer, RENAMED_PAGE, "yes", "Smoke test: say yes again")
        shown(RENAMED_PAGE, "once its author says yes again")

        # A consent setting that cannot be used stops the export and keeps every
        # proposal out of the views, saying why; a namespace prefix is fine.
        for values, problem in (
            ({"BenangMerahConsentMode": "opt-maybe"}, "which is not a consent mode"),
            (
                {"BenangMerahConsentCategory": "Smoke test category without a page"},
                "which has no page on this wiki",
            ),
            (
                {"BenangMerahOptOutCategory": "Help:Benang Merah opt-out"},
                "which is not the name of a category",
            ),
        ):
            [(name, value)] = values.items()
            setting = f"$wg{name}"
            use_settings(values)
            html = withdrawn(f"while {setting} is {value}")
            check(
                CONSENT_ERROR in html and setting in html and problem in html,
                f"Special:BenangMerah says that {setting} is not usable",
            )
            if smw:
                output = work / "consent-export.jsonl"
                answer = export("--output", str(output))
                check(
                    answer.returncode != 0
                    and not answer.stdout.strip()
                    and not output.exists()
                    and "The export stopped before reading any proposal" in answer.stderr
                    and setting in answer.stderr
                    and problem in answer.stderr,
                    f"exportResponses.php stops, writes nothing and says {setting} is not usable",
                    answer.stderr.strip()[-300:],
                )
        use_settings({"BenangMerahConsentCategory": "Category:Benang Merah consent"})
        html = shown(RENAMED_PAGE, "with the consent category named with its namespace")
        check(CONSENT_ERROR not in html, "a namespace prefix in the setting is not an error")
        use_settings(None)

        record(RENAMED_PAGE, "withdraw", "Smoke test: the author asked to withdraw it")
        withdrawn("once a curator records that consent was withdrawn, though the author says yes")
        entries = records(curator)
        check(
            [entry["action"] for entry in entries] == ["withdraw", "consent"],
            "both records are in the log, under the page however it moved",
        )
    finally:
        try:
            clean_up()
        except SystemExit:
            pass  # A failure above is the one to report.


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
    check_reader_views(Session(args.base), args.smw)
    check_scroll_boxes(Session(args.base))
    check_pointers_only(args.base, args.mw, args.root, args.work, credentials)
    check_curation(args.base, args.mw, credentials)
    check_merge(args.base, args.root, args.work, credentials)
    check_withdrawal(args.base, args.mw, credentials, args.smw)
    if args.smw:
        check_export(args.mw, args.root, args.work)
    else:
        check_export_needs_smw(args.mw)
    check_consent(args.base, args.mw, args.root, args.work, credentials, args.smw)
    check_notices(args.mw, args.work)
    print(f"All {checks} checks passed.")


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as error:
        sys.stderr.write(error.stdout + error.stderr)
        command = " ".join(error.cmd)
        raise SystemExit(f"FAILED: {command} exited with {error.returncode}") from None
