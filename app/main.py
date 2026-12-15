"""FastAPI server for the single-owner, loopback-only Star Isle app."""

import asyncio
import os
from contextlib import asynccontextmanager
from datetime import date as Date
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
)
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import ai
from .credentials import Credentials, KeyEdit, SettingsChanged
from .interpret import build
from .sky import date_range, today
from .storage import Conflict, Store
from .vault import NativeVault, VaultError
from .zodiac import INDEX, SIGNS

ROOT = Path(__file__).resolve().parent
STATIC = ROOT / "static"
WEB_TYPES = {".js": "text/javascript", ".css": "text/css"}
Gender = Literal["male", "female", "unspecified"]
Kind = Literal["horoscope", "compatibility", "personality"]
ProviderId = Literal["openai", "opencode", "deepseek"]


def model_identifier(value: str) -> str:
    if value.lower().startswith(("sk-", "sk_", "opencode-key-")):
        raise ValueError("模型名称不能是 API 密钥")
    return value


ModelName = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=90,
        pattern=r"^[a-zA-Z0-9][a-zA-Z0-9_.:/-]*$",
    ),
    AfterValidator(model_identifier),
]


class Body(BaseModel):
    model_config = ConfigDict(
        extra="forbid", str_strip_whitespace=True, hide_input_in_errors=True
    )


class BaseReading(Body):
    sign: str

    @field_validator("sign", "partner", check_fields=False)
    @classmethod
    def valid_sign(cls, value: str):
        if value not in INDEX:
            raise ValueError("请选择十二星座之一")
        return value


class Horoscope(BaseReading):
    kind: Literal["horoscope"]
    period: Literal["day", "week", "month"]
    date: Date = Field(
        default_factory=today, ge=Date(2000, 1, 1), le=Date(2099, 12, 31)
    )


class Pair(BaseReading):
    kind: Literal["compatibility"]
    partner: str
    gender: Gender = "unspecified"
    partner_gender: Gender = "unspecified"


class Portrait(BaseReading):
    kind: Literal["personality"]


class Versioned(Body):
    revision: str | None = Field(default=None, pattern=r"^[0-9a-f]{32}$")


class Preferences(Versioned):
    provider: ProviderId
    models: dict[ProviderId, ModelName]
    credentials: dict[ProviderId, KeyEdit] = Field(default_factory=dict)


class ModelCheck(Versioned):
    provider: ProviderId
    model: ModelName
    credential: KeyEdit | None = None


class Favorite(Body):
    favorite: bool


class Prompt(Versioned):
    question: str | None = Field(default=None, min_length=1, max_length=1200)
    last_id: int = Field(default=0, ge=0)
    provider: ProviderId
    model: ModelName


def existing(row):
    if not row:
        raise HTTPException(404, "没有找到这份记录，可能已经被删除。")
    return row


def create_app(path: Path | None = None, *, vault: NativeVault | None = None):
    store = Store(
        path or Path(os.getenv("XINGYU_DB", ROOT.parent / "data" / "xingyu.sqlite3"))
    )
    pending = set()
    keys = Credentials(store, vault)

    @asynccontextmanager
    async def lifespan(app):
        store.init()
        try:
            yield
        finally:
            keys.forget_session()

    app = FastAPI(
        title="星屿", version="1.1.0", lifespan=lifespan, docs_url=None, redoc_url=None
    )
    app.state.store = store
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])

    @app.middleware("http")
    async def local_only(request: Request, call_next):
        if request.url.path.startswith("/api/"):
            # A foreign page must not initiate paid calls or inspect a local record.
            if request.headers.get("sec-fetch-site", "same-origin") not in (
                "same-origin",
                "none",
            ):
                return JSONResponse({"detail": "请从本机页面访问。"}, status_code=403)
            if request.headers.get("origin") not in (
                None,
                str(request.base_url).rstrip("/"),
            ):
                return JSONResponse({"detail": "请求来源不一致。"}, status_code=403)
            if request.method not in ("GET", "HEAD"):
                if (
                    request.headers.get("content-type", "")
                    .split(";")[0]
                    .strip()
                    .lower()
                    != "application/json"
                ):
                    return JSONResponse({"detail": "请发送 JSON。"}, status_code=415)
                if len(await request.body()) > 32768:
                    return JSONResponse({"detail": "提交的内容过长。"}, status_code=413)
        response = await call_next(request)
        if not request.url.path.startswith("/static/"):
            response.headers["Cache-Control"] = "no-store"
        elif media_type := WEB_TYPES.get(Path(request.url.path).suffix):
            # Windows file associations can override MIME types. ES modules
            # require a JavaScript media type, and local upgrades keep the URLs.
            response.headers["Cache-Control"] = "no-cache"
            if response.status_code in (200, 206):
                response.headers["Content-Type"] = media_type + "; charset=utf-8"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; "
            "connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
        )
        return response

    @app.exception_handler(RequestValidationError)
    async def failed_validation(request, exc):
        if request.url.path.startswith("/api/settings"):
            return JSONResponse(
                {"detail": "请检查模型名称和密钥格式。密钥中不能含空格或换行。"},
                status_code=422,
            )
        return JSONResponse(
            {"detail": "输入有误，请检查日期、星座、模型名称或提问长度。"},
            status_code=422,
        )

    @app.exception_handler(ai.ServiceError)
    async def failed_ai(request, exc):
        return JSONResponse({"detail": str(exc)}, status_code=502)

    @app.exception_handler(VaultError)
    async def failed_credential(request, exc):
        return JSONResponse({"detail": str(exc)}, status_code=400)

    @app.exception_handler(SettingsChanged)
    async def stale_settings(request, exc):
        return JSONResponse(
            {"detail": "服务或密钥设置有变动，请重新打开解读设置后再试。"},
            status_code=409,
        )

    @app.get("/api/health")
    def health():
        return {"app": "xingyu", "ready": True}

    @app.get("/api/start")
    def home():
        return {
            "today": today().isoformat(),
            "signs": [s.public() for s in SIGNS],
            "settings": keys.public(),
        }

    @app.get("/api/settings")
    def get_settings():
        return keys.public()

    @app.put("/api/settings")
    def change_settings(settings: Preferences):
        return keys.save(
            settings.provider, settings.models, settings.credentials, settings.revision
        )

    @app.post("/api/settings/check")
    async def check_model(entry: ModelCheck):
        key = await asyncio.to_thread(
            keys.resolve, entry.provider, entry.revision, edit=entry.credential
        )
        return await ai.check(entry.provider, entry.model, key)

    @app.post("/api/readings")
    def create(
        data: Annotated[Horoscope | Pair | Portrait, Field(discriminator="kind")],
    ):
        spec = data.model_dump(mode="json")
        if isinstance(data, Horoscope):
            # One thread for each calendar period regardless of which day opened it.
            first, _ = date_range(data.period, data.date)
            spec["date"] = max(first, Date(2000, 1, 1)).isoformat()
        return existing(store.create_or_recall(spec, build))

    @app.get("/api/history")
    def history(
        kind: Kind | None = None,
        q: str = Query("", max_length=100),
        favorite: bool = False,
        limit: int = Query(15, ge=1, le=60),
        offset: int = Query(0, ge=0, le=1000000),
    ):
        return store.history(kind, q.strip(), favorite, offset, limit)

    @app.get("/api/readings/{key}")
    def recall(key: str):
        return existing(store.read(key))

    @app.put("/api/readings/{key}/favorite")
    def favorite(key: str, data: Favorite):
        existing(store.star(key, data.favorite))
        return {"favorite": data.favorite}

    @app.delete("/api/readings/{key}")
    def delete(key: str):
        existing(store.delete(key))
        return {"deleted": True}

    @app.post("/api/readings/{key}/messages")
    async def ask(key: str, data: Prompt):
        record = existing(store.read(key))
        thread = record["messages"]
        if data.question is None and any(
            m["role"] == "insight"
            and m["provider"] == data.provider
            and m["model"] == data.model
            for m in thread
        ):
            return record
        if data.last_id != (thread[-1]["id"] if thread else 0):
            raise HTTPException(409, "这份记录有新消息，请刷新后继续。")
        if key in pending:
            raise HTTPException(409, "这份解读正在生成中，请稍等。")
        if len(pending) >= 3:
            raise HTTPException(429, "已有多份解读正在生成，请稍后再试。")
        pending.add(key)
        try:
            active, model = data.provider, data.model
            override = await asyncio.to_thread(
                keys.resolve, active, data.revision, model=model
            )
            response = await ai.generate(active, model, record, data.question, override)
            return existing(
                store.add_turn(
                    key, data.question, response, active, model, data.last_id
                )
            )
        except Conflict:
            raise HTTPException(409, "对话已在另一个页面更新，请刷新后查看。") from None
        finally:
            pending.discard(key)

    @app.get("/")
    def main_page():
        return FileResponse(STATIC / "index.html")

    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    return app


app = create_app()
