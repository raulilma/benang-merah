"""ONNX Runtime's telemetry stays off (principle 4: there is no telemetry, #87).

The runtime starts its telemetry when it is imported and, on macOS, writes a
device id and a queue of events into the home folder. These tests import the
engine and then the runtime in a fresh process whose home folder is empty, and
check that it stays empty. Where the runtime writes nothing either way they
pass trivially; the run on macOS is the one that tells.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

READ_SWITCH = "import os, benang_merah; print(os.environ['ORT_DISABLE_TELEMETRY'])"


def _run(code: str, **env: str) -> str:
    base = {key: value for key, value in os.environ.items() if key != "ORT_DISABLE_TELEMETRY"}
    result = subprocess.run(
        [sys.executable, "-c", code],
        env={**base, **env},
        capture_output=True,
        text=True,
        check=True,
        timeout=120,
    )
    return result.stdout.strip()


def test_importing_the_engine_turns_the_runtime_telemetry_off() -> None:
    assert _run(READ_SWITCH) == "1"


def test_a_value_set_before_the_import_is_kept() -> None:
    assert _run(READ_SWITCH, ORT_DISABLE_TELEMETRY="0") == "0"


def test_the_runtime_writes_nothing_to_the_home_folder(tmp_path: Path) -> None:
    home = tmp_path / "home"
    home.mkdir()
    _run("import benang_merah, onnxruntime", HOME=str(home))
    assert [path.relative_to(home).as_posix() for path in home.rglob("*")] == []
