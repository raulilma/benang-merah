"""The evaluation keeps ONNX Runtime's telemetry off, like the engine (#87)."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path


def test_the_runtime_writes_nothing_to_the_home_folder(tmp_path: Path) -> None:
    home = tmp_path / "home"
    home.mkdir()
    env = {key: value for key, value in os.environ.items() if key != "ORT_DISABLE_TELEMETRY"}
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "import os, benang_merah_eval, onnxruntime; print(os.environ['ORT_DISABLE_TELEMETRY'])",
        ],
        env={**env, "HOME": str(home)},
        capture_output=True,
        text=True,
        check=True,
        timeout=120,
    )
    assert result.stdout.strip() == "1"
    assert [path.relative_to(home).as_posix() for path in home.rglob("*")] == []
