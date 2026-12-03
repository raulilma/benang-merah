"""Describe the machine and software a result was measured with."""

from __future__ import annotations

import os
import platform
import subprocess
import sys
from datetime import UTC, datetime
from importlib import metadata
from typing import Any

from benang_merah_eval.paths import EVAL_ROOT


def _cpu_name() -> str:
    if sys.platform == "darwin":
        out = subprocess.run(
            ["sysctl", "-n", "machdep.cpu.brand_string"],
            capture_output=True,
            text=True,
            check=False,
        )
        if out.stdout.strip():
            return out.stdout.strip()
    try:
        with open("/proc/cpuinfo", encoding="utf-8") as handle:
            for line in handle:
                if line.startswith("model name"):
                    return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return platform.processor() or platform.machine()


def _memory_bytes() -> int | None:
    if sys.platform == "darwin":
        out = subprocess.run(
            ["sysctl", "-n", "hw.memsize"], capture_output=True, text=True, check=False
        )
        return int(out.stdout) if out.stdout.strip().isdigit() else None
    try:
        return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
    except (ValueError, OSError):
        return None


def _version(package: str) -> str | None:
    try:
        return metadata.version(package)
    except metadata.PackageNotFoundError:
        return None


def _translated() -> bool:
    """True when this Python runs under Rosetta 2 (x86_64 code on an Apple CPU)."""
    if sys.platform != "darwin":
        return False
    out = subprocess.run(
        ["sysctl", "-n", "sysctl.proc_translated"], capture_output=True, text=True, check=False
    )
    return out.stdout.strip() == "1"


def _git_commit() -> str | None:
    out = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=EVAL_ROOT, capture_output=True, text=True, check=False
    )
    return out.stdout.strip() or None


def _code_changed() -> bool | None:
    """True when tracked files of the engine or the evaluation differ from the commit.

    Results are left out: each step rewrites its own file, and that must not
    make the steps after it look as if they ran on changed code.
    """
    out = subprocess.run(
        [
            "git",
            "status",
            "--porcelain",
            "--untracked-files=no",
            "--",
            "engine",
            "eval",
            ":(exclude)eval/results",
        ],
        cwd=EVAL_ROOT.parent,
        capture_output=True,
        text=True,
        check=False,
    )
    return bool(out.stdout.strip()) if out.returncode == 0 else None


def describe() -> dict[str, Any]:
    return {
        "measured_at": datetime.now(UTC).replace(microsecond=0).isoformat(),
        "repository_commit": _git_commit(),
        "code_changed_since_commit": _code_changed(),
        "machine": {
            "cpu": _cpu_name(),
            "logical_cpus": os.cpu_count(),
            "memory_bytes": _memory_bytes(),
            "system": f"{platform.system()} {platform.release()}",
            "python_architecture": platform.machine(),
            "rosetta": _translated(),
        },
        "software": {
            "python": platform.python_version(),
            **{
                name: _version(name)
                for name in ("benang-merah", "numpy", "onnxruntime", "tokenizers")
            },
        },
    }
