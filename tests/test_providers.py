"""No live requests or Keychain access from this suite."""

from types import SimpleNamespace

import httpx
import pytest

from app import ai
from app.interpret import build


@pytest.fixture
def sample(monkeypatch):
    spec = {
        "kind": "horoscope",
        "sign": "taurus",
        "date": "2026-12-15",
        "period": "day",
    }
    for p in ai.PROVIDERS.values():
        monkeypatch.setenv(p.env, "offline-only-not-real")
    return {"id": "record-one", "spec": spec, "content": build(spec), "messages": []}


@pytest.mark.parametrize("name", ["openai", "opencode", "deepseek"])
async def test_protocol_models_and_response_text(monkeypatch, sample, name):
    expected = {
        "openai": "gpt-6.3-astra",
        "opencode": "deepseek-v4.1-flash",
        "deepseek": "deepseek-flash",
    }
    original = httpx.AsyncClient
    calls = []

    async def handle(request):
        import json

        assert request.headers["authorization"] == "Bearer offline-only-not-real"
        if request.method == "GET":
            assert str(request.url) == ai.PROVIDERS[name].models_url
            return httpx.Response(200, json={"data": [{"id": expected[name]}]})
        assert str(request.url) == ai.PROVIDERS[name].endpoint
        body = json.loads(request.content)
        assert body["model"] == expected[name]
        assert "offline-only-not-real" not in request.content.decode()
        assert "金牛座" in request.content.decode()
        calls.append(body)
        if name == "openai":
            assert body["store"] is False and body["input"][-1]["role"] == "user"
            return httpx.Response(
                200,
                json={
                    "status": "completed",
                    "output": [
                        {"type": "reasoning", "summary": []},
                        {
                            "type": "message",
                            "content": [{"type": "output_text", "text": "示例回答"}],
                        },
                    ],
                },
            )
        if name == "opencode":
            assert request.headers["x-opencode-session"] == sample["id"]
        if name == "deepseek":
            assert body["thinking"]["type"] == "disabled"
        assert body["messages"][0]["role"] == "system"
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "reasoning_content": "not shown",
                            "content": "示例回答",
                        },
                        "finish_reason": "stop",
                    }
                ]
            },
        )

    monkeypatch.setattr(
        httpx,
        "AsyncClient",
        lambda **kwargs: original(transport=httpx.MockTransport(handle), **kwargs),
    )
    model = ai.PROVIDERS[name].default
    assert (await ai.check(name, model))["api_model"] == expected[name]
    assert await ai.generate(name, model, sample, None) == "示例回答"
    assert len(calls) == 1


def test_context_keeps_six_turns_and_latest_insight(sample):
    history = [{"role": "insight", "text": "第一次长文"}]
    history.extend(
        {"role": role, "text": f"第{j}次{role}"}
        for j in range(9)
        for role in ("user", "assistant")
    )
    history.append({"role": "insight", "text": "第二次长文"})
    sample["messages"] = history
    thread = ai.dialogue(sample, "下一步呢？")
    assert len(thread) == 13
    assert thread[0]["role"] == "user" and "第3次user" in thread[0]["content"]
    assert (
        "第二次长文" in thread[0]["content"]
        and "第一次长文" not in thread[0]["content"]
    )
    assert "第2次user" not in str(thread)
    assert "下一步呢" in thread[-1]["content"]
    assert "第一次长文" not in str(ai.dialogue(sample, None))


@pytest.mark.parametrize("status", [400, 401, 402, 403, 404, 422, 429, 500, 502])
async def test_no_exception_body_leak_or_billing_retries(sample, monkeypatch, status):
    orig = httpx.AsyncClient
    calls = []

    def handler(req):
        calls.append(req)
        return httpx.Response(
            status, json={"error": "secret-error-text offline-only-not-real"}
        )

    monkeypatch.setattr(
        httpx,
        "AsyncClient",
        lambda **kw: orig(transport=httpx.MockTransport(handler), **kw),
    )
    with pytest.raises(ai.ServiceError) as ex:
        await ai.generate("openai", "gpt-6.3-astra", sample, "问题")
    assert len(calls) == 1
    assert "secret-error" not in str(ex.value) and "offline-only-not-real" not in str(
        ex.value
    )


@pytest.mark.parametrize("connecting", [True, False])
async def test_retry_only_during_connection(sample, monkeypatch, connecting):
    orig = httpx.AsyncClient
    calls = []

    async def noop(seconds):
        pass

    def handle(req):
        calls.append(req)
        if len(calls) == 1:
            if connecting:
                raise httpx.ConnectTimeout("no connection")
            raise httpx.ReadTimeout("could be billed")
        return httpx.Response(200, json={"choices": [{"message": {"content": "好的"}}]})

    monkeypatch.setattr(ai.asyncio, "sleep", noop)
    monkeypatch.setattr(
        httpx,
        "AsyncClient",
        lambda **kw: orig(transport=httpx.MockTransport(handle), **kw),
    )
    if connecting:
        assert (
            await ai.generate("deepseek", "deepseek-v4.1-flash", sample, None) == "好的"
        )
        assert len(calls) == 2
    else:
        with pytest.raises(ai.ServiceError):
            await ai.generate("deepseek", "deepseek-v4.1-flash", sample, None)
        assert len(calls) == 1


@pytest.mark.parametrize(
    "bad_response",
    [
        {"choices": [{"message": {"content": None}}]},
        {"choices": [{"message": {"content": "partial"}, "finish_reason": "length"}]},
        {"choices": []},
        {"choices": [{"message": {"content": "   "}}]},
    ],
)
async def test_refuse_incomplete(sample, bad_response, monkeypatch):
    async def request(*args):
        return bad_response

    monkeypatch.setattr(ai, "_request", request)
    with pytest.raises(ai.ServiceError):
        await ai.generate("deepseek", "deepseek-flash", sample, None)


def test_keychain_lookup_scoped_and_without_shell(monkeypatch):
    p = ai.PROVIDERS["openai"]
    monkeypatch.delenv(p.env, raising=False)
    monkeypatch.delenv("OPENAI_KEYCHAIN_SERVICE", raising=False)
    monkeypatch.setattr(ai.sys, "platform", "darwin")
    commands = []

    def run(command, **kwargs):
        commands.append(command)
        assert not kwargs.get("shell")
        assert command[:4] == [
            "/usr/bin/security",
            "find-generic-password",
            "-s",
            "OpenAI-API-Key",
        ]
        return SimpleNamespace(stdout=b"offline-value\n", returncode=0)

    monkeypatch.setattr(ai.subprocess, "run", run)
    assert ai.key_source(p) == "keychain"
    assert "-w" not in commands[0]
    assert ai.get_key(p) == "offline-value"
    assert commands[1][-1] == "-w"
    monkeypatch.setenv(p.env, "temporary-env")
    assert ai.get_key(p) == "temporary-env"
    assert len(commands) == 2


def test_matching_provider_and_model_preferred_over_another_insight(sample):
    sample["messages"] = [
        {
            "role": "insight",
            "text": "匹配的解读",
            "provider": "openai",
            "model": "demo-1",
        },
        {
            "role": "insight",
            "text": "另一版解读",
            "provider": "openai",
            "model": "demo-2",
        },
        {
            "role": "insight",
            "text": "最近的解读",
            "provider": "deepseek",
            "model": "demo-1",
        },
    ]
    first = ai.dialogue(sample, "为什么这样说？", "openai", "demo-1")[0]["content"]
    assert (
        "匹配的解读" in first
        and "另一版解读" not in first
        and "最近的解读" not in first
    )
    assert (
        "最近的解读"
        in ai.dialogue(sample, "为什么？", "opencode", "demo-3")[0]["content"]
    )
