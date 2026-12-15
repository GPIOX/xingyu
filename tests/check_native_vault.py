"""Opt-in macOS/Windows acceptance test. Uses fresh random samples, never a real API.

Run with "uv run python -m tests.check_native_vault". The ordinary pytest suite
uses an in-memory substitute instead. This script writes and removes temporary,
uniquely named items in the current user's system credential store.
"""

import asyncio
import tempfile
from pathlib import Path
from secrets import token_urlsafe
from unittest.mock import patch

import httpx

from app import ai
from app.main import create_app
from app.vault import NativeVault, VaultError


class TrackedVault(NativeVault):
    def __init__(self):
        super().__init__()
        self.targets = set()

    def write(self, provider, value):
        slot = super().write(provider, value)
        self.targets.add((provider, slot))
        return slot

    def remove(self, provider, slot):
        super().remove(provider, slot)
        self.targets.discard((provider, slot))


async def run():
    service = "openai"
    model = ai.PROVIDERS[service].default
    config = {"provider": service, "models": {service: model}}
    vault = TrackedVault()
    if not vault.kind:
        raise SystemExit("Run this optional test on Windows or macOS.")
    first, second = token_urlsafe(35), token_urlsafe(35)
    seen = []

    async def inspect_check(name, model, override=None):
        seen.append(override)
        return {"available": True, "api_model": model}

    async def save(client, value=None):
        edit = {"mode": "remember", "value": value} if value else {"mode": "auto"}
        result = await client.put(
            "/api/settings", json={**config, "credentials": {service: edit}}
        )
        assert result.status_code == 200 and not result.json().get("notice")
        assert first not in result.text and second not in result.text

    async def expect(client, value):
        r = await client.post(
            "/api/settings/check", json={"provider": service, "model": model}
        )
        assert r.status_code == 200
        item = seen.pop()
        assert (item.get_secret_value() if item else None) == value

    try:
        with (
            tempfile.TemporaryDirectory(prefix="xingyu-vault-") as temp,
            patch.object(ai, "key_source", return_value=None),
            patch.object(ai, "check", inspect_check),
        ):
            path = Path(temp) / "native-test.sqlite3"
            for iteration in (1, 2, 3):
                application = create_app(path, vault=vault)
                async with (
                    application.router.lifespan_context(application),
                    httpx.AsyncClient(
                        transport=httpx.ASGITransport(app=application),
                        base_url="http://127.0.0.1:8730",
                    ) as client,
                ):
                    if iteration == 1:
                        await save(client, first)
                        await expect(client, first)
                    elif iteration == 2:
                        await expect(client, first)
                        await save(client, second)
                        await expect(client, second)
                    else:
                        await expect(client, second)
                        await save(client)
                        await expect(client, None)
                    for f in path.parent.glob("native-test.sqlite3*"):
                        assert (
                            first.encode() not in f.read_bytes()
                            and second.encode() not in f.read_bytes()
                        )
            assert not vault.targets
            print(
                "Native storage, restart, replacement and return to automatic passed."
            )
    finally:
        for name, slot in list(vault.targets):
            try:
                vault.remove(name, slot)
            except VaultError:
                print(
                    "Check this temporary system credential:", vault.target(name, slot)
                )


if __name__ == "__main__":
    asyncio.run(run())
