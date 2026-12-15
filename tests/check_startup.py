"""Exercise the shipping entry points in a new, disposable installation.

This stdlib-only script is run by the platform workflow. --bootstrap also
isolates the uv and Python caches and forces the missing-tools code path.
"""

import argparse
import http.client
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOST = "127.0.0.1"


def main(bootstrap):
    with tempfile.TemporaryDirectory(prefix="xingyu-test-") as temp:
        base = Path(temp)
        target = base / "星屿 ASTRIA (test)"
        target.mkdir()
        for item in ("app", "scripts"):
            shutil.copytree(
                ROOT / item, target / item, ignore=shutil.ignore_patterns("__pycache__")
            )
        for item in (
            "start.sh",
            "Start-Xingyu.cmd",
            "启动星屿.cmd",
            "启动星屿.command",
            "uv.lock",
            ".python-version",
            "pyproject.toml",
        ):
            shutil.copy2(ROOT / item, target / item)
        env = os.environ.copy()
        for key in (
            "VIRTUAL_ENV",
            "UV_PROJECT_ENVIRONMENT",
            "PYTHONPATH",
            "PYTHONHOME",
        ):
            env.pop(key, None)
        for service in ("OPENAI", "OPENCODE", "DEEPSEEK"):
            env[service + "_API_KEY"] = "isolated-ui-test"
        db = target / "data" / "xingyu.sqlite3"
        env.update(CI="true", XINGYU_DB=str(db), PYTHONUTF8="1")
        if bootstrap:
            env.update(
                XINGYU_USE_LOCAL_UV="1",
                UV_PYTHON_PREFERENCE="only-managed",
                UV_PYTHON_INSTALL_DIR=str(base / "python"),
                UV_CACHE_DIR=str(base / "cache"),
            )
        with socket.socket() as free:
            free.bind((HOST, 0))
            port = free.getsockname()[1]

        def start(*options, alternate=False):
            if os.name == "nt":
                cmd = "Start-Xingyu.cmd" if alternate else "启动星屿.cmd"
                command = [os.environ["COMSPEC"], "/d", "/c", ".\\" + cmd]
            elif sys.platform == "darwin" and not alternate:
                command = ["./启动星屿.command"]
            else:
                command = ["bash", "./start.sh"]
            result = subprocess.run(
                [*command, *options],
                cwd=target,
                check=False,
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                encoding="utf-8",
                errors="replace",
                timeout=480,
            )
            if result.returncode:
                raise RuntimeError(result.stdout[-2500:])
            return result.stdout

        def query(path, method="GET", payload=None):
            conn = http.client.HTTPConnection(HOST, port, timeout=10)
            try:
                conn.request(
                    method,
                    path,
                    json.dumps(payload) if payload else None,
                    {"Content-Type": "application/json"},
                )
                response = conn.getresponse()
                raw = response.read()
                assert response.status == 200, (path, response.status)
                if path.startswith("/api/"):
                    return json.loads(raw)
                return raw
            finally:
                conn.close()

        def launch(alternate):
            text = start("--background", "--port", str(port), alternate=alternate)
            match = re.search(r"PID\s+(\d+)", text)
            assert match, text
            return int(match.group(1))

        def stop(pid):
            os.kill(pid, signal.SIGTERM)
            deadline = time.monotonic() + 10
            while time.monotonic() < deadline:
                with socket.socket() as probe:
                    if probe.connect_ex((HOST, port)) != 0:
                        return
                time.sleep(0.15)
            raise RuntimeError("Test process failed to exit")

        start("--check")
        assert not db.exists()
        if bootstrap:
            assert list((target / ".local" / "uv").glob("*/*/uv*"))
            assert (base / "python").is_dir()
        print("Install and environment check passed", flush=True)
        env["UV_OFFLINE"] = "true"
        pid = launch(True)
        try:
            assert query("/api/health") == {"app": "xingyu", "ready": True}
            assert len(query("/api/start")["signs"]) == 12
            assert b"ASTRIA" in query("/")
            assert b"settings-form" in query("/static/settings.js")
            assert db.is_file()
            record = query(
                "/api/readings",
                "POST",
                {"kind": "compatibility", "sign": "aries", "partner": "libra"},
            )
            assert record["messages"] == []
            assert "PID" not in start("--background", "--port", str(port))
            assert query("/api/history")["total"] == 1
        finally:
            stop(pid)
        pid = launch(False)
        try:
            assert query("/api/readings/" + record["id"]) == record
            assert query("/api/history")["total"] == 1
        finally:
            stop(pid)
        print("Offline reuse, web assets, SQLite and restart passed", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--bootstrap", action="store_true")
    main(parser.parse_args().bootstrap)
