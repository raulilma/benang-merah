# SPDX-License-Identifier: GPL-2.0-or-later
"""Smoke test of removing Benang Merah from the development wiki, as the runbook says.

smoke_removal.sh runs this after setup.sh; in CI it comes last, after smoke.sh
and smoke_round.sh, whose result pages, older revisions, deleted results,
consent log entries, change tags, watchlist entries and pages that embed a
result are what it removes. It adds a talk page about a result, with two
revisions, and follows "Removing everything" in docs/runbook.md:

- removeData.php without --remove counts what there is, as the database
  holds it, lists the pages that embed a result, and changes nothing;
- --remove refuses to start while the consent log has entries and neither
  --consent-log nor --keep-consent-log is given, and changes nothing;
- --remove --consent-log deletes every result and talk page, removes every
  revision of them for good, deleted ones included, with their text and the
  edit summaries that nothing else uses, takes them off watchlists, deletes
  the change tags and the consent log with its reasons, and says so; run
  again, it finds none of it;
- with the extension out of LocalSettings.php, which LocalSettings.dev.php
  does for scripts run with BENANG_MERAH_DEV_REMOVED=1,
  sql/drop-tables.sql drops the tables and the note update.php keeps,
  emptyUserGroup.php empties the curators' group, and update.php makes none
  of the tables again.

Then it reads the wiki's database file itself: no table whose name starts with
benangmerah_; no page, revision or deleted revision in the namespaces of
results, and no slot, content or text that one of them had; every other page,
revision and deleted revision as it was, with its text; no consent log entry,
change tag, curator, watchlist entry or recent edit of a result; no edit
summary of theirs and no reason of the consent log that nothing else uses,
and no row that points at a comment that is gone; no note of update.php.
Last, none of it made the extension raise a PHP warning or a deprecation
notice. It needs no web server. smoke_removal.sh puts the wiki's
database back afterwards, so the development wiki keeps Benang Merah.

Needs what smoke.py needs, for its check of PHP notices: uv run --no-project
--with jsonschema --with rfc3339-validator python mediawiki/dev/smoke_removal.py
"""

from __future__ import annotations

import argparse
import contextlib
import os
import re
import sqlite3
import subprocess
from collections.abc import Iterable
from pathlib import Path

from smoke import notices_from_extension

# The namespaces of results and of talk about them on the development wiki.
RESULTS = (2440, 2441)
IN_RESULTS = "IN (2440, 2441)"
TABLES = ("benangmerah_answer", "benangmerah_reading", "benangmerah_screening")
TAGS = ("benangmerah-import", "benangmerah-curation")
TALK = "BenangMerah_talk:Removal_smoke_test"
# Where MediaWiki 1.43 to 1.47 keep the id of a comment, such as an edit summary
# or a log reason: every such column of its tables.json.
COMMENT_FIELDS = (
    ("revision", "rev_comment_id"),
    ("archive", "ar_comment_id"),
    ("logging", "log_comment_id"),
    ("recentchanges", "rc_comment_id"),
    ("protected_titles", "pt_reason_id"),
    ("block", "bl_reason_id"),
    ("image", "img_description_id"),
    ("oldimage", "oi_description_id"),
    ("filearchive", "fa_description_id"),
    ("filearchive", "fa_deleted_reason_id"),
    ("filerevision", "fr_description_id"),
)

checks = 0


def check(condition: bool, what: str, detail: str = "") -> None:
    global checks
    checks += 1
    if not condition:
        raise SystemExit(f"FAILED: {what}" + (f"\n{detail}" if detail else ""))
    print(f"ok {checks}: {what}")


def output(answer: subprocess.CompletedProcess) -> str:
    return f"exit {answer.returncode}\n{answer.stdout}\n{answer.stderr}"


def chunks(values: Iterable[int], size: int = 500) -> Iterable[list[int]]:
    values = sorted(values)
    for start in range(0, len(values), size):
        yield values[start : start + size]


def text(value: object) -> str:
    """A value MediaWiki stored as text or as a blob, as text."""
    return value.decode("utf-8") if isinstance(value, bytes) else str(value)


class Wiki:
    """The development wiki: its maintenance scripts and its database file."""

    def __init__(self, mw: Path, root: Path, work: Path) -> None:
        self.mw = mw
        self.root = root
        self.database = work / "data" / "benangmerah_dev.sqlite"

    def maintenance(
        self, *args: str, stdin: str | None = None, removed: bool = False
    ) -> subprocess.CompletedProcess:
        environment = dict(os.environ)
        if removed:
            environment["BENANG_MERAH_DEV_REMOVED"] = "1"
        return subprocess.run(
            ["php", "maintenance/run.php", *args],
            cwd=self.mw,
            input=stdin,
            capture_output=True,
            text=True,
            env=environment,
            check=False,
            timeout=1200,
        )

    def read(self) -> contextlib.closing[sqlite3.Connection]:
        """The database, to read only, closed again after a with block."""
        return contextlib.closing(sqlite3.connect(f"{self.database.as_uri()}?mode=ro", uri=True))


def count(db: sqlite3.Connection, sql: str, *params: object) -> int:
    return int(db.execute(sql, params).fetchone()[0])


def revisions_with_text(db: sqlite3.Connection, revisions: set[int]) -> dict[int, set[str]]:
    """The address of the content of each slot of these revisions, by revision."""
    found: dict[int, set[str]] = {}
    for chunk in chunks(revisions):
        marks = ",".join("?" * len(chunk))
        for revision, address in db.execute(
            "SELECT slot_revision_id, content_address FROM slots"
            f" JOIN content ON content_id = slot_content_id WHERE slot_revision_id IN ({marks})",
            chunk,
        ):
            found.setdefault(int(revision), set()).add(text(address))
    return found


def text_ids(addresses: Iterable[str]) -> set[int]:
    return {int(m.group(1)) for a in addresses if (m := re.fullmatch(r"tt:(\d+)", a))}


def existing(db: sqlite3.Connection, table: str, key: str, ids: Iterable[int]) -> set[int]:
    """Which of these ids a row of the table still has."""
    found: set[int] = set()
    for chunk in chunks(ids):
        marks = ",".join("?" * len(chunk))
        rows = db.execute(f"SELECT {key} FROM {table} WHERE {key} IN ({marks})", chunk)
        found |= {int(value) for (value,) in rows}
    return found


def latest(db: sqlite3.Connection, pages: Iterable[int]) -> dict[int, int]:
    """The latest revision of each of these pages that is still there."""
    found: dict[int, int] = {}
    for chunk in chunks(pages):
        marks = ",".join("?" * len(chunk))
        rows = db.execute(
            f"SELECT page_id, page_latest FROM page WHERE page_id IN ({marks})", chunk
        )
        found |= {int(page): int(revision) for page, revision in rows}
    return found


def comment_fields(db: sqlite3.Connection) -> list[tuple[str, str]]:
    """The columns of COMMENT_FIELDS whose table this wiki has."""
    tables = {text(name) for (name,) in db.execute("SELECT name FROM sqlite_master")}
    return [(table, field) for table, field in COMMENT_FIELDS if table in tables]


def unused_comments(db: sqlite3.Connection, ids: set[int]) -> set[int]:
    """Which of these comments are still there with nothing that uses them."""
    left = existing(db, "comment", "comment_id", ids)
    for table, field in comment_fields(db):
        left -= existing(db, table, field, left)
    return left


def dangling_comments(db: sqlite3.Connection) -> int:
    """How many rows point at a comment that is not there."""
    return sum(
        count(
            db,
            f"SELECT COUNT(*) FROM {table} LEFT JOIN comment ON comment_id = {field}"
            f" WHERE {field} != 0 AND comment_id IS NULL",
        )
        for table, field in comment_fields(db)
    )


def snapshot(db: sqlite3.Connection) -> dict:
    """What the wiki holds, for the checks before and after the removal."""

    def ids(sql: str) -> set[int]:
        return {int(value) for (value,) in db.execute(sql)}

    live = "SELECT rev_id FROM revision JOIN page ON page_id = rev_page WHERE page_namespace"
    result_live = ids(f"{live} {IN_RESULTS}")
    result_archived = ids(f"SELECT ar_rev_id FROM archive WHERE ar_namespace {IN_RESULTS}")
    others = ids(f"{live} NOT {IN_RESULTS}") | ids(
        f"SELECT ar_rev_id FROM archive WHERE ar_namespace NOT {IN_RESULTS}"
    )
    results = result_live | result_archived
    result_slots = revisions_with_text(db, results)
    # The edit summaries of their revisions, and the curators' reasons in the consent log.
    comments = ids(
        "SELECT rev_comment_id FROM revision JOIN page ON page_id = rev_page"
        f" WHERE page_namespace {IN_RESULTS}"
    ) | ids(f"SELECT ar_comment_id FROM archive WHERE ar_namespace {IN_RESULTS}")
    comments |= ids(
        "SELECT log_comment_id FROM logging WHERE CAST(log_type AS TEXT) = 'benangmerah'"
    )
    embeds = ids(
        "SELECT DISTINCT tl_from FROM templatelinks JOIN linktarget ON lt_id = tl_target_id"
        " JOIN page ON page_id = tl_from"
        f" WHERE lt_namespace = 2440 AND page_namespace NOT {IN_RESULTS}"
    )
    return {
        "pages": count(db, f"SELECT COUNT(*) FROM page WHERE page_namespace {IN_RESULTS}"),
        "revisions": len(result_live),
        "archived": len(result_archived),
        "result_revisions": results,
        "result_texts": text_ids(a for addresses in result_slots.values() for a in addresses),
        "comments": comments,
        "other_pages": latest(
            db, ids(f"SELECT page_id FROM page WHERE page_namespace NOT {IN_RESULTS}")
        ),
        "other_revisions": revisions_with_text(db, others),
        "watched": count(db, f"SELECT COUNT(*) FROM watchlist WHERE wl_namespace {IN_RESULTS}"),
        "log": count(
            db, "SELECT COUNT(*) FROM logging WHERE CAST(log_type AS TEXT) = 'benangmerah'"
        ),
        "tags": {
            text(name): int(uses)
            for name, uses in db.execute(
                "SELECT ctd_name, ctd_count FROM change_tag_def"
                " WHERE CAST(ctd_name AS TEXT) IN (?, ?)",
                TAGS,
            )
        },
        "curators": count(
            db,
            "SELECT COUNT(*) FROM user_groups WHERE CAST(ug_group AS TEXT) = 'benangmerah-curator'",
        ),
        "embeds": len(embeds),
        "tables": sorted(
            text(name)
            for (name,) in db.execute(
                "SELECT name FROM sqlite_master"
                " WHERE type = 'table' AND name LIKE 'benangmerah\\_%' ESCAPE '\\'"
            )
        ),
        "note": count(
            db,
            "SELECT COUNT(*) FROM updatelog"
            " WHERE CAST(ul_key AS TEXT) = 'BenangMerah-answers-start'",
        ),
        "dangling": dangling_comments(db),
    }


def counted(stdout: str, found: dict) -> bool:
    """Whether removeData.php printed these counts of what there is."""
    printed = stdout.splitlines()
    pages = found["pages"]
    lines = [
        f"  Result pages and their talk pages: {pages}, with {found['revisions']} revisions",
        f"  Revisions of them deleted before, kept in the archive: {found['archived']}",
        f"  Watchlist entries for them: {found['watched']}",
        f"  Consent log entries: {found['log']}",
    ]
    tags = next((line for line in printed if line.startswith("  Change tags: ")), "")
    if found["tags"]:
        tags_said = all(f"{name} ({uses} uses)" in tags for name, uses in found["tags"].items())
    else:
        tags_said = tags == "  Change tags: none"
    return tags_said and all(line in printed for line in lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--mw", required=True, type=Path, help="MediaWiki folder")
    parser.add_argument("--root", required=True, type=Path, help="Repository root")
    parser.add_argument("--work", required=True, type=Path, help="The work folder of the wiki")
    args = parser.parse_args()
    credentials = dict(
        line.split("=", 1)
        for line in (args.work / "credentials.env").read_text().splitlines()
        if "=" in line
    )
    error_log = args.work / "logs" / "error.log"
    start = error_log.stat().st_size if error_log.exists() else 0
    wiki = Wiki(args.mw, args.root, args.work)

    # A curator's talk about a result, in two revisions.
    question = "Is group g1 the same idea as g2?"
    for words in (question, f"{question} Yes, merged."):
        answer = wiki.maintenance(
            "edit",
            "--user",
            credentials["CURATOR_USER"],
            "--summary",
            "Smoke test of the removal: a curator's talk about a result",
            TALK,
            stdin=words + "\n\nEverything here is synthetic.",
        )
        check(
            answer.returncode == 0, "a curator writes on a talk page about a result", output(answer)
        )

    # The curator watches it, which MediaWiki records for the talk page and the
    # page it is about. edit.php does not watch, so eval.php does what the watch
    # star does, in one line.
    curator = credentials["CURATOR_USER"]
    answer = wiki.maintenance(
        "eval",
        stdin="$s = MediaWiki\\MediaWikiServices::getInstance(); return $s->getWatchlistManager()"
        f"->addWatchIgnoringRights( $s->getUserFactory()->newFromName( '{curator}' ),"
        f" MediaWiki\\Title\\Title::newFromText( '{TALK}' ) )->isGood()"
        " ? 'watch added' : 'no watch'\n",
    )
    check("watch added" in answer.stdout, "the curator watches the talk page", output(answer))

    with wiki.read() as db:
        before = snapshot(db)
    check(
        before["pages"] > 1
        and before["archived"] > 0
        and before["log"] > 0
        and before["watched"] > 0
        and before["embeds"] > 0
        and before["curators"] > 0
        and before["tags"]
        and set(before["tags"]) <= set(TAGS)
        and before["tables"] == sorted(TABLES)
        and before["note"] == 1
        and before["result_texts"],
        "the wiki holds result and talk pages, deleted results, consent log entries, watchlist "
        "entries, pages that embed a result, a curator, change tags, the three tables and the "
        "note of update.php",
        repr({key: value for key, value in before.items() if not isinstance(value, (set, dict))}),
    )

    answer = wiki.maintenance("BenangMerah:removeData")
    listed = answer.stdout.partition("they show that text instead.\n")[2].splitlines()
    listed_pages = [line for line in listed if line.startswith("  ") and line[2:5] != "and"]
    check(
        answer.returncode == 0
        and counted(answer.stdout, before)
        and f"  Tables: {', '.join(TABLES)}" in answer.stdout
        and len(listed_pages) == min(before["embeds"], 50)
        and "Nothing was removed." in answer.stdout,
        "removeData.php counts what there is as the database holds it, and lists the pages "
        "that embed a result",
        output(answer),
    )
    answer = wiki.maintenance("BenangMerah:removeData", "--remove")
    with wiki.read() as db:
        unchanged = snapshot(db) == before
    check(
        answer.returncode != 0
        and "--consent-log" in answer.stderr + answer.stdout
        and "--keep-consent-log" in answer.stderr + answer.stdout
        and unchanged,
        "--remove refuses to start until the host decides about the consent log, "
        "and changes nothing",
        output(answer),
    )

    answer = wiki.maintenance("BenangMerah:removeData", "--remove", "--consent-log")
    removed = len(before["result_revisions"])
    texts = len(before["result_texts"])
    check(
        answer.returncode == 0
        and f"Deleted {before['pages']} pages." in answer.stdout
        and f"Removed {removed} revisions for good, with {texts} stored texts and " in answer.stdout
        and f"Took {before['watched']} watchlist entries off." in answer.stdout
        and f"Deleted {before['log']} consent log entries, with " in answer.stdout
        and "Deleted the change tags " in answer.stdout,
        "--remove --consent-log deletes the pages and removes every revision of them for good, "
        "with the watchlist entries, the consent log and the change tags",
        output(answer),
    )
    answer = wiki.maintenance("BenangMerah:removeData")
    check(
        answer.returncode == 0
        and counted(
            answer.stdout,
            {"pages": 0, "revisions": 0, "archived": 0, "watched": 0, "log": 0, "tags": {}},
        )
        and "Pages that show a result" in answer.stdout,
        "run again, it finds none of it, and still lists the pages that embed a result, "
        "to edit by hand",
        output(answer),
    )

    answer = wiki.maintenance(
        "sql", str(args.root / "mediawiki/BenangMerah/sql/drop-tables.sql"), removed=True
    )
    check(
        answer.returncode == 0, "with the extension out, sql/drop-tables.sql runs", output(answer)
    )
    answer = wiki.maintenance("emptyUserGroup", "benangmerah-curator", removed=True)
    check(answer.returncode == 0, "emptyUserGroup.php empties the curators' group", output(answer))
    answer = wiki.maintenance("update", "--quick", removed=True)
    check(answer.returncode == 0, "update.php runs without the extension", output(answer))

    with wiki.read() as db:
        after = snapshot(db)
        model_rows = count(
            db,
            "SELECT COUNT(*) FROM content JOIN content_models ON model_id = content_model"
            " WHERE CAST(model_name AS TEXT) = 'BenangMerahClusters'",
        )
        slots_left = existing(db, "slots", "slot_revision_id", before["result_revisions"])
        texts_left = existing(db, "text", "old_id", before["result_texts"])
        others = before["other_revisions"]
        other_texts = text_ids(a for addresses in others.values() for a in addresses)
        other_texts_left = existing(db, "text", "old_id", other_texts)
        other_revisions_left = revisions_with_text(db, set(others))
        other_pages_left = latest(db, before["other_pages"])
        comments_left = unused_comments(db, before["comments"])
        dangling = dangling_comments(db)
        recent_edits = count(
            db,
            f"SELECT COUNT(*) FROM recentchanges WHERE rc_namespace {IN_RESULTS} AND rc_logid = 0",
        )
    check(
        after["tables"] == [] and after["note"] == 0,
        "no benangmerah_ table and no note of update.php is left",
    )
    check(
        after["pages"] == 0 and after["revisions"] == 0 and after["archived"] == 0,
        "no page, revision or deleted revision is left in the namespaces of results",
    )
    check(
        not slots_left and not texts_left and model_rows == 0,
        "no slot, content or text that a revision of a result or of its talk page had is left",
        f"slots of {sorted(slots_left)[:10]}, texts {sorted(texts_left)[:10]}, "
        f"content of the result model {model_rows}",
    )
    check(
        other_pages_left == before["other_pages"]
        and other_revisions_left == others
        and other_texts_left == other_texts,
        "every other page, revision and deleted revision is as it was, with its text",
    )
    check(
        after["log"] == 0 and not after["tags"] and after["curators"] == 0,
        "no consent log entry, change tag or curator is left",
    )
    check(
        not comments_left and dangling <= before["dangling"],
        "no edit summary of theirs and no reason in the consent log is left, where nothing else "
        "uses the same words, and nothing points at a comment that is gone",
        f"left {sorted(comments_left)[:10]}, rows that point at no comment {dangling}, "
        f"before {before['dangling']}",
    )
    check(
        after["watched"] == 0 and recent_edits == 0,
        "no watchlist entry for a result or talk page, and no recent edit of one, is left",
    )

    new = args.work / "logs" / "removal-error.log"
    if error_log.exists():
        with error_log.open("rb") as handle:
            handle.seek(start)
            new.write_bytes(handle.read())
    ours = notices_from_extension(new)
    new.unlink(missing_ok=True)
    check(
        not ours,
        "the removal made the extension raise no PHP warning or deprecation notice",
        "\n".join(ours[:3])[:600],
    )
    print(f"All {checks} checks of the removal passed.")


if __name__ == "__main__":
    main()
