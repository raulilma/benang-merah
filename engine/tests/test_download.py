"""Downloads against a local HTTP server: resume, checksum, offline mode, cleanup."""

from __future__ import annotations

import hashlib
import os
import threading
from collections.abc import Iterator
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from benang_merah import download
from benang_merah.download import (
    DownloadError,
    OfflineError,
    default_cache_dir,
    ensure_model,
    fetch,
    is_cached,
    local_path,
    remove_model,
)
from benang_merah.models import ModelSpec, RemoteFile

PAYLOAD = bytes(range(256)) * 400  # 102,400 bytes
SHA = hashlib.sha256(PAYLOAD).hexdigest()
REVISION = "0123456789abcdef0123456789abcdef01234567"


class Server:
    """Serves PAYLOAD for any path, honouring Range unless told otherwise."""

    def __init__(self) -> None:
        self.ranges: list[str | None] = []
        self.honour_range = True
        self.cut_after: int | None = None  # bytes to send before dropping the connection
        self.status: int | None = None
        state = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                header = self.headers.get("Range")
                state.ranges.append(header)
                if state.status:
                    self.send_error(state.status)
                    return
                start = 0
                if header and state.honour_range:
                    start = int(header.removeprefix("bytes=").split("-")[0])
                body = PAYLOAD[start:]
                self.send_response(206 if start else 200)
                if start:
                    self.send_header("Content-Range", f"bytes {start}-{len(PAYLOAD) - 1}/*")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                if state.cut_after is not None:
                    self.wfile.write(body[: state.cut_after])
                    state.cut_after = None
                    self.close_connection = True
                    return
                self.wfile.write(body)

            def log_message(self, *args: object) -> None:
                pass

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.httpd.server_address[1]}"
        threading.Thread(target=self.httpd.serve_forever, args=(0.05,), daemon=True).start()


@pytest.fixture
def server(monkeypatch) -> Iterator[Server]:
    srv = Server()
    monkeypatch.setenv("HF_ENDPOINT", srv.url)
    monkeypatch.delenv("BENANG_MERAH_OFFLINE", raising=False)
    monkeypatch.delenv("HF_HUB_OFFLINE", raising=False)
    monkeypatch.setattr(download.time, "sleep", lambda seconds: None)
    yield srv
    srv.httpd.shutdown()
    srv.httpd.server_close()


def remote(sha: str = SHA, path: str = "onnx/model_quantized.onnx") -> RemoteFile:
    return RemoteFile("Example/model", REVISION, path, len(PAYLOAD), sha)


def test_download_verifies_and_places_the_file(server, tmp_path):
    path = fetch(remote(), tmp_path)
    assert path == tmp_path / "Example--model" / REVISION / "onnx" / "model_quantized.onnx"
    assert path.read_bytes() == PAYLOAD
    assert not path.with_name(path.name + ".part").exists()
    assert server.ranges == [None]
    assert fetch(remote(), tmp_path) == path  # already there: no second request
    assert len(server.ranges) == 1


def test_interrupted_download_resumes_where_it_stopped(server, tmp_path):
    part = local_path(remote(), tmp_path).with_name("model_quantized.onnx.part")
    part.parent.mkdir(parents=True)
    part.write_bytes(PAYLOAD[:40000])
    fetch(remote(), tmp_path)
    assert server.ranges == ["bytes=40000-"]
    assert local_path(remote(), tmp_path).read_bytes() == PAYLOAD


def test_dropped_connection_is_retried_and_resumed(server, tmp_path):
    server.cut_after = 30000
    fetch(remote(), tmp_path)
    assert server.ranges[0] is None
    assert server.ranges[-1] == "bytes=30000-"
    assert local_path(remote(), tmp_path).read_bytes() == PAYLOAD


def test_server_that_ignores_range_restarts_cleanly(server, tmp_path):
    server.honour_range = False
    part = local_path(remote(), tmp_path).with_name("model_quantized.onnx.part")
    part.parent.mkdir(parents=True)
    part.write_bytes(b"x" * 1000)
    fetch(remote(), tmp_path)
    assert local_path(remote(), tmp_path).read_bytes() == PAYLOAD


def test_checksum_mismatch_is_refused(server, tmp_path):
    with pytest.raises(DownloadError, match="SHA-256"):
        fetch(remote(sha="0" * 64), tmp_path)
    dest = local_path(remote(), tmp_path)
    assert not dest.exists()
    assert not dest.with_name(dest.name + ".part").exists()


def test_missing_file_is_not_retried(server, tmp_path):
    server.status = 404
    with pytest.raises(DownloadError, match="HTTP 404"):
        fetch(remote(), tmp_path)
    assert len(server.ranges) == 1


def test_a_copied_file_is_hashed_once(server, tmp_path, monkeypatch):
    path = local_path(remote(), tmp_path)
    path.parent.mkdir(parents=True)
    path.write_bytes(PAYLOAD)  # copied from another machine
    monkeypatch.setenv("BENANG_MERAH_OFFLINE", "1")
    hashed = []
    real = download.sha256_of
    monkeypatch.setattr(download, "sha256_of", lambda p: hashed.append(p) or real(p))
    assert fetch(remote(), tmp_path) == path
    assert fetch(remote(), tmp_path) == path
    assert hashed == [path]  # remembered by size and modification time
    assert fetch(remote(), tmp_path, verify=True) == path
    assert hashed == [path, path]
    assert server.ranges == []


def test_a_damaged_file_is_named_offline_and_downloaded_again_online(server, tmp_path, monkeypatch):
    path = fetch(remote(), tmp_path)
    path.write_bytes(b"y" * len(PAYLOAD))  # same size, different bytes
    os.utime(path, ns=(1, 1))
    monkeypatch.setenv("BENANG_MERAH_OFFLINE", "1")
    with pytest.raises(OfflineError, match=r"is damaged \(its SHA-256 does not match\)"):
        fetch(remote(), tmp_path, model="example")
    monkeypatch.delenv("BENANG_MERAH_OFFLINE")
    assert fetch(remote(), tmp_path) == path
    assert path.read_bytes() == PAYLOAD
    assert len(server.ranges) == 2


def test_offline_messages_tell_missing_from_incomplete(server, tmp_path, monkeypatch):
    monkeypatch.setenv("BENANG_MERAH_OFFLINE", "1")
    with pytest.raises(OfflineError, match="the example model is not downloaded") as missing:
        fetch(remote(), tmp_path, model="example")
    assert "run `benang-merah models --fetch example` where there is internet" in str(missing.value)
    path = local_path(remote(), tmp_path)
    path.parent.mkdir(parents=True)
    path.write_bytes(PAYLOAD[:1000])  # an interrupted copy
    with pytest.raises(OfflineError, match=r"is incomplete \(1,000 of 102,400 bytes"):
        fetch(remote(), tmp_path, model="example")


def test_cache_folder_problems_say_what_to_do(server, tmp_path):
    not_a_folder = tmp_path / "models.json"
    not_a_folder.write_text("{}")
    with pytest.raises(DownloadError, match="is a file, not a folder"):
        fetch(remote(), not_a_folder)
    server.status = 404
    with pytest.raises(DownloadError, match="HTTP 404; check the internet connection"):
        fetch(remote(), tmp_path)


def test_offline_mode(server, tmp_path, monkeypatch):
    monkeypatch.setenv("HF_HUB_OFFLINE", "1")
    with pytest.raises(OfflineError):
        fetch(remote(), tmp_path)
    assert server.ranges == []
    monkeypatch.delenv("HF_HUB_OFFLINE")
    fetch(remote(), tmp_path)
    monkeypatch.setenv("BENANG_MERAH_OFFLINE", "true")
    assert fetch(remote(), tmp_path).read_bytes() == PAYLOAD


def test_ensure_is_cached_and_remove(server, tmp_path):
    other = RemoteFile("Other/dense", REVISION, "2_Dense/model.safetensors", len(PAYLOAD), SHA)
    spec = ModelSpec(
        name="example",
        backend="onnx",
        dim=4,
        description="test",
        licence="MIT",
        onnx=remote(),
        tokenizer=remote(path="tokenizer.json"),
        dense=other,
    )
    assert not is_cached(spec, tmp_path)
    paths = ensure_model(spec, tmp_path)
    assert sorted(paths) == ["dense", "onnx", "tokenizer"]
    # The weights of a large export sit beside its graph, where ONNX Runtime looks.
    weights = remote(path="onnx/model.onnx_data")
    large = replace(spec, onnx=remote(path="onnx/model.onnx"), onnx_data=weights, dense=None)
    found = ensure_model(large, tmp_path)
    assert sorted(found) == ["onnx", "onnx_data", "tokenizer"]
    assert found["onnx_data"].parent == found["onnx"].parent
    assert large.download_size == 3 * len(PAYLOAD)
    assert is_cached(spec, tmp_path)
    keep = tmp_path / "Keep--me" / REVISION / "tokenizer.json"
    keep.parent.mkdir(parents=True)
    keep.write_bytes(b"other model")
    freed = remove_model(spec, tmp_path)
    assert freed >= 3 * len(PAYLOAD)
    assert not is_cached(spec, tmp_path)
    # The large export's graph and weights stay until it is removed as well.
    assert remove_model(large, tmp_path) >= 2 * len(PAYLOAD)
    assert sorted(p.name for p in tmp_path.iterdir()) == ["Keep--me"]


def test_remove_keeps_a_file_that_another_cached_model_shares(server, tmp_path, monkeypatch):
    def export(name: str, path: str) -> ModelSpec:
        return ModelSpec(
            name=name,
            backend="onnx",
            dim=4,
            description="test",
            licence="MIT",
            onnx=remote(path=path),
            tokenizer=remote(path="tokenizer.json"),
        )

    small, full = export("small", "onnx/model_quantized.onnx"), export("full", "onnx/model.onnx")
    monkeypatch.setattr(download, "MODELS", {"small": small, "full": full})
    ensure_model(small, tmp_path)
    ensure_model(full, tmp_path)
    tokenizer = local_path(small.tokenizer, tmp_path)
    freed = remove_model(full, tmp_path)
    assert len(PAYLOAD) <= freed < 2 * len(PAYLOAD)  # the 32-bit file and its notes only
    assert is_cached(small, tmp_path) and not is_cached(full, tmp_path)
    assert not local_path(full.onnx, tmp_path).with_name("model.onnx.verified").exists()
    assert tokenizer.is_file()
    remove_model(small, tmp_path)
    assert not tokenizer.exists() and list(tmp_path.iterdir()) == []


def test_default_cache_dir_follows_the_environment(monkeypatch, tmp_path):
    monkeypatch.setenv("BENANG_MERAH_CACHE", str(tmp_path / "models"))
    assert default_cache_dir() == tmp_path / "models"
    monkeypatch.delenv("BENANG_MERAH_CACHE")
    monkeypatch.delenv("XDG_CACHE_HOME", raising=False)
    assert default_cache_dir().parts[-2:] == ("benang-merah", "models")
    assert Path.home() in default_cache_dir().parents


@pytest.mark.skipif(not hasattr(os, "O_NOFOLLOW"), reason="needs O_NOFOLLOW")
@pytest.mark.parametrize("side", [".part", ".lock"])
def test_a_link_planted_as_a_side_file_is_not_followed(server, tmp_path, side):
    """The cache can sit in a folder others write to. A symbolic link where the
    partial download or the lock goes stops the download, naming the link,
    and the file it points to is left as it was."""
    victim = tmp_path / "victim.txt"
    victim.write_bytes(b"untouched")
    dest = local_path(remote(), tmp_path / "cache")
    dest.parent.mkdir(parents=True)
    link = dest.with_name(dest.name + side)
    link.symlink_to(victim)
    with pytest.raises(DownloadError, match="is a symbolic link, which the engine does not follow"):
        fetch(remote(), tmp_path / "cache")
    assert victim.read_bytes() == b"untouched"
    assert not dest.exists()


@pytest.mark.skipif(not hasattr(os, "O_NOFOLLOW"), reason="needs O_NOFOLLOW")
def test_a_link_where_the_note_goes_only_costs_a_second_hash(server, tmp_path):
    victim = tmp_path / "victim.txt"
    victim.write_bytes(b"untouched")
    dest = local_path(remote(), tmp_path / "cache")
    dest.parent.mkdir(parents=True)
    dest.with_name(dest.name + ".verified").symlink_to(victim)
    assert fetch(remote(), tmp_path / "cache").read_bytes() == PAYLOAD
    assert victim.read_bytes() == b"untouched"
