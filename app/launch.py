"""Run locally on macOS, Windows or Linux, or reopen an existing instance."""

import argparse
import asyncio
import http.client
import json
import os
import socket
import subprocess
import sys
import time
import webbrowser
from pathlib import Path

import uvicorn

HOST = "127.0.0.1"
ROOT = Path(__file__).resolve().parent.parent


def already_running(port: int) -> bool:
    c = http.client.HTTPConnection(HOST, port, timeout=1.0)
    try:
        c.request("GET", "/api/health")
        r = c.getresponse()
        return r.status == 200 and json.loads(r.read(2048)) == {
            "app": "xingyu",
            "ready": True,
        }
    except (OSError, ValueError, http.client.HTTPException):
        return False
    finally:
        c.close()


def start_background(port: int) -> int | None:
    """Detach only the new process. Report success after the local HTTP check."""
    url = f"http://{HOST}:{port}/"
    if already_running(port):
        print("星屿已经在运行。", url, flush=True)
        return None
    flags = 0
    if os.name == "nt":
        flags = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS
    child = subprocess.Popen(
        [sys.executable, "-m", "app.launch", "--port", str(port), "--no-browser"],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        cwd=ROOT,
        start_new_session=os.name != "nt",
        creationflags=flags,
    )
    deadline = time.monotonic() + 25
    try:
        while time.monotonic() < deadline:
            if already_running(port):
                if child.poll() is not None:
                    print("星屿已经在运行。", url, flush=True)
                    return None
                print(f"星屿后台服务已就绪　{url}　PID {child.pid}", flush=True)
                return child.pid
            if child.poll() is not None:
                break
            time.sleep(0.15)
        raise SystemExit(
            f"后台服务未就绪。请检查端口 {port} 及数据目录权限，"
            "去掉 --background 后重试以查看详细信息。"
        )
    except BaseException:
        if child.poll() is None:
            child.terminate()
            try:
                child.wait(timeout=5)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()
        raise


async def serve(port: int, open_page: bool):
    url = f"http://{HOST}:{port}/"
    if already_running(port):
        print("星屿已经在运行。", url, flush=True)
        if open_page:
            webbrowser.open(url)
        return
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        if os.name == "nt":
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        else:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind((HOST, port))
        except OSError as ex:
            raise SystemExit(
                f"本机端口 {port} 不可用。可用 uv run python -m app.launch --port {port + 1} 选择其他端口。"
            ) from ex
        server = uvicorn.Server(
            uvicorn.Config(
                "app.main:app",
                host=HOST,
                port=port,
                log_level="warning",
                access_log=False,
                proxy_headers=False,
            )
        )
        worker = asyncio.create_task(server.serve(sockets=[sock]))
        while not server.started and not worker.done():
            await asyncio.sleep(0.05)
        if server.started:
            print(
                f"星屿已启动　{url}\n保留这个窗口即可使用，按 Control + C 停止。",
                flush=True,
            )
            if open_page:
                webbrowser.open(url)
        await worker


def main():
    parser = argparse.ArgumentParser(description="在本机运行星屿")
    parser.add_argument("--port", type=int, default=8730)
    parser.add_argument(
        "--no-browser", action="store_true", help="只运行服务，不打开浏览器"
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--background",
        action="store_true",
        help="在后台运行，不打开浏览器，等待健康检查通过后返回",
    )
    mode.add_argument(
        "--check", action="store_true", help="检查运行环境后退出，不启动服务"
    )
    args = parser.parse_args()
    if not 1024 <= args.port < 65535:
        parser.error("请选择 1024 至 65534 之间的端口")
    if os.name == "posix":
        os.umask(0o077)
    if args.check:
        from .main import app

        if not (ROOT / "app" / "static" / "index.html").is_file() or not app.routes:
            raise SystemExit("项目文件不完整，请重新解压。")
        if sys.platform in ("darwin", "win32"):
            from .vault import _native_backend

            _native_backend()
        print(f"环境检查通过。Python {sys.version.split()[0]}，项目和依赖已就绪。")
        return
    if args.background:
        start_background(args.port)
        return
    try:
        asyncio.run(serve(args.port, not args.no_browser))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
