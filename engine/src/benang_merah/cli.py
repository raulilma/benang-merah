"""Command line: ``benang-merah group``, ``benang-merah report`` and ``benang-merah models``."""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path

from . import __version__
from .dictionary import load_dictionary
from .download import DownloadError, ensure_model, is_cached, remove_model, resolve_cache_dir
from .embed import DEFAULT_BATCH_SIZE, load_embedder
from .flags import FlagRules
from .models import DEFAULT_MODEL, MODELS, get_model
from .pipeline import Options, build_document
from .report import render
from .responses import InputError, load_responses, load_wikithon
from .screen import load_word_list

log = logging.getLogger("benang_merah")


def _threshold(value: str) -> float | str:
    if value == "auto":
        return value
    try:
        number = float(value)
    except ValueError:
        raise argparse.ArgumentTypeError("use auto or a cosine similarity such as 0.85") from None
    if not -1.0 <= number <= 1.0:
        raise argparse.ArgumentTypeError("a cosine similarity is between -1 and 1")
    return number


def _positive(value: str) -> int:
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("must be at least 1")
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


def _generated_at(args: argparse.Namespace) -> datetime | None:
    if args.generated_at is not None:
        return args.generated_at  # type: ignore[no-any-return]
    epoch = os.environ.get("SOURCE_DATE_EPOCH")
    return datetime.fromtimestamp(int(epoch), UTC) if epoch else None


def _write(text: str, output: Path | None) -> None:
    if output is None:
        sys.stdout.write(text)
        return
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_name(output.name + ".tmp")
    temporary.write_text(text, encoding="utf-8")
    os.replace(temporary, output)


def cmd_group(args: argparse.Namespace) -> int:
    responses = load_responses(args.responses)
    wikithon = load_wikithon(args.wikithon)
    rules = FlagRules(
        min_words=args.min_words, duplicate_similarity=args.duplicate_similarity
    ).with_placeholders(args.placeholder)
    if args.needs_care:
        rules = rules.with_needs_care(load_word_list(args.needs_care))
    options = Options(
        threshold=args.threshold,
        centre=args.centre,
        rules=rules,
        dictionary=load_dictionary(args.dictionary) if args.dictionary else None,
        dictionary_signal=args.dictionary_signal,
        batch_size=args.batch_size,
    )
    if args.dictionary_signal and options.dictionary is None:
        raise InputError("--dictionary-signal needs --dictionary")
    embedder = load_embedder(args.model, args.cache_dir, threads=args.threads)
    doc = build_document(responses, wikithon, embedder, options, generated_at=_generated_at(args))
    _write(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", args.output)
    summary = doc["summary"]
    log.info(
        "%d proposals: %d in %d groups, %d unique, %d flagged (threshold %s)",
        summary["responses_total"],
        summary["responses_grouped"],
        len(doc["groups"]),
        summary["responses_unique"],
        summary["responses_flagged"],
        doc["generator"]["settings"]["threshold"].get("value"),
    )
    return 0


def cmd_report(args: argparse.Namespace) -> int:
    try:
        doc = json.loads(Path(args.clusters).read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise InputError(f"{args.clusters}: not valid JSON ({error.msg})") from None
    needed = ("generated_at", "generator", "wikithon", "summary", "groups", "unique", "flags")
    missing = [key for key in needed if key not in doc] if isinstance(doc, dict) else list(needed)
    if missing:
        raise InputError(f"{args.clusters}: not a clusters document, missing {', '.join(missing)}")
    _write(render(doc, args.lang), args.output)
    return 0


def cmd_models(args: argparse.Namespace) -> int:
    if args.fetch:
        ensure_model(get_model(args.fetch), args.cache_dir, verify=True)
    if args.remove:
        freed = remove_model(get_model(args.remove), args.cache_dir)
        log.info("removed %s, freed %.1f MB", args.remove, freed / 1e6)
    print(f"Model files in {resolve_cache_dir(args.cache_dir)}")
    for name, spec in MODELS.items():
        default = " (default)" if name == DEFAULT_MODEL else ""
        if spec.backend == "hash":
            state = "built in"
        else:
            state = "downloaded" if is_cached(spec, args.cache_dir) else "not downloaded"
        size = f"{spec.download_size / 1e6:7.1f} MB" if spec.download_size else "      0 MB"
        print(f"  {name:<11}{size}  {spec.licence:<11}{state}{default}")
    return 0


def parser() -> argparse.ArgumentParser:
    top = argparse.ArgumentParser(
        prog="benang-merah",
        description="Group the policy proposals of a Wikithon by idea across languages, on CPU.",
    )
    top.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    top.add_argument("-q", "--quiet", action="store_true", help="only print errors")
    commands = top.add_subparsers(dest="command", required=True)

    g = commands.add_parser("group", help="group responses.jsonl into clusters.json")
    g.add_argument(
        "responses", type=Path, help="responses.jsonl for one Wikithon, one proposal per line"
    )
    g.add_argument("--wikithon", type=Path, required=True, help="JSON file with the question")
    g.add_argument(
        "-o", "--output", type=Path, help="where to write clusters.json (default: stdout)"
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
        help="texts per model call (default: 1, each text on its own); larger batches are "
        "faster but make each vector depend slightly on its batch mates",
    )
    g.add_argument("--cache-dir", type=Path, help="model folder (default: $BENANG_MERAH_CACHE)")
    g.add_argument("--min-words", type=_positive, default=FlagRules.min_words)
    g.add_argument("--duplicate-similarity", type=float, default=FlagRules.duplicate_similarity)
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
    g.set_defaults(run=cmd_group)

    r = commands.add_parser("report", help="print a Markdown report of clusters.json")
    r.add_argument("clusters", type=Path)
    r.add_argument("--lang", choices=("id", "en"), default="id", help="report language")
    r.add_argument("-o", "--output", type=Path, help="where to write it (default: stdout)")
    r.set_defaults(run=cmd_report)

    m = commands.add_parser("models", help="list embedding models, fetch or remove one")
    m.add_argument("--fetch", choices=sorted(n for n, s in MODELS.items() if s.backend == "onnx"))
    m.add_argument("--remove", choices=sorted(n for n, s in MODELS.items() if s.backend == "onnx"))
    m.add_argument("--cache-dir", type=Path)
    m.set_defaults(run=cmd_models)
    return top


def main(argv: Sequence[str] | None = None) -> int:
    args = parser().parse_args(argv)
    logging.basicConfig(
        level=logging.WARNING if args.quiet else logging.INFO,
        format="benang-merah: %(message)s",
        stream=sys.stderr,
    )
    try:
        return int(args.run(args))
    except (InputError, FileNotFoundError, IsADirectoryError) as error:
        log.error("error: %s", error)
        return 2
    except DownloadError as error:
        log.error("error: %s", error)
        return 3


if __name__ == "__main__":
    sys.exit(main())
