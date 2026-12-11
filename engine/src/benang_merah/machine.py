"""Which machine made a result: the CPU's name and the vector instructions it offers.

The 8-bit models round a little differently on different CPUs, so a result
records where it was made (see the engine README, "Results on other CPUs").
"""

from __future__ import annotations

import platform
import subprocess
import sys
from pathlib import Path

_CPUINFO = Path("/proc/cpuinfo")
_X86_FEATURES = (
    "avx",
    "avx2",
    "fma",
    "f16c",
    "avx512f",
    "avx512bw",
    "avx512vl",
    "avx512_vnni",
    "avx512_bf16",
    "avx512_fp16",
    "avx_vnni",
    "amx_tile",
    "amx_int8",
    "amx_bf16",
)
"""x86 instructions that decide which kernels ONNX Runtime picks for 8-bit models."""
_ARM_FEATURES = ("asimd", "asimddp", "i8mm", "bf16", "sve", "sve2")
"""The same for 64-bit Arm, as Linux names them."""
_MAC_FEATURES = {"FEAT_DotProd": "asimddp", "FEAT_I8MM": "i8mm", "FEAT_BF16": "bf16"}


def _sysctl(name: str) -> str:
    try:
        found = subprocess.run(["sysctl", "-n", name], capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return ""
    return found.stdout.strip() if found.returncode == 0 else ""


def _cpuinfo() -> list[str]:
    try:
        return _CPUINFO.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return []


def cpu_name() -> str:
    """The CPU's model name, for example ``Apple M3 Pro`` or ``AMD EPYC 7763 64-Core Processor``."""
    if sys.platform == "darwin":
        name = _sysctl("machdep.cpu.brand_string")
        if name:
            return name
    for line in _cpuinfo():
        if line.startswith(("model name", "Model name")):
            return line.split(":", 1)[1].strip()
    return platform.processor() or platform.machine() or "unknown"


def cpu_features() -> list[str]:
    """The vector instructions, among those that matter to 8-bit kernels, that this CPU offers."""
    if sys.platform == "darwin":
        offered = {name for name in _MAC_FEATURES if _sysctl(f"hw.optional.arm.{name}") == "1"}
        return sorted(_MAC_FEATURES[name] for name in offered)
    for line in _cpuinfo():
        if line.startswith(("flags", "Features")):
            offered = set(line.split(":", 1)[1].split())
            known = _X86_FEATURES if line.startswith("flags") else _ARM_FEATURES
            return [feature for feature in known if feature in offered]
    return []
