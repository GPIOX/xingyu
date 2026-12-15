"""Offline, write-only API credential flows. No real credential store or network."""

import asyncio
import sqlite3
from contextlib import asynccontextmanager
from types import SimpleNamespace

import httpx
import pytest
from pydantic import SecretStr

from app import ai, vault
from app.credentials import Credentials, KeyEdit
from app.main import create_app
from app.storage import Store
from app.vault import NativeVault, VaultError

DEFAULTS = {k: p.default for k, p in ai.PROVIDERS.items()}
TEMP = "temporary-only-123456"
SAVED = "persist-only-123456"
CHANGE = "rotated-only-123456"
AUTO = "environment-only-123456"
LOCAL = "http://127.0.0.1:8730"
SPEC = {"kind": "personality", "sign": "leo"}


class FakeNative:
    def __init__(self):
        self.entries = {}
        self.fail_write = False
        self.fail_delete = False
        self.fail_read = False

    def get_password(self, service, account):
        if self.fail_read:
            raise OSError("sensitive OS details")
        return self.entries.get((service, account))

    def set_password(self, service, account, value):
        assert service.startswith("Xingyu/") and account == "api-key"
        assert (service, account) not in self.entries
        if self.fail_write or "failure" in value:
            raise OSError(f"native error {value}")
        self.entries[service, account] = value

    def delete_password(self, service, account):
        assert service.startswith("Xingyu/") and account == "api-key"
        if self.fail_delete:
            raise OSError("sensitive OS details")
        del self.entries[service, account]


class Rig:
    """Exercise the real app and provider HTTP code including auth headers."""

    def __init__(self, path, monkeypatch):
        self.path = path
        self.native = FakeNative()
        self.calls = []
        self.vault = NativeVault()
        self.vault.kind = "windows"
        monkeypatch.setattr(vault, "_native_backend", lambda: self.native)
        for p in ai.PROVIDERS.values():
            monkeypatch.setenv(p.env, AUTO)

        def disallow(*args, **kwargs):
            raise AssertionError("Tests cannot access the real Keychain")

        monkeypatch.setattr(ai, "_keychain", disallow)
        self.client_class = httpx.AsyncClient
        monkeypatch.setattr(
            httpx,
            "AsyncClient",
            lambda **kw: self.client_class(
                transport=httpx.MockTransport(self.remote), **kw
            ),
        )

    def remote(self, request):
        auth = request.headers.get("authorization", "").removeprefix("Bearer ")
        name = next(
            n
            for n, p in ai.PROVIDERS.items()
            if str(request.url) in (p.models_url, p.endpoint)
        )
        self.calls.append((name, auth, request.method))
        assert auth and auth not in request.content.decode()
        assert auth not in str(request.url)
        if auth == "invalid-candidate":
            return httpx.Response(401, json={"error": f"sensitive OS details {auth}"})
        if request.method == "GET":
            return httpx.Response(
                200, json={"data": [{"id": ai.api_model(name, DEFAULTS[name])}]}
            )
        if name == "openai":
            return httpx.Response(
                200,
                json={
                    "output": [
                        {
                            "type": "message",
                            "content": [{"type": "output_text", "text": "测试回答"}],
                        }
                    ]
                },
            )
        return httpx.Response(
            200, json={"choices": [{"message": {"content": "测试回答"}}]}
        )

    @asynccontextmanager
    async def open(self):
        app = create_app(self.path, vault=self.vault)
        async with (
            app.router.lifespan_context(app),
            self.client_class(
                transport=httpx.ASGITransport(app=app), base_url=LOCAL
            ) as client,
        ):
            yield client

    def assert_no_secrets(self):
        for f in self.path.parent.glob(self.path.name + "*"):
            data = f.read_bytes()
            for value in (TEMP, SAVED, CHANGE, AUTO, "invalid-candidate"):
                assert value.encode() not in data


@pytest.fixture
def rig(tmp_path, monkeypatch):
    return Rig(tmp_path / "credentials.sqlite3", monkeypatch)


def settings(name="openai", edits=None, revision=None):
    return {
        "provider": name,
        "models": DEFAULTS,
        "credentials": edits or {},
        "revision": revision,
    }


def choice(result, name="openai"):
    return next(p for p in result["choices"] if p["id"] == name)


def for_service(name="openai", revision=None):
    return {"provider": name, "model": DEFAULTS[name], "revision": revision}


def safe(r):
    for value in (
        TEMP,
        SAVED,
        CHANGE,
        AUTO,
        "invalid-candidate",
        "sensitive OS details",
    ):
        assert value not in r.text
    assert r.headers["cache-control"] == "no-store"
    return r.json()


@pytest.mark.parametrize("name", DEFAULTS)
async def test_try_replace_restore_and_no_exposure(rig, name):
    async with rig.open() as c:
        init = safe(await c.get("/api/start"))["settings"]
        assert init == safe(await c.get("/api/settings"))
        assert init["vault"] == "windows"
        assert choice(init, name)["source"] == "environment"
        test_body = for_service(name, init["revision"])
        preview = {"mode": "remember", "value": "  " + TEMP + "  "}
        assert safe(
            await c.post(
                "/api/settings/check", json={**test_body, "credential": preview}
            )
        )["available"]
        assert rig.calls[-1] == (name, TEMP, "GET")
        assert not rig.native.entries and init == safe(await c.get("/api/settings"))

        changed = safe(
            await c.put(
                "/api/settings", json=settings(name, {name: preview}, init["revision"])
            )
        )
        assert choice(changed, name)["source"] == "remember"
        assert choice(changed, name)["auto_source"] == "environment"
        assert changed["revision"] != init["revision"]
        assert len(rig.native.entries) == 1 and TEMP in rig.native.entries.values()
        bad = await c.post(
            "/api/settings/check",
            json={
                **for_service(name),
                "credential": {"mode": "session", "value": "invalid-candidate"},
            },
        )
        assert bad.status_code == 502
        assert "密钥验证失败" in safe(bad)["detail"]
        assert changed == safe(await c.get("/api/settings"))

        reading = safe(await c.post("/api/readings", json=SPEC))
        endpoint = f"/api/readings/{reading['id']}/messages"
        data = for_service(name, changed["revision"])
        answer = safe(await c.post(endpoint, json=data))
        assert answer["messages"][0]["role"] == "insight" and rig.calls[-1] == (
            name,
            TEMP,
            "POST",
        )
        assert safe(await c.post(endpoint, json=data)) == answer
        assert len([row for row in rig.calls if row[2] == "POST"]) == 1

        replaced = safe(
            await c.put(
                "/api/settings",
                json=settings(
                    name,
                    {name: {"mode": "remember", "value": CHANGE}},
                    changed["revision"],
                ),
            )
        )
        assert list(rig.native.entries.values()) == [CHANGE]
        assert choice(replaced, name)["source"] == "remember"
        question = {"last_id": answer["messages"][-1]["id"], "question": "补充一点"}
        stale = await c.post(endpoint, json={**data, **question})
        assert stale.status_code == 409 and "变动" in safe(stale)["detail"]
        assert rig.calls[-1] == (name, TEMP, "POST")
        await c.post(
            endpoint, json={**for_service(name, replaced["revision"]), **question}
        )
        assert rig.calls[-1] == (name, CHANGE, "POST")
        assert safe(await c.get("/api/history"))["items"][0]["questions"] == 1
        rig.assert_no_secrets()

    async with rig.open() as c:
        assert choice(safe(await c.get("/api/settings")), name)["source"] == "remember"
        assert safe(await c.post("/api/settings/check", json=for_service(name)))[
            "available"
        ]
        assert rig.calls[-1] == (name, CHANGE, "GET")
        assert safe(
            await c.post(
                "/api/settings/check",
                json={**for_service(name), "credential": {"mode": "auto"}},
            )
        )["available"]
        assert rig.calls[-1] == (name, AUTO, "GET") and rig.native.entries
        restored = safe(
            await c.put("/api/settings", json=settings(name, {name: {"mode": "auto"}}))
        )
        assert choice(restored, name)["source"] == "environment"
        assert not rig.native.entries
        assert safe(await c.post("/api/settings/check", json=for_service(name)))[
            "available"
        ]
        assert rig.calls[-1] == (name, AUTO, "GET")
        rig.assert_no_secrets()


async def test_mixed_providers_and_temporary_lifespan(rig):
    async with rig.open() as c:
        edits = {
            "openai": {"mode": "session", "value": TEMP},
            "deepseek": {"mode": "remember", "value": SAVED},
        }
        r = safe(await c.put("/api/settings", json=settings("openai", edits)))
        assert choice(r)["source"] == "session"
        assert choice(r, "deepseek")["source"] == "remember"
        for name, expected in [
            ("openai", TEMP),
            ("opencode", AUTO),
            ("deepseek", SAVED),
        ]:
            await c.post("/api/settings/check", json=for_service(name))
            assert rig.calls[-1] == (name, expected, "GET")
        # An ordinary model/provider save with no new values must leave keys intact.
        result = safe(await c.put("/api/settings", json=settings("deepseek")))
        assert choice(result)["source"] == "session"
        assert choice(result, "deepseek")["source"] == "remember"
        assert list(rig.native.entries.values()) == [SAVED]
    async with rig.open() as c:
        result = safe(await c.get("/api/settings"))
        assert choice(result)["source"] == "environment"
        assert choice(result, "deepseek")["source"] == "remember"
        assert result["provider"] == "deepseek"
        rig.assert_no_secrets()


async def test_change_lifetime_without_echo_or_retyping(rig):
    async with rig.open() as c:
        for edit in [
            {"mode": "session", "value": TEMP},
            {"mode": "remember"},
            {"mode": "session"},
        ]:
            result = safe(
                await c.put("/api/settings", json=settings(edits={"openai": edit}))
            )
            assert choice(result)["source"] == edit["mode"]
            assert bool(rig.native.entries) == (edit["mode"] == "remember")
            await c.post("/api/settings/check", json=for_service())
            assert rig.calls[-1][1] == TEMP
        assert (
            choice(
                safe(
                    await c.put(
                        "/api/settings",
                        json=settings(edits={"openai": {"mode": "auto"}}),
                    )
                )
            )["source"]
            == "environment"
        )
        rig.assert_no_secrets()


async def test_permission_denied_does_not_change_any_provider_or_leak(rig):
    async with rig.open() as c:
        state = safe(
            await c.put(
                "/api/settings",
                json=settings(edits={"openai": {"mode": "session", "value": TEMP}}),
            )
        )
        update = {
            "openai": {"mode": "remember", "value": CHANGE},
            "deepseek": {"mode": "remember", "value": "failure-sample"},
        }
        error = await c.put("/api/settings", json=settings("deepseek", update))
        assert error.status_code == 400 and "无法在系统中" in safe(error)["detail"]
        assert "failure-sample" not in error.text
        assert not rig.native.entries
        assert state == safe(await c.get("/api/settings"))
        await c.post("/api/settings/check", json=for_service())
        assert rig.calls[-1] == ("openai", TEMP, "GET")
        rig.assert_no_secrets()


async def test_saved_key_unavailable_never_silently_uses_auto_account(rig):
    async with rig.open() as c:
        await c.put(
            "/api/settings",
            json=settings(edits={"openai": {"mode": "remember", "value": SAVED}}),
        )
        rig.native.fail_read = True
        check = await c.post("/api/settings/check", json=for_service())
        record = safe(await c.post("/api/readings", json=SPEC))
        r = await c.post(
            "/api/readings/" + record["id"] + "/messages", json=for_service()
        )
        for failed in [check, r]:
            assert failed.status_code == 400 and "无法读取" in safe(failed)["detail"]
        assert not rig.calls
        rig.native.fail_read = False
        rig.native.entries.clear()
        assert (
            await c.post("/api/settings/check", json=for_service())
        ).status_code == 400
        assert not rig.calls
        state = safe(
            await c.put(
                "/api/settings", json=settings(edits={"openai": {"mode": "auto"}})
            )
        )
        assert "notice" not in state and choice(state)["source"] == "environment"


async def test_removal_failure_visible_and_retried(rig):
    async with rig.open() as c:
        await c.put(
            "/api/settings",
            json=settings(edits={"openai": {"mode": "remember", "value": SAVED}}),
        )
        rig.native.fail_delete = True
        r = safe(
            await c.put(
                "/api/settings",
                json=settings(edits={"openai": {"mode": "session", "value": TEMP}}),
            )
        )
        assert "未能移除" in r["notice"] and choice(r)["source"] == "session"
        assert len(rig.native.entries) == 1
        await c.post("/api/settings/check", json=for_service())
        assert rig.calls[-1] == ("openai", TEMP, "GET")
        rig.native.fail_delete = False
        assert "notice" not in safe(await c.put("/api/settings", json=settings()))
        assert not rig.native.entries


async def test_no_native_store_or_environment_works_and_restarts_cleanly(
    rig, monkeypatch
):
    rig.vault.kind = None
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setattr(ai, "_keychain", lambda *args, **kwargs: None)
    async with rig.open() as c:
        init = safe(await c.get("/api/settings"))
        assert init["vault"] is None and choice(init)["source"] is None
        missing = await c.post("/api/settings/check", json=for_service())
        assert missing.status_code == 502 and "手动填写" in safe(missing)["detail"]
        update = {"openai": {"mode": "remember", "value": TEMP}}
        assert (
            await c.put("/api/settings", json=settings(edits=update))
        ).status_code == 400
        update["openai"]["mode"] = "session"
        changed = safe(await c.put("/api/settings", json=settings(edits=update)))
        assert choice(changed)["source"] == "session"
        await c.post("/api/settings/check", json=for_service())
        assert rig.calls == [("openai", TEMP, "GET")]
        assert not rig.native.entries
    async with rig.open() as c:
        assert choice(safe(await c.get("/api/settings")))["source"] is None
        rig.assert_no_secrets()


@pytest.mark.parametrize(
    "bad",
    [
        {"mode": "remember", "value": " "},
        {"mode": "unknown", "value": TEMP},
        {"mode": "auto", "value": TEMP},
        {"mode": "session", "value": "two words"},
        {"mode": "session", "value": "字母"},
        {"mode": "session", "value": "line\\nnext".replace("\\n", "\n")},
        {"mode": "remember", "value": "a" * 1025},
        {"mode": "session", "value": 12345},
        {"mode": "session", "value": "valid", "other": "no"},
    ],
)
async def test_invalid_updates_stay_private(rig, bad):
    async with rig.open() as c:
        for method, path, body in [
            ("PUT", "/api/settings", settings(edits={"deepseek": bad})),
            ("POST", "/api/settings/check", {**for_service(), "credential": bad}),
        ]:
            error = await c.request(method, path, json=body)
            assert error.status_code == 422
            safe(error)
        assert not rig.calls and not rig.native.entries
        rig.assert_no_secrets()


async def test_stale_save_and_preview_cannot_override_another_tab(rig):
    async with rig.open() as c:
        revision = safe(await c.get("/api/settings"))["revision"]
        first, second = await asyncio.gather(
            *(
                c.put(
                    "/api/settings",
                    json=settings(
                        edits={"openai": {"mode": "remember", "value": value}},
                        revision=revision,
                    ),
                )
                for value in (SAVED, CHANGE)
            )
        )
        assert sorted([first.status_code, second.status_code]) == [200, 409]
        assert len(rig.native.entries) == 1
        rejected = await c.post(
            "/api/settings/check",
            json={
                **for_service(revision=revision),
                "credential": {"mode": "session", "value": TEMP},
            },
        )
        assert rejected.status_code == 409 and not rig.calls
        rig.assert_no_secrets()


async def test_local_protections_apply_to_secret_endpoints(rig):
    async with rig.open() as c:
        for method, path in (
            ("GET", "/api/settings"),
            ("POST", "/api/settings/check"),
            ("PUT", "/api/settings"),
        ):
            r = await c.request(
                method, path, headers={"Origin": "https://unrelated.invalid"}, json={}
            )
            assert r.status_code == 403 and TEMP not in r.text
        r = await c.put("/api/settings", json={**settings(), "api_key": TEMP})
        assert r.status_code == 422 and TEMP not in r.text
        assert not rig.calls and not rig.native.entries


def test_db_write_failure_removes_new_slot_and_preserves_old(rig, monkeypatch):
    store = Store(rig.path)
    store.init()
    manager = Credentials(store, rig.vault)
    original = manager.save(
        "openai", DEFAULTS, {"openai": KeyEdit(mode="remember", value=SAVED)}, None
    )

    def fail(*args):
        raise sqlite3.OperationalError("can’t write test db")

    monkeypatch.setattr(store, "update_preferences", fail)
    with pytest.raises(VaultError):
        manager.save(
            "deepseek",
            DEFAULTS,
            {"openai": KeyEdit(mode="remember", value=CHANGE)},
            None,
        )
    assert original == manager.public()
    assert list(rig.native.entries.values()) == [SAVED]
    rig.assert_no_secrets()


def test_untrusted_vault_references_are_never_service_names(rig):
    for provider, slot in [
        ("openai", "OpenAI-API-Key"),
        ("bad-service", "1" * 32),
        ("openai", "../" + "a" * 29),
    ]:
        with pytest.raises(VaultError):
            rig.vault.remove(provider, slot)
    assert TEMP not in repr(KeyEdit(mode="session", value=SecretStr(TEMP)))


def test_windows_credential_target_and_env_precedence(monkeypatch):
    fake = FakeNative()
    p = ai.PROVIDERS["openai"]
    fake.entries[(p.service, None)] = AUTO
    monkeypatch.setattr(ai, "sys", SimpleNamespace(platform="win32"))
    monkeypatch.setattr(vault, "sys", SimpleNamespace(platform="win32"))
    monkeypatch.setattr(vault, "_native_backend", lambda: fake)
    monkeypatch.delenv(p.env, raising=False)
    monkeypatch.delenv("OPENAI_KEYCHAIN_SERVICE", raising=False)
    assert ai.key_source(p) == "windows" and ai.get_key(p) == AUTO
    instance = NativeVault()
    assert instance.kind == "windows"
    slot = instance.write("openai", SecretStr(CHANGE))
    assert instance.read("openai", slot).get_secret_value() == CHANGE
    instance.remove("openai", slot)
    assert fake.entries == {(p.service, None): AUTO}
    monkeypatch.setenv(p.env, SAVED)
    assert ai.key_source(p) == "environment" and ai.get_key(p) == SAVED


def test_windows_keyring_adapter_with_simulated_win32_calls(monkeypatch):
    """Run Keyring's actual WinVault adapter and fake only platform functions."""
    windows = pytest.importorskip("keyring.backends.Windows")

    class NativeError(Exception):
        winerror = 1168
        funcname = "CredRead"

    class WinCred:
        CRED_TYPE_GENERIC = 1
        CRED_PERSIST_LOCAL_MACHINE = 2
        CRED_PERSIST_ENTERPRISE = 3

        def __init__(self):
            self.records = {}

        def CredWrite(self, credential, flags):
            assert credential["Persist"] == self.CRED_PERSIST_LOCAL_MACHINE
            assert credential["Type"] == self.CRED_TYPE_GENERIC and flags == 0
            record = dict(credential)
            record["CredentialBlob"] = record["CredentialBlob"].encode("utf-16-le")
            self.records[credential["TargetName"]] = record

        def CredRead(self, Type, TargetName):
            assert Type == self.CRED_TYPE_GENERIC
            if TargetName not in self.records:
                raise NativeError()
            return self.records[TargetName]

        def CredDelete(self, Type, TargetName):
            assert Type == self.CRED_TYPE_GENERIC and TargetName.startswith("Xingyu/")
            del self.records[TargetName]

    os_api = WinCred()
    monkeypatch.setattr(
        windows, "pywintypes", SimpleNamespace(error=NativeError), raising=False
    )
    monkeypatch.setattr(windows, "win32cred", os_api, raising=False)
    monkeypatch.setattr(vault, "sys", SimpleNamespace(platform="win32"))
    p = ai.PROVIDERS["deepseek"]
    os_api.records[p.service] = {
        "UserName": "personal",
        "CredentialBlob": AUTO.encode("utf-16-le"),
    }
    assert vault.windows_automatic(p.service) == AUTO
    assert vault.windows_automatic("Unknown") is None
    store = NativeVault()
    slot = store.write("deepseek", SecretStr(TEMP))
    assert store.read("deepseek", slot).get_secret_value() == TEMP
    slot2 = store.write("deepseek", SecretStr(CHANGE))
    store.remove("deepseek", slot)
    assert store.read("deepseek", slot2).get_secret_value() == CHANGE
    store.remove("deepseek", slot2)
    assert list(os_api.records) == [p.service]
    assert vault.windows_automatic(p.service) == AUTO


def test_secret_validation_includes_transport_safety():
    for bad in (
        "",
        "  ",
        "key\ninjected",
        "key\rpart",
        "k e y",
        "\0",
        "demo–key",
        "a" * 1025,
    ):
        assert not ai.valid_key(bad)
    for key in ("token.sample-32", "a" * 1024, "abc/def+1=xyz"):
        assert ai.valid_key(key)


async def test_an_automatic_key_is_never_copied_to_manual_storage_implicitly(rig):
    async with rig.open() as c:
        result = await c.put(
            "/api/settings", json=settings(edits={"openai": {"mode": "remember"}})
        )
        assert result.status_code == 400 and "填写" in safe(result)["detail"]
        assert not rig.native.entries and not rig.calls
        assert choice(safe(await c.get("/api/settings")))["source"] == "environment"
