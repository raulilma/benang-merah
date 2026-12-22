"""Command line: ``benang-merah group``, ``benang-merah report`` and ``benang-merah models``.

Problems end the run with one plain line on standard error; ``--debug`` adds
the traceback. Exit codes: 0 when all went well, 2 for a problem with the
input, the output path or a setting (and for anything unexpected), 3 when
the model files are missing, damaged or cannot be downloaded, and 1 when the
program reading standard output stopped early, as ``head`` does.
"""

from __future__ import annotations

import argparse
import codecs
import contextlib
import json
import logging
import math
import os
import secrets
import sys
import traceback
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, TextIO

from . import __version__
from .dictionary import load_dictionary
from .download import DownloadError, ensure_model, is_cached, remove_model, resolve_cache_dir
from .embed import DEFAULT_BATCH_SIZE, load_embedder
from .flags import FlagRules
from .models import DEFAULT_MODEL, MODELS, get_model
from .report import render, without_text
from .responses import InputError, check_responses, load_responses, load_wikithon, read_json
from .screen import load_word_list

log = logging.getLogger("benang_merah")


def _number(value: str, problem: str) -> float:
    text = value.strip()
    try:
        number = float(text)
    except ValueError:
        if text.count(",") == 1 and text.replace(",", "", 1).isdigit():
            raise argparse.ArgumentTypeError(
                f"write decimals with a dot: {text.replace(',', '.')}"
            ) from None
        raise argparse.ArgumentTypeError(problem) from None
    if not math.isfinite(number):
        raise argparse.ArgumentTypeError(problem)
    return number


def _threshold(value: str) -> float | str:
    if value == "auto":
        return value
    number = _number(value, "use auto or a cosine similarity such as 0.85")
    if number <= 0:
        raise argparse.ArgumentTypeError(
            "at 0 or below, unrelated proposals would share a group; use auto or a number "
            "above 0 and at most 1, such as 0.85"
        )
    if number > 1:
        raise argparse.ArgumentTypeError(
            "a cosine similarity is at most 1; use auto or a number above 0 and at most 1, "
            "such as 0.85"
        )
    return number


def _similarity(value: str) -> float:
    number = _number(value, "use a number above 0 and at most 1, such as 0.9")
    if not 0 < number <= 1:
        raise argparse.ArgumentTypeError(
            "use a number above 0 and at most 1, such as 0.9 (1 means word for word the same)"
        )
    return number


def _positive(value: str) -> int:
    try:
        number = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError("use a whole number of 1 or more") from None
    if number < 1:
        raise argparse.ArgumentTypeError("use a whole number of 1 or more")
    return number


def _timestamp(value: str) -> datetime:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise argparse.ArgumentTypeError(
            "use an RFC 3339 time such as 2026-12-03T15:00:00Z"
        ) from None
    if parsed.tzinfo is None:
        raise argparse.ArgumentTypeError("give a time zone, for example Z for UTC")
    return parsed


def _encoding(value: str) -> str:
    try:
        name = codecs.lookup(value).name
        plain = "\n{a".encode(name) == b"\n{a"
    except LookupError:
        raise argparse.ArgumentTypeError(
            "unknown encoding; use utf-8, or cp1252 for files from older Windows programs"
        ) from None
    if not plain:
        raise argparse.ArgumentTypeError(
            "use an encoding that keeps plain letters as single bytes, such as cp1252; "
            "UTF-16 files are read without --encoding when they start with a byte order mark"
        )
    return name


def _output(value: str) -> Path:
    if not value.strip():
        raise argparse.ArgumentTypeError("give a file name, such as clusters.json")
    return Path(value)


def _generated_at(args: argparse.Namespace) -> datetime | None:
    # Checked even with --generated-at: NumPy also reads this variable, and fails on it.
    epoch = os.environ.get("SOURCE_DATE_EPOCH", "").strip()
    try:
        from_env = datetime.fromtimestamp(int(epoch), UTC) if epoch else None
    except (ValueError, OverflowError, OSError):
        raise InputError(
            f"SOURCE_DATE_EPOCH is {epoch!r}; it must be a whole number of seconds "
            "since 1970, such as 1764774000, or not set"
        ) from None
    if args.generated_at is not None:
        return args.generated_at  # type: ignore[no-any-return]
    return from_env


def _temporary(output: Path) -> Path:
    """A name next to ``output`` that no other run uses."""
    return output.with_name(f"{output.name}.{os.getpid()}-{secrets.token_hex(4)}.tmp")


def _create(path: Path) -> TextIO:
    """A new file at ``path`` that only its owner can read and write, whatever
    the umask: a result holds proposals' words and the titles of their pages.
    Fails when anything is at ``path`` already, a link too."""
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    return os.fdopen(descriptor, "w", encoding="utf-8")


def _check_output(output: Path | None) -> None:
    """Stop before any slow work when ``output`` cannot be written."""
    if output is None:
        return
    if output.is_dir():
        raise InputError(
            f"{output} is a folder; give a file name for -o, such as {output / 'clusters.json'}"
        )
    folder = output.parent
    blocker = next((p for p in (folder, *folder.parents) if p.exists() and not p.is_dir()), None)
    if blocker is not None:
        raise InputError(f"cannot write {output}: {blocker} is a file, not a folder")
    try:
        folder.mkdir(parents=True, exist_ok=True)
        probe = _temporary(output)
        _create(probe).close()
        probe.unlink()
    except PermissionError:
        raise InputError(
            f"cannot write in {folder}: permission denied; choose another place for -o"
        ) from None
    except OSError as error:
        raise InputError(f"cannot write in {folder}: {error.strerror or error}") from None


def _write(text: str, output: Path | None) -> None:
    """Write ``text`` to ``output`` whole or not at all, or to standard output."""
    if output is None:
        sys.stdout.write(text)
        sys.stdout.flush()
        return
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = _temporary(output)
    created = False
    try:
        with _create(temporary) as handle:
            created = True
            handle.write(text)
        os.replace(temporary, output)
    except BaseException:
        if created:
            temporary.unlink(missing_ok=True)
        raise


def _dumps(doc: dict[str, Any]) -> str:
    try:
        return json.dumps(doc, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    except ValueError:
        raise ValueError(
            "the result holds a value that is not a number (NaN or infinity), so it was not "
            "written; this is a bug, please report it with the output of --debug"
        ) from None


def cmd_group(args: argparse.Namespace) -> int:
    if args.dictionary_signal and args.dictionary is None:
        raise InputError("--dictionary-signal needs --dictionary")
    wikithon = load_wikithon(args.wikithon, args.encoding)
    responses = load_responses(args.responses, args.encoding)
    dictionary = load_dictionary(args.dictionary, args.encoding) if args.dictionary else None
    check_responses(responses, wikithon, args.responses)
    generated_at = _generated_at(args)
    _check_output(args.output)
    from .pipeline import Options, build_document  # SciPy: slow to import, so only now

    rules = FlagRules(
        min_words=args.min_words, duplicate_similarity=args.duplicate_similarity
    ).with_placeholders(args.placeholder)
    if args.needs_care:
        rules = rules.with_needs_care(load_word_list(args.needs_care, args.encoding))
    options = Options(
        threshold=args.threshold,
        centre=args.centre,
        rules=rules,
        dictionary=dictionary,
        dictionary_signal=args.dictionary_signal,
        batch_size=args.batch_size,
    )
    embedder = load_embedder(args.model, args.cache_dir, threads=args.threads)
    doc = build_document(responses, wikithon, embedder, options, generated_at=generated_at)
    _write(_dumps(doc), args.output)
    used = doc["generator"]["settings"]["threshold"]
    if isinstance(args.threshold, float) and used["value"] > args.threshold:
        log.warning(
            "threshold %s is below the floor of %s, %s: proposals that far apart are no "
            "closer than unrelated sentences, so they were grouped at %s",
            args.threshold,
            args.model,
            used["floor"],
            used["value"],
        )
    summary = doc["summary"]
    borderline = sum(1 for g in doc["groups"] if any(g["borderline"].values()))
    empty = without_text(doc)
    log.info(
        "%d proposals: %d in %d groups (%d borderline), %d unique%s, %d flagged (threshold %s)",
        summary["responses_total"],
        summary["responses_grouped"],
        len(doc["groups"]),
        borderline,
        summary["responses_unique"],
        f", {empty} with no text" if empty else "",
        summary["responses_flagged"],
        doc["generator"]["settings"]["threshold"].get("value"),
    )
    unchecked = summary.get("responses_unchecked_for_duplicates")
    if unchecked:
        log.warning(
            "the duplicate check stopped at its limit on work: %d proposals were not compared "
            "with every earlier one, so some duplicates among them may not be flagged",
            unchecked,
        )
    found = doc["chance"]
    if found.get("unrelated") is True:
        log.info(
            "these proposals look no more alike than chance (%d pairs at the floor, about %.0f "
            "by chance): read the groups as weak hints",
            found["at_or_above_floor"],
            found["by_chance"],
        )
    return 0


def cmd_report(args: argparse.Namespace) -> int:
    doc = read_json(args.clusters, args.encoding)
    needed = ("generated_at", "generator", "wikithon", "summary", "groups", "unique", "flags")
    missing = [key for key in needed if key not in doc] if isinstance(doc, dict) else list(needed)
    if missing:
        raise InputError(f"{args.clusters}: not a clusters document, missing {', '.join(missing)}")
    _check_output(args.output)
    _write(render(doc, args.lang), args.output)
    return 0


def cmd_models(args: argparse.Namespace) -> int:
    if args.fetch:
        ensure_model(get_model(args.fetch), args.cache_dir, verify=True)
    if args.remove:
        freed = remove_model(get_model(args.remove), args.cache_dir)
        log.info("removed %s, freed %.1f MB", args.remove, freed / 1e6)
    print(f"Model files in {resolve_cache_dir(args.cache_dir)}")
    width = max(len(name) for name in MODELS) + 2
    for name, spec in MODELS.items():
        default = " (default)" if name == DEFAULT_MODEL else ""
        if spec.backend == "hash":
            state = "built in"
        else:
            state = "downloaded" if is_cached(spec, args.cache_dir) else "not downloaded"
        size = f"{spec.download_size / 1e6:7.1f} MB" if spec.download_size else "      0 MB"
        print(f"  {name:<{width}}{size}  {spec.licence:<11}{state}{default}")
    return 0


def _add_encoding(command: argparse.ArgumentParser) -> None:
    command.add_argument(
        "--encoding",
        type=_encoding,
        default="utf-8",
        help="encoding of files without a byte order mark (default: utf-8), for example "
        "cp1252 for files from older Windows programs",
    )


def parser() -> argparse.ArgumentParser:
    # --debug works before or after the command name.
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument(
        "--debug",
        action="store_true",
        default=argparse.SUPPRESS,
        help="when something goes wrong, also print the traceback",
    )
    top = argparse.ArgumentParser(
        prog="benang-merah",
        description="Suggest groups among a Wikithon's policy proposals, across languages, on CPU.",
        parents=[common],
    )
    top.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    top.add_argument("-q", "--quiet", action="store_true", help="only print errors")
    commands = top.add_subparsers(dest="command", required=True)

    g = commands.add_parser(
        "group", parents=[common], help="group responses.jsonl into clusters.json"
    )
    g.add_argument(
        "responses", type=Path, help="responses.jsonl for one Wikithon, one proposal per line"
    )
    g.add_argument("--wikithon", type=Path, required=True, help="JSON file with the question")
    g.add_argument(
        "-o", "--output", type=_output, help="where to write clusters.json (default: stdout)"
    )
    g.add_argument("--model", default=DEFAULT_MODEL, choices=sorted(MODELS), help="embedding model")
    g.add_argument(
        "--threshold", type=_threshold, default="auto", help="auto, or a cosine similarity"
    )
    g.add_argument(
        "--centre",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="centre vectors on each language's mean (default: on)",
    )
    g.add_argument("--dictionary", type=Path, help="word list TSV (headword, lang, gloss_id)")
    g.add_argument(
        "--dictionary-signal",
        action="store_true",
        help="also embed the dictionary rendering of local language proposals",
    )
    g.add_argument("--threads", type=_positive, help="ONNX Runtime threads (default: automatic)")
    g.add_argument(
        "--batch-size",
        type=_positive,
        default=DEFAULT_BATCH_SIZE,
        help="texts per model call (default: 1, each text on its own). Larger batches can be "
        "faster, but every text in a batch is padded to the longest one, so one long text "
        "slows its whole batch, and each vector depends slightly on its batch mates",
    )
    g.add_argument("--cache-dir", type=Path, help="model folder (default: $BENANG_MERAH_CACHE)")
    g.add_argument("--min-words", type=_positive, default=FlagRules.min_words)
    g.add_argument(
        "--duplicate-similarity",
        type=_similarity,
        default=FlagRules.duplicate_similarity,
        help="word sequence similarity, above 0 and at most 1, from which a proposal is a "
        "duplicate (default: 0.9)",
    )
    g.add_argument(
        "--placeholder", action="append", default=[], metavar="TEXT", help="extra filler text"
    )
    g.add_argument(
        "--needs-care",
        action="append",
        default=[],
        type=Path,
        metavar="FILE",
        help="the community's word list for the needs_care flag, one word or phrase per line; "
        "it replaces the starting list that ships with the engine (repeat to combine lists)",
    )
    g.add_argument(
        "--generated-at",
        type=_timestamp,
        help="fixed time for generated_at (default: now, or $SOURCE_DATE_EPOCH)",
    )
    _add_encoding(g)
    g.set_defaults(run=cmd_group)

    r = commands.add_parser(
        "report", parents=[common], help="print a Markdown report of clusters.json"
    )
    r.add_argument("clusters", type=Path)
    r.add_argument("--lang", choices=("id", "en"), default="id", help="report language")
    r.add_argument("-o", "--output", type=_output, help="where to write it (default: stdout)")
    _add_encoding(r)
    r.set_defaults(run=cmd_report)

    m = commands.add_parser(
        "models", parents=[common], help="list embedding models, fetch or remove one"
    )
    m.add_argument("--fetch", choices=sorted(n for n, s in MODELS.items() if s.backend == "onnx"))
    m.add_argument("--remove", choices=sorted(n for n, s in MODELS.items() if s.backend == "onnx"))
    m.add_argument("--cache-dir", type=Path)
    m.set_defaults(run=cmd_models)
    return top


class _Format(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        level = {logging.WARNING: "warning: ", logging.ERROR: "error: "}.get(record.levelno, "")
        return f"benang-merah: {level}{record.getMessage()}"


def _describe(error: Exception) -> str:
    """One plain line about ``error``."""
    if isinstance(error, InputError | DownloadError):
        return str(error)
    if isinstance(error, OSError) and error.strerror:
        where = f"{error.filename}: " if error.filename else ""
        return f"{where}{error.strerror}"
    if isinstance(error, RecursionError):
        return "the input is nested too deeply to read"
    if isinstance(error, ValueError):
        return f"{error}. Run again with --debug for details"
    return (
        f"unexpected {type(error).__name__}: {error}. Run again with --debug to see where it "
        "happened, and please report it"
    )


def _utf8_stdout() -> None:
    """Write standard output in UTF-8 on every platform, as files are.

    Before Python 3.15, Python on Windows writes a redirected standard output,
    as in ``benang-merah report clusters.json > report.md``, in the system's
    code page: other characters come out wrong, and one the code page lacks,
    such as a letter of Balinese script, stops the run. Line endings stay as
    the platform writes them, as in a file written with ``-o``."""
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if reconfigure is not None:
        reconfigure(encoding="utf-8")


def main(argv: Sequence[str] | None = None) -> int:
    _utf8_stdout()
    args = parser().parse_args(argv)
    debug = getattr(args, "debug", False)
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(_Format())
    logging.basicConfig(level=logging.WARNING if args.quiet else logging.INFO, handlers=[handler])
    try:
        return int(args.run(args))
    except BrokenPipeError:
        # The program reading our output stopped early, as `| head` does: no traceback,
        # and nothing more for Python to flush into the closed pipe at exit.
        with contextlib.suppress(OSError, ValueError):
            os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        return 1
    except KeyboardInterrupt:
        log.error("stopped before the end")
        return 130
    except Exception as error:
        if debug:
            traceback.print_exc()
        log.error("%s", _describe(error))
        return 3 if isinstance(error, DownloadError) else 2


if __name__ == "__main__":
    sys.exit(main())
