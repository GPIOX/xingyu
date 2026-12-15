"""Explicit native backends only. Never write to an auto-discovered credential."""

import re
import sys
from contextlib import contextmanager, suppress
from uuid import uuid4

from pydantic import SecretStr

ACCOUNT = "api-key"
PLATFORM_STORES = {"darwin": "macos", "win32": "windows"}


class VaultError(Exception):
    """The operating system did not complete a credential operation."""


@contextmanager
def _guard(message: str):
    # Native errors vary by platform and can contain sensitive input. Only a
    # pre-written, non-sensitive message may cross this boundary.
    try:
        yield
    except Exception:  # noqa: BLE001
        raise VaultError(message) from None


def _native_backend():
    if sys.platform == "darwin":
        from keyring.backends.macOS import Keyring

        return Keyring()
    if sys.platform == "win32":
        from keyring.backends.Windows import WinVaultKeyring

        backend = WinVaultKeyring()
        backend.persist = "local machine"
        return backend
    raise VaultError("这台设备不支持系统凭据存储，可先选择仅本次运行。")


def windows_automatic(service: str) -> str | None:
    """Optional read-only Windows generic credential named by the provider."""
    if sys.platform != "win32":
        return None
    with suppress(VaultError), _guard("无法读取 Windows 凭据。"):
        return _native_backend().get_password(service, None) or None
    return None


class NativeVault:
    """Each new value gets a unique target. The DB keeps the random reference."""

    def __init__(self):
        self.kind = PLATFORM_STORES.get(sys.platform)

    @staticmethod
    def target(provider: str, slot: str) -> str:
        if provider not in ("openai", "deepseek", "opencode") or not re.fullmatch(
            r"[0-9a-f]{32}", slot
        ):
            raise VaultError("星屿的密钥标记无效，请重新填写。")
        return f"Xingyu/{provider}/{slot}"

    def write(self, provider: str, value: SecretStr) -> str:
        slot = uuid4().hex
        target = self.target(provider, slot)
        try:
            with _guard(
                "无法在系统中记住密钥。请检查凭据存储权限，或取消勾选后再保存。"
            ):
                backend = _native_backend()
                backend.set_password(target, ACCOUNT, value.get_secret_value())
                if backend.get_password(target, ACCOUNT) != value.get_secret_value():
                    raise VaultError()
        except VaultError:
            # Only clean up our newly allocated, uncommitted slot.
            with suppress(VaultError):
                self.remove(provider, slot)
            raise
        return slot

    def read(self, provider: str, slot: str) -> SecretStr:
        target = self.target(provider, slot)
        with _guard("无法读取星屿保存的密钥。请检查系统授权、重新填写或恢复自动读取。"):
            value = _native_backend().get_password(target, ACCOUNT)
            if not value:
                raise VaultError()
            return SecretStr(value)

    def remove(self, provider: str, slot: str):
        target = self.target(provider, slot)
        with _guard("未能移除旧的星屿密钥，请检查系统凭据存储权限。"):
            backend = _native_backend()
            if backend.get_password(target, ACCOUNT) is not None:
                backend.delete_password(target, ACCOUNT)
