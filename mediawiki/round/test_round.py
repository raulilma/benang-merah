# SPDX-License-Identifier: GPL-2.0-or-later
"""Tests for round.sh that need no wiki.

PHP and the engine are replaced by small fake programs that write what the
real ones would, record how they were called, and fail when a test asks them
to. The development wiki's smoke test (mediawiki/dev/smoke_round.py) runs
round.sh against a real wiki.

Run with: python3 mediawiki/round/test_round.py
ROUND_SHELL picks the shell that runs round.sh (default: sh), so CI can run
the tests under dash and bash.
"""

from __future__ import annotations

import fcntl
import json
import os
import shlex
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROUND = Path(__file__).resolve().parent / "round.sh"
SHELL = shlex.split(os.environ.get("ROUND_SHELL", "sh"))

# The fake php: maintenance/run.php with the two scripts a round uses, and
# `php -r` for --check.
FAKE_PHP = r"""
import json, os, sys
args = sys.argv[1:]
if args[:1] == ["-r"]:
    print("8.3.0")
    sys.exit(0)
script, options = args[1], args[2:]
def option(name):
    return options[options.index(name) + 1] if name in options else None
call = {"tool": "php", "script": script, "args": options}
if script == "BenangMerah:exportResponses":
    output = option("--output")
    call["folder_mode"] = oct(os.stat(os.path.dirname(output)).st_mode & 0o777)
    code = int(os.environ.get("FAKE_EXPORT_EXIT", "0"))
    if code:
        print("The export failed on purpose.", file=sys.stderr)
    else:
        with open(output, "w") as handle:
            if not os.environ.get("FAKE_EXPORT_NOTHING"):
                handle.write('{"id": "A", "wikithon": "W", "text": {"id": "kata-kata"}}\n')
        question = option("--question-output")
        if question:
            with open(question, "w") as handle:
                json.dump({"id": option("--wikithon"), "question": {"id": "Pertanyaan?"}}, handle)
        print("Exported responses: 1 (%s)" % option("--wikithon"), file=sys.stderr)
elif script == "BenangMerah:importClusters":
    call["file_exists"] = os.path.isfile(options[-1])
    code = int(os.environ.get("FAKE_IMPORT_EXIT", "0"))
    if code:
        print("W has curator decisions. Run again with --force.", file=sys.stderr)
    elif "--dry-run" in options:
        print("Dry run: would update BenangMerah:W.")
    else:
        print("Updated BenangMerah:W (1 responses), revision 7.")
else:
    code = 9
with open(os.environ["FAKE_CALLS"], "a") as handle:
    handle.write(json.dumps(call) + "\n")
sys.exit(code)
"""

# The fake engine: --version, models (with --fetch) and group.
FAKE_ENGINE = r"""
import json, os, sys, time
args = sys.argv[1:]
cache = os.environ.get("BENANG_MERAH_CACHE", "")
model_file = os.path.join(cache, "e5-small", "model.onnx")
if args == ["--version"]:
    print("benang-merah 0.0.0")
    sys.exit(0)
call = {"tool": "engine", "args": args, "cache": cache,
        "offline": os.environ.get("BENANG_MERAH_OFFLINE")}
with open(os.environ["FAKE_CALLS"], "a") as handle:
    handle.write(json.dumps(call) + "\n")
if args[0] == "models":
    if "--fetch" in args:
        os.makedirs(os.path.dirname(model_file), exist_ok=True)
        open(model_file, "w").close()
    state = "downloaded" if os.path.exists(model_file) else "not downloaded"
    print("Model files in " + cache)
    print("  e5-small     135.0 MB  MIT        %s (default)" % state)
    print("  hash           0 MB  Apache-2.0 built in")
    sys.exit(0)
if args[0] == "group":
    time.sleep(float(os.environ.get("FAKE_GROUP_SLEEP", "0")))
    code = int(os.environ.get("FAKE_GROUP_EXIT", "0"))
    if code:
        print("benang-merah: error: it failed on purpose", file=sys.stderr)
        sys.exit(code)
    question = args[args.index("--wikithon") + 1]
    with open(args[args.index("-o") + 1], "w") as handle:
        json.dump({"wikithon": json.load(open(question))}, handle)
    print("benang-merah: 1 proposals: 0 in 0 groups (0 borderline), 1 unique, 0 flagged")
    sys.exit(0)
sys.exit(9)
"""


class RoundTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(prefix="round test ")
        self.root = Path(self.tmp.name)
        self.wiki = self.root / "wiki"
        (self.wiki / "maintenance").mkdir(parents=True)
        (self.wiki / "maintenance" / "run.php").write_text("<?php\n")
        self.work = self.root / "work"
        self.calls = self.root / "calls.jsonl"
        self.php = self.fake("php", FAKE_PHP)
        self.engine = self.fake("benang-merah", FAKE_ENGINE)
        self.config = self.root / "round.conf"
        self.settings: dict[str, str] = {
            "WIKI": str(self.wiki),
            "WIKITHON": "Wikithon:Contoh",
            "WORK": str(self.work),
            "PHP": str(self.php),
            "ENGINE": str(self.engine),
        }

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def fake(self, name: str, source: str) -> Path:
        path = self.root / "bin" / name
        path.parent.mkdir(exist_ok=True)
        path.write_text(f"#!{sys.executable}\n{source}")
        path.chmod(0o755)
        return path

    def write_settings(self, text: str | None = None) -> None:
        if text is None:
            text = "".join(f"{key}={value}\n" for key, value in self.settings.items())
        self.config.write_text(text)

    def env(self, **extra: str) -> dict[str, str]:
        env = {"PATH": os.environ["PATH"], "HOME": str(self.root), "FAKE_CALLS": str(self.calls)}
        env.update(extra)
        return env

    def round(self, *args: str, write: bool = True, **extra: str) -> subprocess.CompletedProcess:
        if write:
            self.write_settings()
        return subprocess.run(
            [*SHELL, str(ROUND), "--config", str(self.config), *args],
            env=self.env(**extra),
            capture_output=True,
            text=True,
            timeout=60,
        )

    def start(self, *args: str, **extra: str) -> subprocess.Popen:
        """A round in the background, once it holds the lock."""
        self.write_settings()
        process = subprocess.Popen(
            [*SHELL, str(ROUND), "--config", str(self.config), *args],
            env=self.env(**extra),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        deadline = time.monotonic() + 10
        lock = self.work / "round.lock"
        # The round writes its number in the lock once it holds it.
        while not (lock.is_file() and lock.read_text().strip()):
            if time.monotonic() > deadline or process.poll() is not None:
                process.kill()
                self.fail("the round did not take the lock")
            time.sleep(0.05)
        return process

    def held(self) -> bool:
        """Whether something holds the lock now. Only once no round runs, as
        it takes the lock for a moment when it is free."""
        lock = self.work / "round.lock"
        if not lock.is_file():
            return False
        with lock.open() as handle:
            try:
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                return True
            fcntl.flock(handle, fcntl.LOCK_UN)
        return False

    def recorded(self) -> list[dict]:
        if not self.calls.exists():
            return []
        return [json.loads(line) for line in self.calls.read_text().splitlines()]

    def steps(self) -> list[str]:
        return [
            call.get("script", call["tool"] + " " + call["args"][0]) for call in self.recorded()
        ]

    def log(self) -> str:
        return (self.work / "round.log").read_text()

    def assert_clean(self) -> None:
        """No lock held, and no file that held proposals' words."""
        self.assertFalse(self.held(), "the lock is released")
        self.assertFalse((self.work / "round").exists(), "the round's files are deleted")

    # A whole round.

    def test_runs_export_group_and_import_in_order(self) -> None:
        result = self.round()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            self.steps(),
            ["BenangMerah:exportResponses", "engine group", "BenangMerah:importClusters"],
        )
        export, group, save = self.recorded()
        run = str(self.work / "round")
        self.assertEqual(
            export["args"],
            [
                "--wikithon",
                "Wikithon:Contoh",
                "--output",
                f"{run}/responses.jsonl",
                "--question-output",
                f"{run}/wikithon.json",
            ],
        )
        self.assertEqual(export["folder_mode"], "0o700", "only this user can read the files")
        self.assertEqual(
            group["args"],
            [
                "group",
                f"{run}/responses.jsonl",
                "--wikithon",
                f"{run}/wikithon.json",
                "--model",
                "e5-small",
                "-o",
                f"{run}/clusters.json",
            ],
        )
        self.assertEqual(save["args"], [f"{run}/clusters.json"])
        self.assertTrue(save["file_exists"])
        self.assertIn(
            "Done. The result is on the wiki, on the page BenangMerah:Wikithon:Contoh.",
            result.stdout,
        )
        self.assert_clean()
        # The lock file stays, holding only the number of the last round.
        self.assertEqual(sorted(p.name for p in self.work.iterdir()), ["round.lock", "round.log"])
        self.assertTrue((self.work / "round.lock").read_text().strip().isdigit())
        self.assertEqual(self.work.stat().st_mode & 0o777, 0o700)
        for name in ("round.lock", "round.log"):
            self.assertEqual((self.work / name).stat().st_mode & 0o777, 0o600, name)

    def test_log_says_what_each_step_did(self) -> None:
        self.round()
        log = self.log()
        for line in (
            "Round for Wikithon:Contoh started",
            "Step 1 of 3: exporting the proposals of Wikithon:Contoh, and its question, "
            "from the wiki.",
            "    Exported responses: 1 (Wikithon:Contoh)",
            "Step 2 of 3: grouping them with the engine.",
            "    benang-merah: 1 proposals",
            "Step 3 of 3: saving the result on the wiki.",
            "    Updated BenangMerah:W (1 responses), revision 7.",
            "Done. The result is on the wiki",
            "The files of this round, which held proposals' words, are deleted.",
        ):
            self.assertIn(line, log)
        self.assertRegex(log.splitlines()[0], r"^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d  Round for ")
        self.assertNotIn("kata-kata", log, "the log holds no proposal's words")

    def test_a_question_written_by_hand_wins(self) -> None:
        question = self.root / "wikithon.json"
        question.write_text('{"id": "Wikithon:Contoh", "question": {"jv": "Pitakon?"}}')
        self.settings["QUESTION"] = str(question)
        result = self.round()
        self.assertEqual(result.returncode, 0, result.stderr)
        export, group, _ = self.recorded()
        self.assertNotIn("--question-output", export["args"])
        self.assertEqual(group["args"][group["args"].index("--wikithon") + 1], str(question))
        self.assertIn(f"The question comes from {question}, written by hand.", result.stdout)
        self.assertEqual(
            question.read_text(), '{"id": "Wikithon:Contoh", "question": {"jv": "Pitakon?"}}'
        )

    def test_optional_settings_and_options_reach_the_steps(self) -> None:
        dictionary = self.root / "dictionary.tsv"
        needs_care = self.root / "needs care.txt"
        dictionary.write_text("headword\tlang\tgloss_id\n")
        needs_care.write_text("# none\n")
        self.settings.update(
            DICTIONARY=str(dictionary),
            NEEDS_CARE=str(needs_care),
            SAVE_AS="Curator bot",
            MODEL="minilm",
        )
        result = self.round("--force", "--wikithon", "Wikithon:Lain")
        self.assertEqual(result.returncode, 0, result.stderr)
        export, group, save = self.recorded()
        self.assertEqual(export["args"][:2], ["--wikithon", "Wikithon:Lain"])
        self.assertEqual(group["args"][group["args"].index("--model") + 1], "minilm")
        self.assertEqual(
            group["args"][-4:], ["--dictionary", str(dictionary), "--needs-care", str(needs_care)]
        )
        self.assertEqual(save["args"][:3], ["--user", "Curator bot", "--force"])

    def test_dry_run_saves_nothing(self) -> None:
        result = self.round("--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("--dry-run", self.recorded()[2]["args"])
        self.assertIn(
            "Step 3 of 3: checking the result, without saving it (dry run).", result.stdout
        )
        self.assertIn("Done. This was a dry run, so nothing was saved on the wiki.", result.stdout)

    def test_quiet_prints_nothing_when_all_goes_well(self) -> None:
        result = self.round("--quiet")
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "", ""))
        self.assertIn("Done.", self.log())

    # Network and model.

    def test_offline_and_the_model_folder(self) -> None:
        self.round()
        group = self.recorded()[1]
        self.assertEqual(
            group["cache"], str(self.work / "models"), "the model is in the work folder"
        )
        self.assertIsNone(group["offline"])
        self.settings.update(OFFLINE="yes", MODELS=str(self.root / "models"))
        self.calls.unlink()
        self.round()
        group = self.recorded()[1]
        self.assertEqual((group["cache"], group["offline"]), (str(self.root / "models"), "1"))

    def test_fetch_model(self) -> None:
        self.settings["OFFLINE"] = "yes"
        result = self.round("--fetch-model")
        self.assertEqual(result.returncode, 0, result.stderr)
        (call,) = self.recorded()
        self.assertEqual(call["args"], ["models", "--fetch", "e5-small"])
        self.assertEqual(call["cache"], str(self.work / "models"))
        self.assertIsNone(call["offline"], "fetching is the one time the network is used")
        self.assertTrue((self.work / "models" / "e5-small" / "model.onnx").exists())

    def test_missing_model_stops_the_grouping_with_a_way_out(self) -> None:
        result = self.round(FAKE_GROUP_EXIT="3")
        self.assertEqual(result.returncode, 1)
        self.assertIn(
            "Stopped at step 2 of 3 (grouping), which ended with exit code 3.", result.stderr
        )
        self.assertIn("--fetch-model", result.stderr)

    # Failures.

    def test_each_failing_step_stops_the_round(self) -> None:
        for failing, extra, done in (
            ("1 of 3 (export)", {"FAKE_EXPORT_EXIT": "1"}, ["BenangMerah:exportResponses"]),
            (
                "2 of 3 (grouping)",
                {"FAKE_GROUP_EXIT": "2"},
                ["BenangMerah:exportResponses", "engine group"],
            ),
            (
                "3 of 3 (saving)",
                {"FAKE_IMPORT_EXIT": "1"},
                ["BenangMerah:exportResponses", "engine group", "BenangMerah:importClusters"],
            ),
        ):
            with self.subTest(failing):
                self.calls.unlink(missing_ok=True)
                result = self.round(**extra)
                self.assertEqual(result.returncode, 1)
                self.assertEqual(self.steps(), done, "no step runs after the one that failed")
                self.assertIn(
                    f"Stopped at step {failing}, which ended with exit code", result.stderr
                )
                self.assertIn("shows what it showed before.", result.stderr)
                self.assertIn(f"Stopped at step {failing}", self.log())
                self.assert_clean()
        self.assertIn("    W has curator decisions. Run again with --force.", result.stderr)
        self.assertIn("    W has curator decisions. Run again with --force.", self.log())

    def test_no_proposal_to_group_stops_after_the_export(self) -> None:
        result = self.round(FAKE_EXPORT_NOTHING="1")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(self.steps(), ["BenangMerah:exportResponses"])
        self.assertIn(
            "Stopped after step 1 of 3 (export): there is no proposal of Wikithon:Contoh to group.",
            result.stderr,
        )
        self.assert_clean()

    def test_an_interrupted_round_cleans_up(self) -> None:
        process = self.start(FAKE_GROUP_SLEEP="2")
        process.send_signal(signal.SIGTERM)
        _, stderr = process.communicate(timeout=30)
        self.assertEqual(process.returncode, 1)
        self.assertIn("The round was stopped (TERM) before it ended.", stderr)
        self.assertNotIn("BenangMerah:importClusters", self.steps())
        self.assert_clean()

    # Only one round at a time.

    def test_a_second_round_does_not_start(self) -> None:
        first = self.start(FAKE_GROUP_SLEEP="2")
        second = subprocess.run(
            [*SHELL, str(ROUND), "--config", str(self.config)],
            env=self.env(),
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(second.returncode, 3)
        self.assertIn(f"Another round is still running (process {first.pid})", second.stderr)
        first.communicate(timeout=30)
        self.assertEqual(first.returncode, 0)
        self.assertEqual(
            self.steps().count("BenangMerah:exportResponses"), 1, "only the first round ran"
        )
        self.assert_clean()

    def test_a_lock_held_by_another_process_is_respected(self) -> None:
        self.work.mkdir(parents=True)
        lock = self.work / "round.lock"
        with lock.open("w") as handle:
            handle.write(f"{os.getpid()}\n")
            handle.flush()
            fcntl.flock(handle, fcntl.LOCK_EX)
            result = self.round()
            check = self.round("--check")
        self.assertEqual(result.returncode, 3)
        self.assertIn(f"Another round is still running (process {os.getpid()})", result.stderr)
        self.assertIn(f"A round is running now (process {os.getpid()}).", check.stdout)
        self.assertEqual(self.steps(), ["engine models"], "only the check ran, and no step")

    def test_a_lock_file_left_behind_keeps_no_round_out(self) -> None:
        """A round that was killed, or a server that went down, leaves the lock
        file but not the lock, so the next round runs."""
        self.work.mkdir(parents=True)
        (self.work / "round.lock").write_text("99999999\n")
        result = self.round()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("lock", result.stdout + result.stderr)
        self.assert_clean()

    def test_the_lock_folder_of_an_earlier_version_is_cleared(self) -> None:
        gone = subprocess.Popen(["true"])
        gone.wait()
        lock = self.work / "round.lock"
        lock.mkdir(parents=True)
        (lock / "pid").write_text(f"{gone.pid}\n")
        result = self.round()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(
            f"A round that stopped without cleaning up (process {gone.pid}) left its lock behind; "
            "it was removed.",
            result.stdout,
        )
        self.assert_clean()
        lock.unlink()
        lock.mkdir()
        (lock / "pid").write_text(f"{os.getpid()}\n")
        result = self.round()
        self.assertEqual(result.returncode, 3)
        self.assertIn(f"Another round is still running (process {os.getpid()})", result.stderr)

    # A time limit for each step.

    def test_a_step_that_runs_too_long_is_stopped(self) -> None:
        self.settings["TIME_LIMIT"] = "1s"
        began = time.monotonic()
        result = self.round(FAKE_GROUP_SLEEP="30")
        self.assertLess(time.monotonic() - began, 20)
        self.assertEqual(result.returncode, 1)
        self.assertIn(
            "Stopped at step 2 of 3 (grouping): it ran longer than the time limit of 1s, so it "
            "was stopped. Nothing was saved on the wiki: it shows what it showed before. If this "
            "step needs longer on this server, raise TIME_LIMIT in",
            result.stderr,
        )
        self.assertNotIn("BenangMerah:importClusters", self.steps())
        self.assert_clean()

    def test_files_of_a_killed_round_are_deleted(self) -> None:
        (self.work / "round").mkdir(parents=True)
        (self.work / "round" / "responses.jsonl").write_text("words\n")
        result = self.round(FAKE_EXPORT_EXIT="1")
        self.assertEqual(result.returncode, 1)
        self.assert_clean()

    # The log.

    def test_log_keeps_its_last_1000_lines(self) -> None:
        self.work.mkdir()
        (self.work / "round.log").write_text("".join(f"old line {n}\n" for n in range(1500)))
        self.round()
        lines = self.log().splitlines()
        self.assertEqual(len(lines), 1000)
        self.assertIn("deleted", lines[-1])

    # Settings and checks.

    def test_settings_file(self) -> None:
        text = (
            "# A note\r\n"
            f'  WIKI = "{self.wiki}"\r\n'
            f"WIKITHON='Wikithon:Contoh'\r\n"
            f"WORK={self.work}\r\n"
            f"PHP={self.php}\r\n"
            "\r\n"
            f"ENGINE={self.engine}"
        )
        self.write_settings(text)
        result = self.round(write=False)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_the_example_settings_file_works(self) -> None:
        lines = []
        for line in (ROUND.parent / "round.conf.example").read_text().splitlines():
            name = line.partition("=")[0]
            if name in self.settings and name != "WIKITHON":
                line = f"{name}={self.settings[name]}"
            lines.append(line)
        # The example leaves PHP out, for php on the PATH; use the fake one.
        lines.append(f"PHP={self.php}")
        self.write_settings("\n".join(lines) + "\n")
        self.settings["OFFLINE"] = "yes"
        result = self.round("--fetch-model", write=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        result = self.round("--check", write=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Wikithon: Wikithon:Sampah_Upacara", result.stdout)
        self.assertIn("Network: never used (OFFLINE=yes)", result.stdout)

    def test_bad_settings(self) -> None:
        for text, message in (
            (None, "Settings: cannot read the settings file"),
            ("WIKI\n", "Settings: line 1 of"),
            ("WIKKI=/x\n", "sets WIKKI, which round.sh does not know"),
            ("WIKITHON=W\nWORK=/w\n", "Settings: WIKI is not set in"),
            ("WIKI=/w\nWIKITHON=W\nWORK=work\n", "WORK is work, but it must be a full path"),
            (
                "WIKI=/w\nWIKITHON=W\nWORK=/w\nOFFLINE=maybe\n",
                "OFFLINE is maybe, but it must be yes or no",
            ),
            *(
                (
                    f"WIKI=/w\nWIKITHON=W\nWORK=/w\nTIME_LIMIT={limit}\n",
                    f"TIME_LIMIT is {limit}, but it must be a time above 0 in seconds, "
                    "minutes or hours",
                )
                for limit in ("soon", "0m", "1d", "1.5h", "h", "9999999")
            ),
        ):
            with self.subTest(message):
                self.config.unlink(missing_ok=True)
                if text is not None:
                    self.write_settings(text)
                result = self.round(write=False)
                self.assertEqual(result.returncode, 2)
                self.assertIn(message, result.stderr)
                self.assertEqual(self.recorded(), [])

    def test_missing_programs_are_named_before_anything_runs(self) -> None:
        self.settings.update(
            WIKI=str(self.root / "not a wiki"),
            PHP=str(self.root / "no php"),
            ENGINE=str(self.root / "no engine"),
            QUESTION=str(self.root / "no question.json"),
        )
        result = self.round()
        self.assertEqual(result.returncode, 2)
        for message in (
            "There is no maintenance/run.php in",
            "PHP is not found as",
            "The engine is not found at",
            "QUESTION is",
        ):
            self.assertIn(message, result.stderr)
        self.assertEqual(self.recorded(), [])
        self.assertFalse((self.work / "round.lock").exists())

    def test_check(self) -> None:
        result = self.round("--check")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("PHP: " + str(self.php) + ", version 8.3.0", result.stdout)
        self.assertIn("Model: e5-small, not downloaded yet.", result.stdout)
        self.assertIn("Time limit: 1h for each step (TIME_LIMIT)", result.stdout)
        self.assertIn("Everything a round needs is in place.", result.stdout)
        self.assertEqual(self.steps(), ["engine models"], "a check runs no step")
        self.settings["OFFLINE"] = "yes"
        result = self.round("--check")
        self.assertEqual(result.returncode, 2)
        self.assertIn("is not downloaded in", result.stderr)
        self.round("--fetch-model")
        result = self.round("--check")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Model: e5-small, downloaded in", result.stdout)
        self.assertIn("Network: never used (OFFLINE=yes)", result.stdout)

    def test_unknown_option(self) -> None:
        result = self.round("--forse")
        self.assertEqual(result.returncode, 2)
        self.assertIn("unknown option --forse", result.stderr)


if __name__ == "__main__":
    unittest.main()
