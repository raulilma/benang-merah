"""Downloads against a local HTTP server: resume, checksum, offline mode, cleanup."""

from __future__ import annotations

import hashlib
import threading
from collections.abc import Iterator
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


def test_verify_rehashes_a_file_in_place(server, tmp_path):
    path = fetch(remote(), tmp_path)
    path.write_bytes(b"y" * len(PAYLOAD))  # same size, different bytes
    assert fetch(remote(), tmp_path) == path  # size check only
    with pytest.raises(DownloadError, match="does not match"):
        fetch(remote(), tmp_path, verify=True)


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
    assert is_cached(spec, tmp_path)
    keep = tmp_path / "Keep--me" / REVISION / "tokenizer.json"
    keep.parent.mkdir(parents=True)
    keep.write_bytes(b"other model")
    freed = remove_model(spec, tmp_path)
    assert freed >= 3 * len(PAYLOAD)
    assert not is_cached(spec, tmp_path)
    assert sorted(p.name for p in tmp_path.iterdir()) == ["Keep--me"]


def test_default_cache_dir_follows_the_environment(monkeypatch, tmp_path):
    monkeypatch.setenv("BENANG_MERAH_CACHE", str(tmp_path / "models"))
    assert default_cache_dir() == tmp_path / "models"
    monkeypatch.delenv("BENANG_MERAH_CACHE")
    monkeypatch.delenv("XDG_CACHE_HOME", raising=False)
    assert default_cache_dir().parts[-2:] == ("benang-merah", "models")
    assert Path.home() in default_cache_dir().parents
