"""Per-application manual overrides, with write-only credential updates."""

import sqlite3
from threading import RLock
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, SecretStr, field_validator, model_validator

from . import ai
from .storage import Store
from .vault import NativeVault, VaultError


class KeyEdit(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    mode: Literal["auto", "session", "remember"]
    value: SecretStr | None = None

    @field_validator("value")
    @classmethod
    def validate_secret(cls, value):
        if value is None:
            return None
        raw = value.get_secret_value().strip()
        if not ai.valid_key(raw):
            raise ValueError("密钥格式无效")
        return SecretStr(raw)

    @model_validator(mode="after")
    def no_key_in_auto(self):
        if self.mode == "auto" and self.value is not None:
            raise ValueError("恢复自动读取时不能提供密钥")
        return self


class SettingsChanged(Exception):
    pass


class Credentials:
    def __init__(self, store: Store, vault: NativeVault | None = None):
        self.store = store
        self.vault = vault if vault is not None else NativeVault()
        self._lock = RLock()
        self._session: dict[str, SecretStr] = {}
        self._revision = uuid4().hex

    def forget_session(self):
        with self._lock:
            self._session.clear()
            self._revision = uuid4().hex

    def _require_current(self, revision: str | None):
        if revision is not None and revision != self._revision:
            raise SettingsChanged

    def public(self) -> dict:
        with self._lock:
            prefs = self.store.preferences()
            slots = prefs.get("key_slots", {})
            result = ai.settings_for(prefs)
            result.update(vault=self.vault.kind, revision=self._revision)
            for choice in result["choices"]:
                name = choice["id"]
                choice["auto_source"] = choice["source"]
                if name in self._session:
                    choice["source"] = "session"
                elif name in slots:
                    choice["source"] = "remember"
            if prefs.get("retired_slots"):
                result["notice"] = (
                    "新设置已生效。系统未能移除旧的星屿凭据，"
                    "请检查系统权限后再次保存设置以重试。"
                )
            return result

    def _manual(self, name: str, slots: dict) -> SecretStr | None:
        if name in self._session:
            return self._session[name]
        if name in slots:
            # Never fall back to a different, possibly billable account on failure.
            return self.vault.read(name, slots[name])
        return None

    def resolve(
        self,
        name: str,
        revision: str | None,
        *,
        model: str | None = None,
        edit: KeyEdit | None = None,
    ) -> SecretStr | None:
        """None explicitly delegates to the automatic source. Checks never write."""
        with self._lock:
            self._require_current(revision)
            prefs = self.store.preferences()
            if model is not None:
                active = prefs.get("provider", "openai")
                selected = prefs.get("models", {}).get(
                    active, ai.PROVIDERS[active].default
                )
                if (name, model) != (active, selected):
                    raise SettingsChanged
            if edit:
                if edit.mode == "auto":
                    return None
                if edit.value is not None:
                    return edit.value
            current = self._manual(name, prefs.get("key_slots", {}))
            if edit and current is None:
                raise VaultError("请先填写这个服务的 API 密钥。")
            return current

    def _remove(self, retired: dict):
        remaining = {}
        for slot, name in retired.items():
            try:
                self.vault.remove(name, slot)
            except VaultError:
                remaining[slot] = name
        return remaining

    def save(
        self,
        provider: str,
        models: dict,
        edits: dict[str, KeyEdit],
        revision: str | None,
    ) -> dict:
        with self._lock:
            self._require_current(revision)
            previous = self.store.preferences()
            slots = dict(previous.get("key_slots", {}))
            retired = dict(previous.get("retired_slots", {}))
            staged: dict[str, str] = {}
            session = dict(self._session)
            try:
                for name, edit in edits.items():
                    value = self.resolve(name, revision, edit=edit)
                    if (
                        value is not None
                        and value.get_secret_value() in models.values()
                    ):
                        raise VaultError("模型标识中不能填写 API 密钥。")
                    old = slots.pop(name, None)
                    if old:
                        retired[old] = name
                    session.pop(name, None)
                    if edit.mode == "remember":
                        if not self.vault.kind:
                            raise VaultError("当前系统仅支持本次运行，取消勾选后再试。")
                        slot = self.vault.write(name, value)
                        staged[slot] = name
                        slots[name] = slot
                    elif edit.mode == "session":
                        session[name] = value

                # Persist only non-secret fields and OS reference IDs. Never dump the request.
                self.store.update_preferences(
                    {
                        "provider": provider,
                        "models": models,
                        "key_slots": slots,
                        "retired_slots": retired,
                    }
                )
            except Exception as exc:
                self._remove(staged)
                if isinstance(exc, sqlite3.Error):
                    raise VaultError("设置保存失败，请检查本机数据库后重试。") from None
                raise
            self._session = session
            self._revision = uuid4().hex
            if retired:
                # Commit the new pointers before removing old items. Failed removal
                # is visible in the UI and retried on the next save.
                remaining = self._remove(retired)
                try:
                    self.store.update_preferences({"retired_slots": remaining})
                except sqlite3.Error:
                    pass
            return self.public()
