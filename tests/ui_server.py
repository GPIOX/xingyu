"""Isolated offline FastAPI server for the Playwright browser suite."""

import asyncio
import socket
import tempfile
from pathlib import Path
from uuid import uuid4

import uvicorn

from app import ai
from app.main import create_app
from app.vault import VaultError


class FakeVault:
    """Always local to an isolated test run, including when running on a Mac."""

    kind = "windows"

    def __init__(self):
        self.values = {}

    def write(self, provider, value):
        if value.get_secret_value() == "reject-vault-write":
            raise VaultError("系统拒绝保存测试凭据")
        slot = uuid4().hex
        self.values[provider, slot] = value
        return slot

    def read(self, provider, slot):
        return self.values[provider, slot]

    def remove(self, provider, slot):
        del self.values[provider, slot]


def verify(provider, override):
    if override is None and provider == "opencode":
        raise ai.ServiceError("请手动填写测试密钥")
    if override is not None and not override.get_secret_value().startswith(
        provider + "-demo-"
    ):
        raise ai.ServiceError("密钥验证失败，请检查对应的 API 密钥。")


async def respond(provider, model, row, question, override=None):
    await asyncio.sleep(0.08)
    verify(provider, override)
    if question == "引发失败":
        raise ai.ServiceError("网络测试失败")
    if question:
        return f"之前的消息数 {len(row['messages'])}。你问了 {question}"
    method = "手动" if override is not None else "自动"
    return f"试读小标题\n\n这是一段用于界面测试的解读。已使用{method}密钥。"


async def check(provider, model, override=None):
    await asyncio.sleep(0.05)
    verify(provider, override)
    if model != ai.PROVIDERS[provider].default:
        raise ai.ServiceError("模型列表里没有找到该名称。")
    return {"available": True, "api_model": ai.api_model(provider, model)}


async def run():
    ai.key_source = lambda p: None if p == ai.PROVIDERS["opencode"] else "environment"
    ai.generate = respond
    ai.check = check
    with (
        tempfile.TemporaryDirectory(prefix="xingyu-ui-") as directory,
        socket.socket() as sock,
    ):
        sock.bind(("127.0.0.1", 0))
        app = create_app(Path(directory) / "test.sqlite3", vault=FakeVault())
        server = uvicorn.Server(
            uvicorn.Config(
                app, log_level="error", access_log=False, proxy_headers=False
            )
        )
        task = asyncio.create_task(server.serve(sockets=[sock]))
        while not server.started and not task.done():
            await asyncio.sleep(0.05)
        if server.started:
            print(f"http://127.0.0.1:{sock.getsockname()[1]}/", flush=True)
        await task


if __name__ == "__main__":
    try:
        asyncio.run(run())
    except KeyboardInterrupt:
        pass
