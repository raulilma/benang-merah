#!/usr/bin/env python3
"""Build the files of a release into the folder given.

- benang_merah-VERSION-py3-none-any.whl: the engine, built with uv.
- BenangMerah-VERSION.tar.gz: the MediaWiki extension as committed, every
  file under BenangMerah/, as a wiki's extensions/ folder expects.
- SHA256SUMS: the checksums of both.

The release workflow runs it from the tag. It runs the same way on a laptop
with uv and git, to check what a release would hold. The tarball is built so
that the same commit always gives the same bytes: files in git's order, dated
at the commit, owned by nobody, and a gzip header without a date.

Usage: python3 tools/build_release.py OUT_DIR
"""

from __future__ import annotations

import gzip
import hashlib
import io
import subprocess
import sys
import tarfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_versions import ROOT, versions  # noqa: E402
from check_versions import main as check_versions  # noqa: E402

EXTENSION = "mediawiki/BenangMerah"


def git(*args: str) -> bytes:
    return subprocess.run(["git", "-C", str(ROOT), *args], check=True, capture_output=True).stdout


def pack_extension(out: Path, version: str) -> Path:
    """The extension's folder at HEAD, moved under BenangMerah/."""
    committed = int(git("log", "-1", "--format=%ct").decode().strip())
    source = tarfile.open(fileobj=io.BytesIO(git("archive", "--format=tar", "HEAD", EXTENSION)))
    target = out / f"BenangMerah-{version}.tar.gz"
    with open(target, "wb") as raw, gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as zipped:
        with tarfile.open(fileobj=zipped, mode="w", format=tarfile.PAX_FORMAT) as tar:
            for member in source.getmembers():
                if member.type == tarfile.XGLTYPE or not member.name.startswith(EXTENSION):
                    continue
                member.name = "BenangMerah" + member.name[len(EXTENSION):]
                member.mtime = committed
                member.uid = member.gid = 0
                member.uname = member.gname = ""
                member.pax_headers = {}
                data = source.extractfile(member) if member.isfile() else None
                tar.addfile(member, data)
    return target


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print(__doc__.strip().splitlines()[-1], file=sys.stderr)
        return 2
    if check_versions([]) != 0:
        return 1
    version = next(iter(versions().values()))
    assert version is not None
    out = Path(argv[0]).resolve()
    out.mkdir(parents=True, exist_ok=True)
    subprocess.run(["uv", "build", "--quiet", "--wheel", "--out-dir", str(out), str(ROOT / "engine")], check=True)
    wheel = out / f"benang_merah-{version}-py3-none-any.whl"
    if not wheel.is_file():
        print(f"uv build made no {wheel.name}", file=sys.stderr)
        return 1
    tarball = pack_extension(out, version)
    sums = "".join(f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}\n" for path in (tarball, wheel))
    (out / "SHA256SUMS").write_text(sums, encoding="utf-8")
    print(sums, end="")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
