"""Download model files once, resumably, and verify them before use.

Files live in a cache folder laid out as ``<cache>/<owner>--<repo>/<revision>/<path>``.
A download is written to ``<file>.part`` first. If it is interrupted, the next
attempt asks the server only for the missing bytes. When the size is complete
the SHA-256 is checked against the registry, and only then is the file moved
into place. A file that is already in place is trusted after a size check;
pass ``verify=True`` to hash it again.

Nothing is downloaded at import time. Set ``BENANG_MERAH_OFFLINE=1`` (or
``HF_HUB_OFFLINE=1``) to forbid network access, and ``HF_ENDPOINT`` to use a
Hugging Face mirror.
"""

from __future__ import annotations

import contextlib
import hashlib
import http.client
import logging
import os
import shutil
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Iterator
from pathlib import Path

from .models import ModelSpec, RemoteFile

log = logging.getLogger(__name__)

CACHE_ENV = "BENANG_MERAH_CACHE"
OFFLINE_ENVS = ("BENANG_MERAH_OFFLINE", "HF_HUB_OFFLINE")
DEFAULT_ENDPOINT = "https://huggingface.co"
CHUNK = 1 << 20


class DownloadError(RuntimeError):
    """A model file could not be downloaded or did not match its checksum."""


class OfflineError(DownloadError):
    """A model file is missing and network access is turned off."""


def default_cache_dir() -> Path:
    """Folder for model files: ``$BENANG_MERAH_CACHE``, else the platform cache folder."""
    env = os.environ.get(CACHE_ENV)
    if env:
        return Path(env).expanduser()
    if sys.platform == "darwin":
        base = Path.home() / "Library" / "Caches"
    elif sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
    else:
        base = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache")
    return base / "benang-merah" / "models"


def resolve_cache_dir(cache_dir: str | os.PathLike[str] | None) -> Path:
    return Path(cache_dir).expanduser() if cache_dir is not None else default_cache_dir()


def local_path(file: RemoteFile, cache_dir: str | os.PathLike[str] | None = None) -> Path:
    """Where ``file`` is stored in the cache, whether or not it is there yet."""
    root = resolve_cache_dir(cache_dir)
    return root / file.repo.replace("/", "--") / file.revision / file.path


def file_url(file: RemoteFile) -> str:
    endpoint = os.environ.get("HF_ENDPOINT", DEFAULT_ENDPOINT).rstrip("/")
    return f"{endpoint}/{file.repo}/resolve/{file.revision}/{file.path}"


def is_offline() -> bool:
    return any(
        os.environ.get(name, "").strip().lower() in {"1", "true", "yes", "on"}
        for name in OFFLINE_ENVS
    )


def sha256_of(path: Path) -> str:
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


@contextlib.contextmanager
def _locked(path: Path) -> Iterator[None]:
    """Hold an exclusive lock next to ``path`` so two processes never write one file."""
    try:
        import fcntl
    except ImportError:  # Windows: no advisory locks, one process at a time is assumed.
        yield
        return
    lock = path.with_name(path.name + ".lock")
    with lock.open("w") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)


def _transfer(url: str, part: Path, size: int, timeout: float) -> None:
    """Append the missing bytes of ``url`` to ``part`` until it holds ``size`` bytes."""
    have = part.stat().st_size if part.exists() else 0
    if have > size:
        part.unlink()
        have = 0
    if have == size:
        return
    headers = {"Range": f"bytes={have}-"} if have else {}
    request = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(request, timeout=timeout) as response:
        mode = "ab"
        if have and response.status == 206:
            expected = f"bytes {have}-"
            if not response.headers.get("Content-Range", "").startswith(expected):
                raise DownloadError(f"{url}: server resumed at the wrong offset")
        elif have:
            log.info("server ignored the resume request, starting %s again", part.name)
            mode = "wb"
        with part.open(mode) as out:
            while chunk := response.read(CHUNK):
                out.write(chunk)
    got = part.stat().st_size
    if got > size:
        part.unlink()
        raise DownloadError(f"{url}: server sent {got} bytes, expected {size}")
    if got < size:  # the connection closed early; the caller retries from here
        raise ConnectionError(f"connection closed after {got} of {size} bytes")


def fetch(
    file: RemoteFile,
    cache_dir: str | os.PathLike[str] | None = None,
    *,
    verify: bool = False,
    retries: int = 4,
    timeout: float = 60.0,
) -> Path:
    """Return the local path of ``file``, downloading and verifying it if needed."""
    dest = local_path(file, cache_dir)
    if dest.exists() and dest.stat().st_size == file.size:
        if verify and sha256_of(dest) != file.sha256:
            raise DownloadError(f"{dest} does not match its SHA-256; delete it and try again")
        return dest
    if is_offline():
        raise OfflineError(
            f"{file.repo}/{file.path} is not in {resolve_cache_dir(cache_dir)} "
            "and network access is turned off"
        )
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".part")
    url = file_url(file)
    with _locked(dest):
        if dest.exists() and dest.stat().st_size == file.size:
            return dest
        log.info("downloading %s/%s (%.1f MB)", file.repo, file.path, file.size / 1e6)
        for attempt in range(1, retries + 1):
            try:
                _transfer(url, part, file.size, timeout)
                break
            except urllib.error.HTTPError as error:
                if error.code == 416:  # the partial file is unusable, start again
                    part.unlink(missing_ok=True)
                if attempt == retries or error.code in {401, 403, 404}:
                    raise DownloadError(f"{url}: HTTP {error.code}") from error
            except (OSError, http.client.HTTPException) as error:
                if attempt == retries:
                    raise DownloadError(f"{url}: {error}") from error
            log.info("download interrupted, resuming (attempt %d of %d)", attempt + 1, retries)
            time.sleep(min(2**attempt, 30))
        digest = sha256_of(part)
        if digest != file.sha256:
            part.unlink()
            raise DownloadError(f"{url}: SHA-256 {digest} does not match {file.sha256}")
        os.replace(part, dest)
    log.info("verified %s", dest)
    return dest


def ensure_model(
    spec: ModelSpec, cache_dir: str | os.PathLike[str] | None = None, *, verify: bool = False
) -> dict[str, Path]:
    """Download whatever ``spec`` still needs and return its files by role."""
    paths: dict[str, Path] = {}
    for role in ("onnx", "tokenizer", "dense"):
        file = getattr(spec, role)
        if file is not None:
            paths[role] = fetch(file, cache_dir, verify=verify)
    return paths


def is_cached(spec: ModelSpec, cache_dir: str | os.PathLike[str] | None = None) -> bool:
    """True when every file of ``spec`` is in the cache with the right size."""
    for file in spec.files:
        path = local_path(file, cache_dir)
        if not path.exists() or path.stat().st_size != file.size:
            return False
    return True


def remove_model(spec: ModelSpec, cache_dir: str | os.PathLike[str] | None = None) -> int:
    """Delete the cached files of ``spec`` and return the bytes freed.

    Folders of the pinned revisions are removed whole, so partial downloads and
    lock files go too. Files of other models are never touched.
    """
    root = resolve_cache_dir(cache_dir)
    freed = 0
    folders = {root / f.repo.replace("/", "--") / f.revision for f in spec.files}
    for folder in sorted(folders):
        if not folder.is_dir():
            continue
        freed += sum(p.stat().st_size for p in folder.rglob("*") if p.is_file())
        shutil.rmtree(folder)
        with contextlib.suppress(OSError):
            folder.parent.rmdir()  # only succeeds when no other revision is left
    return freed
