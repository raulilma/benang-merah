"""Download model files once, resumably, and verify them before use.

Files live in a cache folder laid out as ``<cache>/<owner>--<repo>/<revision>/<path>``.
A download is written to ``<file>.part`` first. If it is interrupted, the next
attempt asks the server only for the missing bytes. When the size is complete
the SHA-256 is checked against the registry, and only then is the file moved
into place. A file that is already in place, for example copied from another
machine, is hashed once; ``<file>.verified`` then remembers its size and
modification time, so it is hashed again only when it changes. Pass
``verify=True`` to hash it anyway. A damaged file is downloaded again, or
named in the error when network access is turned off.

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
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Iterator
from pathlib import Path

from .models import MODELS, ModelSpec, RemoteFile

log = logging.getLogger(__name__)

CACHE_ENV = "BENANG_MERAH_CACHE"
OFFLINE_ENVS = ("BENANG_MERAH_OFFLINE", "HF_HUB_OFFLINE")
DEFAULT_ENDPOINT = "https://huggingface.co"
CHUNK = 1 << 20
_SIDE_FILES = (".part", ".lock", ".verified")
_NOFOLLOW = getattr(os, "O_NOFOLLOW", 0)
"""The side files are opened without following a symbolic link, so that a
link planted in a shared cache folder cannot make a download write elsewhere."""
"""What a download leaves next to a file: the partial download, the lock and the hash note."""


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


def _stamp(dest: Path, file: RemoteFile) -> str:
    stat = dest.stat()
    return f"{file.sha256} {stat.st_size} {stat.st_mtime_ns}\n"


def _seen_intact(dest: Path, file: RemoteFile) -> bool:
    """True when ``dest`` was hashed before and has not changed since."""
    try:
        recorded = dest.with_name(dest.name + ".verified").read_text(encoding="utf-8")
        return recorded == _stamp(dest, file)
    except OSError:
        return False


def _link_in_the_way(path: Path) -> DownloadError:
    return DownloadError(
        f"{path} is a symbolic link, which the engine does not follow; remove it and try again"
    )


def _open_side(path: Path, flags: int) -> int:
    """A descriptor for the side file ``path``, created when missing. A
    symbolic link there is refused, not followed."""
    try:
        return os.open(path, flags | os.O_CREAT | _NOFOLLOW, 0o644)
    except OSError:
        if path.is_symlink():
            raise _link_in_the_way(path) from None
        raise


def _remember_intact(dest: Path, file: RemoteFile) -> None:
    note = dest.with_name(dest.name + ".verified")
    # A read-only cache, or a link in the way: hash the file again next time.
    with (
        contextlib.suppress(OSError, DownloadError),
        os.fdopen(_open_side(note, os.O_WRONLY | os.O_TRUNC), "w", encoding="utf-8") as out,
    ):
        out.write(_stamp(dest, file))


def _complete(dest: Path, file: RemoteFile) -> bool:
    return dest.is_file() and dest.stat().st_size == file.size


@contextlib.contextmanager
def _locked(path: Path) -> Iterator[None]:
    """Hold an exclusive lock next to ``path`` so two processes never write one file."""
    try:
        import fcntl
    except ImportError:  # Windows: no advisory locks, one process at a time is assumed.
        yield
        return
    lock = path.with_name(path.name + ".lock")
    with os.fdopen(_open_side(lock, os.O_WRONLY), "w") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)


def _transfer(url: str, part: Path, size: int, timeout: float) -> None:
    """Append the missing bytes of ``url`` to ``part`` until it holds ``size`` bytes."""
    if part.is_symlink():
        raise _link_in_the_way(part)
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
        flags = os.O_WRONLY | (os.O_APPEND if mode == "ab" else os.O_TRUNC)
        with os.fdopen(_open_side(part, flags), mode) as out:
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
    model: str | None = None,
) -> Path:
    """Return the local path of ``file``, downloading and verifying it if needed.

    ``model`` names the model in messages, so they can say what to run.
    """
    root = resolve_cache_dir(cache_dir)
    if root.exists() and not root.is_dir():
        raise DownloadError(
            f"{root} is a file, not a folder; give a folder for model files with "
            f"--cache-dir or {CACHE_ENV}"
        )
    dest = local_path(file, cache_dir)
    name = model or "MODEL"
    fix = (
        f"run `benang-merah models --fetch {name}` where there is internet, then copy "
        f"the folder {root} to this machine"
    )
    if _complete(dest, file):
        if not verify and _seen_intact(dest, file):
            return dest
        if sha256_of(dest) == file.sha256:
            _remember_intact(dest, file)
            return dest
        if is_offline():
            raise OfflineError(
                f"{dest} is damaged (its SHA-256 does not match) and network access is "
                f"turned off; copy the model folder again, or {fix}"
            )
        log.warning("%s is damaged (its SHA-256 does not match); downloading it again", dest)
    elif is_offline():
        if dest.exists():
            have = dest.stat().st_size
            raise OfflineError(
                f"{dest} is incomplete ({have:,} of {file.size:,} bytes, perhaps from an "
                f"interrupted copy) and network access is turned off; copy it again, or {fix}"
            )
        raise OfflineError(
            f"the {name} model is not downloaded ({dest} is missing) and network access "
            f"is turned off; {fix}"
        )
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".part")
    url = file_url(file)
    again = (
        "check the internet connection and try again, or work offline: "
        f"run `benang-merah models --fetch {name}` on another machine and copy the "
        f"folder {root} here"
    )
    with _locked(dest):
        if _complete(dest, file) and _seen_intact(dest, file):
            return dest  # another process downloaded it meanwhile
        log.info("downloading %s/%s (%.1f MB)", file.repo, file.path, file.size / 1e6)
        for attempt in range(1, retries + 1):
            try:
                _transfer(url, part, file.size, timeout)
                break
            except urllib.error.HTTPError as error:
                if error.code == 416:  # the partial file is unusable, start again
                    part.unlink(missing_ok=True)
                if attempt == retries or error.code in {401, 403, 404}:
                    raise DownloadError(
                        f"could not download {url}: HTTP {error.code}; {again}"
                    ) from error
            except (OSError, http.client.HTTPException) as error:
                if attempt == retries:
                    reason = getattr(error, "reason", None) or error
                    raise DownloadError(f"could not download {url}: {reason}; {again}") from error
            log.info("download interrupted, resuming (attempt %d of %d)", attempt + 1, retries)
            time.sleep(min(2**attempt, 30))
        digest = sha256_of(part)
        if digest != file.sha256:
            part.unlink()
            raise DownloadError(
                f"{url}: SHA-256 {digest} does not match {file.sha256}; try again, or "
                "use another HF_ENDPOINT"
            )
        os.replace(part, dest)
        _remember_intact(dest, file)
    log.info("verified %s", dest)
    return dest


def ensure_model(
    spec: ModelSpec, cache_dir: str | os.PathLike[str] | None = None, *, verify: bool = False
) -> dict[str, Path]:
    """Download whatever ``spec`` still needs and return its files by role."""
    paths: dict[str, Path] = {}
    for role in ("onnx", "onnx_data", "tokenizer", "dense"):
        file = getattr(spec, role)
        if file is not None:
            paths[role] = fetch(file, cache_dir, verify=verify, model=spec.name)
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

    Each file goes with its partial download, lock and ``.verified`` note, and
    folders left empty go too. A file that another registry model in the cache
    also uses, such as the tokenizer that ``e5-small`` shares with its other
    exports, is kept for that model. Files of other models are never touched.
    """
    root = resolve_cache_dir(cache_dir)
    kept = {
        local_path(file, cache_dir)
        for other in MODELS.values()
        if other.name != spec.name and other.files and is_cached(other, cache_dir)
        for file in other.files
    }
    freed = 0
    folders: set[Path] = set()
    for file in spec.files:
        path = local_path(file, cache_dir)
        if path in kept:
            continue
        for found in (path, *(path.with_name(path.name + end) for end in _SIDE_FILES)):
            if found.is_file():
                freed += found.stat().st_size
                found.unlink()
        folders.add(path.parent)
    for folder in sorted(folders, key=lambda f: len(f.parts), reverse=True):
        while folder != root and folder.is_relative_to(root):
            try:
                folder.rmdir()  # only succeeds when nothing else is left in it
            except OSError:
                break
            folder = folder.parent
    return freed
