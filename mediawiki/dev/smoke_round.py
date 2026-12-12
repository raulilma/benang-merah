# SPDX-License-Identifier: GPL-2.0-or-later
"""Smoke test of the one command for a grouping round, on the development wiki.

smoke_round.sh runs this after setup.sh; in CI it comes after smoke.sh. It
runs mediawiki/round/round.sh as a wiki admin would, with settings files in
the work folder, and checks on the wiki what each round did. It needs no web
server: it reads pages with getText.php.

With Semantic MediaWiki (the MediaWiki 1.43 wiki):

- exportResponses.php --question-output writes the question file from the
  synthetic Wikithon's page: its id, its question in each language the page
  holds, and the page's address, and nothing else;
- --check finds PHP, the wiki, the engine, and the model that setup.sh
  downloaded;
- a round with the question file of data/synthetic, written by hand, saves a
  new result for the synthetic Wikithon, with that question, still marked
  synthetic; it runs with OFFLINE=yes, so it uses no network;
- a dry run with the question from the wiki checks a new result and saves
  nothing;
- a round does not start while another one holds the lock, and clears the
  lock folder that an earlier version of round.sh left behind when the round
  that made it is gone;
- a round over a result that a curator has worked on saves the new result
  with the curator's note carried over, and --force starts again from the
  engine;
- a round for a Wikithon that no page names, as when its id is misspelt,
  stops at the export, says why and saves nothing;
- after every round, the work folder holds the log and the lock file, which
  nothing holds, and nothing else: no file with proposals' words, and the log
  holds none of their words;
- none of these rounds made the extension raise a PHP warning or a
  deprecation notice.

Without Semantic MediaWiki (the MediaWiki 1.47 wiki), --check passes, and a
round stops at the export, which needs Semantic MediaWiki, and saves nothing.

Needs what smoke.py needs, for its check of PHP notices: uv run --no-project
--with jsonschema --with rfc3339-validator python mediawiki/dev/smoke_round.py
"""

from __future__ import annotations

import argparse
import fcntl
import json
import os
import shutil
import subprocess
from pathlib import Path

from smoke import notices_from_extension

SYNTHETIC = "Wikithon:Sintetis_Berani_Bercerita_di_Sekolah"
RESULT_PAGE = f"BenangMerah:{SYNTHETIC}"
# A Wikithon that no proposal is written for, and that has no page.
EMPTY = "Wikithon:Smoke_test_round_without_proposals"
NOTE = "Smoke test of round.sh: a curator's note"

checks = 0


def check(condition: bool, what: str, detail: str = "") -> None:
    global checks
    checks += 1
    if not condition:
        raise SystemExit(f"FAILED: {what}" + (f"\n{detail}" if detail else ""))
    print(f"ok {checks}: {what}")


class Rounds:
    """round.sh and the wiki it works on."""

    def __init__(self, mw: Path, root: Path, work: Path) -> None:
        self.mw = mw
        self.root = root
        self.folder = work / "round-smoke"
        shutil.rmtree(self.folder, ignore_errors=True)
        self.folder.mkdir()
        # The round's own work folder, which round.sh creates.
        self.work = self.folder / "work"
        self.lock = self.work / "round.lock"
        engine = root / "engine/.venv/bin/benang-merah"
        # The model that setup.sh's engine run downloaded.
        listing = subprocess.run([engine, "models"], capture_output=True, text=True, check=True)
        models = listing.stdout.splitlines()[0].removeprefix("Model files in ").strip()
        common = (
            f"WIKI={mw}\nWIKITHON={SYNTHETIC}\nWORK={self.work}\nENGINE={engine}\n"
            f"MODELS={models}\nOFFLINE=yes\nDICTIONARY={root}/data/synthetic/dictionary.tsv\n"
        )
        # Rounds that save keep the synthetic Wikithon's question file, which
        # says that it is synthetic; the wiki cannot know that.
        self.by_hand = self.folder / "by-hand.conf"
        self.by_hand.write_text(common + f"QUESTION={root}/data/synthetic/wikithon.json\n")
        self.from_wiki = self.folder / "from-wiki.conf"
        self.from_wiki.write_text(common)

    def run(self, settings: Path, *args: str) -> subprocess.CompletedProcess:
        environment = {
            key: value for key, value in os.environ.items() if key != "BENANG_MERAH_CACHE"
        }
        return subprocess.run(
            ["sh", str(self.root / "mediawiki/round/round.sh"), "--config", str(settings), *args],
            capture_output=True,
            text=True,
            env=environment,
            timeout=600,
        )

    def maintenance(self, *args: str, stdin: str | None = None) -> subprocess.CompletedProcess:
        return subprocess.run(
            ["php", "maintenance/run.php", *args],
            cwd=self.mw,
            input=stdin,
            capture_output=True,
            text=True,
            check=False,
        )

    def page(self, title: str) -> dict | None:
        """The result saved on a page, or None when there is no page."""
        answer = self.maintenance("getText", title)
        return json.loads(answer.stdout) if answer.returncode == 0 else None

    def log(self) -> str:
        path = self.work / "round.log"
        return path.read_text(encoding="utf-8") if path.exists() else ""

    def held(self) -> bool:
        """Whether something holds the lock, which a round holds with flock."""
        if not self.lock.is_file():
            return False
        with self.lock.open() as handle:
            try:
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                return True
            fcntl.flock(handle, fcntl.LOCK_UN)
        return False

    def clean(self, what: str) -> None:
        left = sorted(path.name for path in self.work.iterdir()) if self.work.exists() else []
        check(
            left in (["round.log"], ["round.lock", "round.log"]) and not self.held(),
            f"{what}: the work folder holds only the log and the lock file, which nothing holds",
            ", ".join(left),
        )


def output(answer: subprocess.CompletedProcess) -> str:
    return f"exit {answer.returncode}\n{answer.stdout}\n{answer.stderr}"


def check_question_file(rounds: Rounds) -> None:
    path = rounds.folder / "wikithon.json"
    answer = rounds.maintenance(
        "BenangMerah:exportResponses",
        "--wikithon",
        SYNTHETIC,
        "--output",
        str(rounds.folder / "responses.jsonl"),
        "--question-output",
        str(path),
    )
    check(answer.returncode == 0, "exportResponses.php --question-output runs", answer.stderr)
    (rounds.folder / "responses.jsonl").unlink()
    written = json.loads(path.read_text(encoding="utf-8"))
    path.unlink()
    expected = json.loads(
        (rounds.root / "data/synthetic/wikithon.json").read_text(encoding="utf-8")
    )
    check(
        written.get("id") == expected["id"] and written.get("question") == expected["question"],
        "the question file has the Wikithon's id and its question in each language the page holds",
        json.dumps(written, ensure_ascii=False),
    )
    check(
        set(written) == {"id", "question", "url"}
        and written["url"].startswith("http://localhost/")
        and written["url"].endswith(SYNTHETIC),
        "it also has the page's address, and leaves out source, which the wiki cannot know",
        json.dumps(written, ensure_ascii=False),
    )
    check(
        "Question: in id, en, jv, written to" in answer.stderr,
        "the export's report says which languages the question is in",
        answer.stderr,
    )
    answer = rounds.maintenance("BenangMerah:exportResponses", "--question-output", str(path))
    check(
        answer.returncode != 0 and "needs --wikithon" in answer.stderr and not path.exists(),
        "--question-output without --wikithon stops and writes nothing",
        answer.stderr,
    )


def check_with_smw(rounds: Rounds, credentials: dict[str, str]) -> None:
    check_question_file(rounds)

    answer = rounds.run(rounds.by_hand, "--check")
    check(
        answer.returncode == 0 and "Everything a round needs is in place." in answer.stdout,
        "round.sh --check finds PHP, the wiki, the engine and the model",
        output(answer),
    )

    # A known state: a new result from the engine, whatever curators did.
    before = rounds.page(RESULT_PAGE)
    answer = rounds.run(rounds.by_hand, "--force")
    after = rounds.page(RESULT_PAGE)
    check(
        answer.returncode == 0,
        "a round with a question file written by hand ends well",
        output(answer),
    )
    question = json.loads(
        (rounds.root / "data/synthetic/wikithon.json").read_text(encoding="utf-8")
    )
    check(
        after is not None
        and before is not None
        and after["generated_at"] != before["generated_at"]
        and after["wikithon"] == question
        and after["summary"]["responses_total"] == 72,
        "it saves a new result of the 72 synthetic proposals, with the question file's question, "
        "still marked synthetic",
    )
    log = rounds.log()
    check(
        all(
            line in log
            for line in (
                f"Round for {SYNTHETIC} started",
                "Step 1 of 3: exporting the proposals",
                "    Exported responses: 72",
                "Step 2 of 3: grouping them with the engine.",
                "Step 3 of 3: saving the result on the wiki.",
                f"    Updated {RESULT_PAGE.replace('_', ' ')} (72 responses",
                f"Done. The result is on the wiki, on the page {RESULT_PAGE}.",
            )
        ),
        "the log says what each step did",
        log,
    )
    words = json.loads(
        (rounds.root / "data/synthetic/responses.jsonl").read_text(encoding="utf-8").splitlines()[0]
    )["text"]
    check(
        not any(text.strip()[:40] in log for text in words.values()),
        "the log holds no proposal's words",
    )
    rounds.clean("after a round")

    answer = rounds.run(rounds.from_wiki, "--dry-run")
    check(
        answer.returncode == 0
        and f"Dry run: would update {RESULT_PAGE.replace('_', ' ')}" in answer.stdout
        and "Done. This was a dry run, so nothing was saved on the wiki." in answer.stdout
        and "Question: in id, en, jv" in answer.stdout,
        "a dry run with the question from the wiki checks a new result",
        output(answer),
    )
    check(rounds.page(RESULT_PAGE) == after, "and saves nothing")
    rounds.clean("after a dry run")

    with rounds.lock.open("w") as handle:
        handle.write(f"{os.getpid()}\n")
        handle.flush()
        fcntl.flock(handle, fcntl.LOCK_EX)
        answer = rounds.run(rounds.by_hand)
    check(
        answer.returncode == 3
        and f"Another round is still running (process {os.getpid()})" in answer.stderr,
        "a round does not start while another one holds the lock",
        output(answer),
    )
    check(rounds.page(RESULT_PAGE) == after, "and changes nothing")
    gone = subprocess.Popen(["true"])
    gone.wait()
    rounds.lock.unlink()
    rounds.lock.mkdir()
    (rounds.lock / "pid").write_text(f"{gone.pid}\n")
    answer = rounds.run(rounds.by_hand)
    latest = rounds.page(RESULT_PAGE)
    check(
        answer.returncode == 0
        and "left its lock behind; it was removed." in answer.stdout
        and latest is not None
        and latest["generated_at"] != after["generated_at"],
        "a round clears the lock folder of an earlier round.sh whose round is gone, and saves",
        output(answer),
    )
    rounds.clean("after clearing a lock folder")

    # A curator's note, saved as an edit of the result page.
    assert latest is not None
    latest["groups"][0]["curation"]["note"] = NOTE
    answer = rounds.maintenance(
        "edit",
        "--user",
        credentials["ADMIN_USER"],
        "--summary",
        "Smoke test of round.sh: a note",
        RESULT_PAGE,
        stdin=json.dumps(latest, ensure_ascii=False, indent="\t"),
    )
    noted = rounds.page(RESULT_PAGE)
    check(
        answer.returncode == 0 and noted is not None and NOTE in json.dumps(noted),
        "a curator's note is saved on the result",
        answer.stderr,
    )
    answer = rounds.run(rounds.by_hand)
    carried = rounds.page(RESULT_PAGE)
    check(
        answer.returncode == 0
        and "the import carried over the curators' work" in answer.stdout
        and noted is not None
        and carried is not None
        and carried["generated_at"] != noted["generated_at"]
        and NOTE in json.dumps(carried),
        "a round over a result that a curator worked on saves the new result, "
        "with the curator's note carried over",
        output(answer),
    )
    rounds.clean("after a round that carried a note over")
    answer = rounds.run(rounds.by_hand, "--force")
    replaced = rounds.page(RESULT_PAGE)
    check(
        answer.returncode == 0 and replaced is not None and NOTE not in json.dumps(replaced),
        "with --force, it starts again from the engine; the note stays in the page history",
        output(answer),
    )

    answer = rounds.run(rounds.from_wiki, "--wikithon", EMPTY)
    check(
        answer.returncode == 1
        and "Stopped at step 1 of 3 (export), which ended with exit code 1." in answer.stderr
        and "No page has" in answer.stderr
        and "Check the spelling of --wikithon" in answer.stderr,
        "a round for a Wikithon that no page names stops at the export, and says why",
        output(answer),
    )
    check(rounds.page(f"BenangMerah:{EMPTY}") is None, "and saves nothing")
    rounds.clean("after a round that stopped")


def check_without_smw(rounds: Rounds) -> None:
    answer = rounds.run(rounds.from_wiki, "--check")
    check(
        answer.returncode == 0 and "Everything a round needs is in place." in answer.stdout,
        "round.sh --check finds PHP, the wiki, the engine and the model",
        output(answer),
    )
    before = rounds.page(RESULT_PAGE)
    answer = rounds.run(rounds.from_wiki)
    check(
        answer.returncode == 1
        and '"SemanticMediaWiki" extension must be installed' in answer.stderr
        and "Stopped at step 1 of 3 (export)" in answer.stderr,
        "a round stops at the export, which needs Semantic MediaWiki, and says so",
        output(answer),
    )
    check(rounds.page(RESULT_PAGE) == before, "and saves nothing")
    rounds.clean("after a round that stopped")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--mw", required=True, type=Path, help="MediaWiki folder")
    parser.add_argument("--root", required=True, type=Path, help="Repository root")
    parser.add_argument("--work", required=True, type=Path, help="The work folder of the wiki")
    smw = parser.add_mutually_exclusive_group(required=True)
    smw.add_argument("--with-smw", dest="smw", action="store_true")
    smw.add_argument("--without-smw", dest="smw", action="store_false")
    args = parser.parse_args()
    credentials = dict(
        line.split("=", 1)
        for line in (args.work / "credentials.env").read_text().splitlines()
        if "=" in line
    )
    # Only the PHP notices that these rounds cause.
    error_log = args.work / "logs" / "error.log"
    start = error_log.stat().st_size if error_log.exists() else 0

    rounds = Rounds(args.mw, args.root, args.work)
    if args.smw:
        check_with_smw(rounds, credentials)
    else:
        check_without_smw(rounds)

    new = rounds.folder / "error.log"
    if error_log.exists():
        with error_log.open("rb") as handle:
            handle.seek(start)
            new.write_bytes(handle.read())
    ours = notices_from_extension(new)
    check(
        not ours,
        "these rounds made the extension raise no PHP warning or deprecation notice",
        "\n".join(ours[:3])[:600],
    )
    shutil.rmtree(rounds.folder)
    print(f"All {checks} checks of round.sh passed.")


if __name__ == "__main__":
    main()
