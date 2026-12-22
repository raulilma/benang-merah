"""In the engine's folder uv installs for the Python that `.python-version`
names, so a plain `uv sync`, as the quick starts write it, never takes a Python
the engine cannot run on. These tests keep that pin installable: the engine
workflow tests it, and every package the engine runs with has a wheel for it
on Linux servers, Macs with Apple silicon and Windows."""

from __future__ import annotations

import re
import tomllib
from typing import Any

import pytest
from conftest import REPO
from packaging.markers import Marker
from packaging.specifiers import SpecifierSet

ENGINE = REPO / "engine"
PIN = (ENGINE / ".python-version").read_text(encoding="utf-8").strip()
TAG = "cp" + PIN.replace(".", "")

PLATFORMS = {
    "Linux x86_64": ("linux", "Linux", "x86_64", "posix", r"manylinux\w*_x86_64"),
    "Linux arm64": ("linux", "Linux", "aarch64", "posix", r"manylinux\w*_aarch64"),
    "macOS arm64": ("darwin", "Darwin", "arm64", "posix", r"macosx_\w*_(arm64|universal2)"),
    "Windows x86_64": ("win32", "Windows", "AMD64", "nt", r"win_amd64"),
}


def test_the_pin_is_a_python_the_engine_supports_and_its_workflow_tests():
    assert re.fullmatch(r"3\.\d+", PIN)
    project = tomllib.loads((ENGINE / "pyproject.toml").read_text(encoding="utf-8"))
    assert PIN + ".0" in SpecifierSet(project["project"]["requires-python"])
    workflow = (REPO / ".github" / "workflows" / "engine.yml").read_text(encoding="utf-8")
    matrix = re.search(r"python: \[(.*)\]", workflow)
    assert matrix and f'"{PIN}"' in matrix.group(1)


def _fits(wheel: str, platform: str) -> bool:
    """Whether a wheel installs on the pinned CPython and this platform."""
    python, abi, place = wheel.removesuffix(".whl").split("-")[-3:]
    places = place.split(".")
    if place != "any" and not any(re.fullmatch(platform, p) for p in places):
        return False
    if abi == "none":
        return any(p in ("py3", TAG) for p in python.split("."))
    if abi == "abi3":
        return any(p.startswith("cp3") and int(p[3:]) <= int(TAG[3:]) for p in python.split("."))
    return TAG in abi.split(".")


@pytest.mark.parametrize("name", PLATFORMS)
def test_every_package_the_engine_runs_with_has_a_wheel_for_the_pin(name):
    sys_platform, system, machine, os_name, platform = PLATFORMS[name]
    env = {
        "python_version": PIN,
        "python_full_version": PIN + ".0",
        "implementation_name": "cpython",
        "platform_python_implementation": "CPython",
        "sys_platform": sys_platform,
        "platform_system": system,
        "platform_machine": machine,
        "os_name": os_name,
        "extra": "",
    }
    lock = tomllib.loads((ENGINE / "uv.lock").read_text(encoding="utf-8"))
    packages: dict[tuple[str, str], dict[str, Any]] = {
        (p["name"], p.get("version", "")): p for p in lock["package"]
    }
    by_name: dict[str, list[dict[str, Any]]] = {}
    for package in lock["package"]:
        by_name.setdefault(package["name"], []).append(package)

    seen: set[tuple[str, str]] = set()
    todo = [by_name["benang-merah"][0]]
    missing = []
    while todo:
        package = todo.pop()
        key = (package["name"], package.get("version", ""))
        if key in seen:
            continue
        seen.add(key)
        wheels = [w["url"].rsplit("/", 1)[1] for w in package.get("wheels", [])]
        if package["name"] != "benang-merah" and not any(_fits(w, platform) for w in wheels):
            missing.append(f"{key[0]} {key[1]}")
        for dependency in package.get("dependencies", []):
            if "marker" in dependency and not Marker(dependency["marker"]).evaluate(env):
                continue
            if "version" in dependency:
                todo.append(packages[(dependency["name"], dependency["version"])])
            else:
                todo.append(by_name[dependency["name"]][0])
    assert len(seen) > 5
    assert not missing, f"no wheel for Python {PIN} on {name}: {', '.join(missing)}"
