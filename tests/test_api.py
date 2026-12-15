import asyncio
import sqlite3
from contextlib import asynccontextmanager

import httpx
import pytest

from app import ai
from app.main import create_app

WEEK = {"kind": "horoscope", "period": "week", "sign": "aries", "date": "2026-12-17"}
INFO = {"kind": "personality", "sign": "aquarius"}
PAIR = {
    "kind": "compatibility",
    "sign": "libra",
    "partner": "gemini",
    "gender": "female",
    "partner_gender": "male",
}
SERVICE = {"provider": "openai", "model": "gpt-6.3-astra"}
URL = "http://127.0.0.1:8117"


@asynccontextmanager
async def running(filename):
    application = create_app(filename)
    async with (
        application.router.lifespan_context(application),
        httpx.AsyncClient(
            base_url=URL, transport=httpx.ASGITransport(app=application)
        ) as session,
    ):
        yield session


@pytest.fixture(autouse=True)
def prevent_live_calls(monkeypatch):
    for provider in ai.PROVIDERS.values():
        monkeypatch.setenv(provider.env, "test-value-NEVER-IN-RESPONSE")

    def reject(*a, **kw):
        raise AssertionError("Offline tests cannot contact the keychain or AI APIs")

    monkeypatch.setattr(ai, "_keychain", reject)
    monkeypatch.setattr(ai, "_request", reject)


@pytest.fixture
async def client(tmp_path):
    async with running(tmp_path / "test.sqlite3") as session:
        yield session


async def create(client, spec):
    r = await client.post("/api/readings", json=spec)
    assert r.status_code == 200, r.text
    return r.json()


async def test_startup_and_schema(client):
    init = await client.get("/api/start")
    assert init.status_code == 200
    assert "NEVER-IN-RESPONSE" not in init.text
    assert init.headers["cache-control"] == "no-store"
    settings = init.json()["settings"]
    assert settings["provider"] == "openai"
    assert [p["model"] for p in settings["choices"]] == [
        "gpt-6.3-astra",
        "deepseek-v4.1-flash",
        "deepseek-v4.1-flash",
    ]
    assert settings["choices"][2]["api_model"] == "deepseek-flash"
    signs = init.json()["signs"]
    assert len(signs) == 12
    assert (await client.get("/")).status_code == 200
    for name in ["twilight", "twilight-mobile"] + [s["id"] for s in signs]:
        image = await client.get(f"/static/art/{name}.webp")
        assert image.status_code == 200
        assert image.content[:4] == b"RIFF" and image.content[8:12] == b"WEBP"
    assert (await client.get("/api/history")).json() == {"items": [], "total": 0}


@pytest.mark.parametrize(
    ("filename", "kind"),
    [
        ("main.js", "text/javascript"),
        ("settings.js", "text/javascript"),
        ("style.css", "text/css"),
    ],
)
async def test_upgrade_revalidates_modules_and_styles(client, filename, kind):
    url = "/static/" + filename
    response = await client.get(url)
    assert response.status_code == 200
    assert response.headers["content-type"] == kind + "; charset=utf-8"
    assert response.headers["cache-control"] == "no-cache"
    cached = await client.get(url, headers={"if-none-match": response.headers["etag"]})
    assert cached.status_code == 304
    assert cached.headers["cache-control"] == "no-cache"
    assert not cached.content


async def test_records_filters_pagination_favorite(client):
    week = await create(client, WEEK)
    assert week["spec"]["date"] == "2026-12-14"
    assert week["id"] == (await create(client, dict(WEEK, date="2026-12-20")))["id"]
    month = await create(client, dict(WEEK, period="month"))
    assert (await create(client, dict(WEEK, date="2026-12-31", period="month")))[
        "id"
    ] == month["id"]
    profile = await create(client, INFO)
    pair = await create(client, PAIR)
    assert (await client.get("/api/history")).json()["total"] == 4
    assert (await client.get("/api/history?limit=1&offset=1")).json()["items"][0][
        "id"
    ] == profile["id"]
    assert (await client.get("/api/history", params={"q": "天秤"})).json()["total"] == 1
    assert (await client.get("/api/history?kind=horoscope")).json()["total"] == 2
    star = "/api/readings/" + pair["id"] + "/favorite"
    assert (await client.put(star, json={"favorite": True})).json()["favorite"]
    assert (await client.get("/api/history?favorite=true")).json()["items"][0][
        "id"
    ] == pair["id"]
    assert not (await client.put(star, json={"favorite": False})).json()["favorite"]
    assert not (await client.get("/api/history?favorite=true")).json()["items"]
    assert (await client.get("/api/history", params={"q": "%' OR 1=1 --"})).json()[
        "total"
    ] == 0


async def test_restart_cached_insight_sessions_and_cascade(tmp_path, monkeypatch):
    db = tmp_path / "persistent" / "history.sqlite3"
    calls = []

    async def generate(name, model, row, question, override=None):
        calls.append((name, model, question, len(row["messages"])))
        return "我的星座解读" if not question else "回复" + question

    monkeypatch.setattr(ai, "generate", generate)
    async with running(db) as client:
        record = await create(client, WEEK)
        url = "/api/readings/" + record["id"]
        endpoint = url + "/messages"
        r = await client.post(endpoint, json=SERVICE)
        assert len(r.json()["messages"]) == 1
        assert r.json()["messages"][0]["role"] == "insight"
        assert (await client.post(endpoint, json=SERVICE)).json() == r.json()
        assert len(calls) == 1
        last = r.json()["messages"][-1]["id"]
        body = {**SERVICE, "question": "问一次", "last_id": last}
        reply = await client.post(endpoint, json=body)
        assert [m["role"] for m in reply.json()["messages"]] == [
            "insight",
            "user",
            "assistant",
        ]
        assert (await client.post(endpoint, json=body)).status_code == 409
        assert len(calls) == 2
        body["last_id"] = reply.json()["messages"][-1]["id"]
        body["question"] = "那之前呢"
        await client.post(endpoint, json=body)
        assert calls[-1][-1] == 3
        assert (await client.get("/api/history", params={"q": "问一次"})).json()[
            "items"
        ][0]["questions"] == 2
        await client.put(url + "/favorite", json={"favorite": True})
        await client.put(
            "/api/settings",
            json={
                "provider": "deepseek",
                "models": {"deepseek": "deepseek-v4.1-flash"},
            },
        )
    assert b"NEVER-IN-RESPONSE" not in db.read_bytes()
    async with running(db) as other:
        saved = (await other.get(url)).json()
        assert saved["favorite"] and len(saved["messages"]) == 5
        assert (await other.get("/api/start")).json()["settings"][
            "provider"
        ] == "deepseek"
        assert (await create(other, WEEK))["id"] == saved["id"]
        request = await other.request("DELETE", url, json={})
        assert request.status_code == 200
        assert (await other.get(url)).status_code == 404
        assert (await other.post(endpoint, json=body)).status_code == 404
        recreated = await create(other, WEEK)
        assert not recreated["messages"] and recreated["id"] != record["id"]
    db_conn = sqlite3.connect(db)
    try:
        assert db_conn.execute("SELECT COUNT(*) FROM messages").fetchone()[0] == 0
        assert db_conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    finally:
        db_conn.close()


@pytest.mark.parametrize(
    "invalid",
    [
        {"kind": "other", "sign": "leo"},
        dict(INFO, sign="unknown"),
        dict(PAIR, partner="xx"),
        dict(WEEK, date="2026-02-29"),
        dict(WEEK, date="2100-01-01"),
        dict(WEEK, period="year"),
        dict(PAIR, gender="other"),
        dict(INFO, api_key="private"),
        dict(INFO, partner="leo"),
    ],
)
async def test_reject_invalid_body(client, invalid):
    r = await client.post("/api/readings", json=invalid)
    assert r.status_code == 422
    assert "private" not in r.text
    assert not (await client.get("/api/history")).json()["items"]


async def test_origin_json_and_prompt_limits(client):
    assert (
        await client.post(
            "/api/readings", json=INFO, headers={"Origin": "https://unrelated.invalid"}
        )
    ).status_code == 403
    assert (
        await client.post(
            "/api/readings", json=INFO, headers={"Sec-Fetch-Site": "cross-site"}
        )
    ).status_code == 403
    assert (
        await client.get("/api/start", headers={"Host": "outside.invalid"})
    ).status_code == 400
    assert (await client.post("/api/readings", content="hello")).status_code == 415
    assert (
        await client.post("/api/readings", json={"text": "x" * 40000})
    ).status_code == 413
    saved = await create(client, WEEK)
    url = "/api/readings/" + saved["id"] + "/messages"
    for q in ("  ", "x" * 1201):
        assert (
            await client.post(url, json={**SERVICE, "question": q})
        ).status_code == 422
    assert (
        await client.post(url, json={**SERVICE, "model": "other"})
    ).status_code == 409
    assert (
        await client.put(
            "/api/settings",
            json={"provider": "openai", "models": {"openai": "name bad"}},
        )
    ).status_code == 422


async def test_same_thread_is_serialized_and_deleted_never_returns(client, monkeypatch):
    started, release = asyncio.Event(), asyncio.Event()

    async def generate(*args):
        started.set()
        await release.wait()
        return "不应写回已删除的记录"

    monkeypatch.setattr(ai, "generate", generate)
    saved = await create(client, PAIR)
    url = "/api/readings/" + saved["id"]
    first = asyncio.create_task(client.post(url + "/messages", json=SERVICE))
    await asyncio.wait_for(started.wait(), 2)
    try:
        assert (await client.post(url + "/messages", json=SERVICE)).status_code == 409
        assert (await client.request("DELETE", url, json={})).status_code == 200
    finally:
        release.set()
    assert (await first).status_code == 404
    assert (await client.get("/api/history")).json()["total"] == 0


async def test_no_partial_dialogue_after_provider_error(client, monkeypatch):
    saved = await create(client, INFO)
    url = "/api/readings/" + saved["id"]

    async def unavailable(*args):
        raise ai.ServiceError("服务暂时不可用")

    monkeypatch.setattr(ai, "generate", unavailable)
    result = await client.post(
        url + "/messages", json={**SERVICE, "question": "明天呢？"}
    )
    assert result.status_code == 502
    assert (await client.get(url)).json()["messages"] == []

    async def available(*args):
        return "重试成功"

    monkeypatch.setattr(ai, "generate", available)
    result = await client.post(
        url + "/messages", json={**SERVICE, "question": "明天呢？"}
    )
    assert (
        result.status_code == 200
        and result.json()["messages"][-1]["text"] == "重试成功"
    )


async def test_concurrent_create_returns_one_snapshot(client):
    rows = await asyncio.gather(*(create(client, WEEK) for i in range(10)))
    assert len({r["id"] for r in rows}) == 1
    assert (await client.get("/api/history")).json()["total"] == 1


@pytest.mark.parametrize(
    "query", ["2040-03-02", "2040.03.02", "2040/3/2", "2040年3月2日"]
)
async def test_search_includes_matching_periods_across_leap_day(client, query):
    refs = [
        await create(client, dict(WEEK, period=period, date=day))
        for period, day in (
            ("day", "2040-03-02"),
            ("week", "2040-02-29"),
            ("month", "2040-03-26"),
        )
    ]
    await create(client, dict(WEEK, date="2040-03-05"))
    results = (await client.get("/api/history", params={"q": query})).json()
    assert {r["id"] for r in results["items"]} == {r["id"] for r in refs}


@pytest.mark.parametrize("model", ["sk-demo", "SK_value", "opencode-key-example"])
async def test_cannot_save_key_instead_of_model_name(client, model):
    result = await client.put(
        "/api/settings", json={"provider": "openai", "models": {"openai": model}}
    )
    assert result.status_code == 422
    assert model not in result.text
    assert (await client.get("/api/start")).json()["settings"]["choices"][0][
        "model"
    ] == SERVICE["model"]
