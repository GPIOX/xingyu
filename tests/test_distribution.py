"""Local, synthetic checks for the packaging safeguards and launcher."""

import io
import zipfile
from pathlib import Path

import pytest

from app import launch
from scripts import package


@pytest.mark.parametrize(
    "filename",
    [
        ".env",
        "data/xingyu.sqlite3",
        "data/preview.png",
        "app/temp.db",
        "docs/extra.log",
        "personal.zip",
        "../secret",
    ],
)
def test_private_paths_never_included(filename):
    with pytest.raises(ValueError):
        package.audit(filename, b"placeholder")


@pytest.mark.parametrize(
    "value",
    [
        b"SQLite format 3" + bytes([0]),
        b"sk" + b"-" + b"a" * 40,
        b"github" + b"_pat_" + b"b" * 33,
        b"OPENAI_" + b"API_KEY=" + b"x" * 25,
        b"http://test:fake" + b"@example.com",
        b"/" + b"Users" + b"/somebody/private",
        b"#/reading/" + b"f" * 32,
        b"PK" + bytes([3, 4]),
    ],
)
def test_secret_material_cannot_be_disguised_as_public_text(value):
    with pytest.raises(ValueError):
        package.audit("README.md", value)


def test_image_metadata_rejected():
    header = b"\x89PNG\r\n\x1a\n"
    with pytest.raises(ValueError):
        package.audit("docs/首页预览.png", header + bytes(4) + b"iTXt" + bytes(4))


def test_manifest_excludes_local_state_and_requires_both_launchers():
    assert {
        "启动星屿.cmd",
        "Start-Xingyu.cmd",
        "start.sh",
        "启动星屿.command",
    } <= package.PUBLIC
    for name in package.PUBLIC:
        path = Path(name)
        assert not path.is_absolute()
        assert not set(path.parts) & {".git", "data", ".local", ".env", ".venv", ".."}
        assert path.suffix not in {".sqlite3", ".db", ".pem", ".log", ".zip"}
    package.collect(package.ROOT)


def test_minimal_archive_is_reproducible_and_retains_mode(monkeypatch):
    demo = {"README.md": b"demo", "start.sh": b"#!/bin/sh\n"}
    monkeypatch.setattr(package, "PUBLIC", set(demo))
    value = package.pack(demo)
    assert package.pack(demo) == value
    with zipfile.ZipFile(io.BytesIO(value)) as archive:
        assert archive.getinfo("xingyu/start.sh").external_attr >> 16 & 0o100
        assert archive.read("xingyu/README.md") == demo["README.md"]
    with pytest.raises(ValueError):
        package.pack({**demo, ".env": b"test"})


def test_reopening_live_background_service_never_starts_another(monkeypatch):
    monkeypatch.setattr(launch, "already_running", lambda port: True)

    def unexpected(*args, **kwargs):
        pytest.fail("Existing instance must be reused")

    monkeypatch.setattr(launch.subprocess, "Popen", unexpected)
    assert launch.start_background(8730) is None


def test_background_start_requires_health(monkeypatch):
    class Stopped:
        def poll(self):
            return 1

    monkeypatch.setattr(launch, "already_running", lambda port: False)
    monkeypatch.setattr(launch.subprocess, "Popen", lambda *args, **kwargs: Stopped())
    with pytest.raises(SystemExit, match="未就绪"):
        launch.start_background(8730)
