"""Allow-list packaging for a clean, reproducible local application bundle."""

import argparse
import hashlib
import io
import re
import stat
import struct
import tempfile
import zipfile
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
SIGN_NAMES = [
    "aquarius",
    "aries",
    "cancer",
    "capricorn",
    "gemini",
    "leo",
    "libra",
    "pisces",
    "sagittarius",
    "scorpio",
    "taurus",
    "virgo",
]
PUBLIC = {
    ".gitattributes",
    ".gitignore",
    ".python-version",
    ".github/workflows/verify.yml",
    "AGENTS.md",
    "README.md",
    "pyproject.toml",
    "uv.lock",
    "启动星屿.command",
    "启动星屿.cmd",
    "Start-Xingyu.cmd",
    "start.sh",
    "scripts/uv-checksums.txt",
    "scripts/start-windows.ps1",
    "scripts/package.py",
    *(
        "app/" + name + ".py"
        for name in [
            "__init__",
            "ai",
            "credentials",
            "interpret",
            "launch",
            "main",
            "practice",
            "relating",
            "sky",
            "storage",
            "vault",
            "zodiac",
        ]
    ),
    *(
        "app/static/" + name
        for name in [
            "icons.js",
            "main.js",
            "reading.js",
            "settings.js",
            "ui.js",
            "views.js",
            "index.html",
            "mark.svg",
            "style.css",
            "art/twilight-mobile.webp",
            "art/twilight.webp",
            "fonts/cinzel.woff2",
            "fonts/serif.woff2",
            "fonts/NotoSerifSC-OFL.txt",
            "fonts/Cinzel-OFL.txt",
        ]
    ),
    *(
        f"app/static/art/{folder}{sign}.webp"
        for sign in SIGN_NAMES
        for folder in ("", "sm/", "md/")
    ),
    *(
        "docs/" + name
        for name in [
            "AI设置.png",
            "手动填写.png",
            "手机预览.png",
            "运势解析.png",
            "配对预览.png",
            "首页预览.png",
            "插画与提示词.md",
            "解读方法.md",
            "验证记录.md",
        ]
    ),
    *(
        "tests/" + name
        for name in [
            "browser.cjs",
            "extra_flows.cjs",
            "check_calendar.py",
            "check_native_vault.py",
            "check_startup.py",
            "test_api.py",
            "test_credentials.py",
            "test_distribution.py",
            "test_providers.py",
            "test_zodiac.py",
            "ui_server.py",
        ]
    ),
}
EXECUTABLES = {"start.sh", "启动星屿.command"}
# Refuse known token formats, absolute home directories and links to private records.
PATTERNS = [
    rb"(?i)\b(?:sk[-_]|opencode-key-|gh[pousr]_|github_pat_)[a-z0-9_-]{16,}",
    rb"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----",
    rb"(?i)\b(?:Bearer|Basic)[ \t]+[a-z0-9_+./=-]{24,}",
    rb"(?i)https?://[^/\s:]+:[^/\s@]+@",
    rb"(?i)(?:/(?:users|home)/[^/\s]+/|[a-z]:[\\/]users[\\/][^\\/\s]+[\\/])",
    rb"(?i)(?:#/reading/|/api/readings/)[0-9a-f]{32}",
    rb"(?im)^\s*(?:export\s+)?(?:OPENAI|DEEPSEEK|OPENCODE)_API_KEY\s*=\s*['\"]?[a-z0-9._/-]{12,}",
]
BINARY = {".png", ".webp", ".woff2"}


def audit_asset(ext, data):
    if ext == ".woff2":
        if (
            data[:4] != b"wOF2"
            or len(data) < 48
            or int.from_bytes(data[8:12], "big") != len(data)
            or any(data[28:48])
        ):
            raise ValueError("Unexpected font contents or metadata")
        return
    if ext == ".webp":
        if not (
            data[:4] == b"RIFF"
            and data[8:16] == b"WEBPVP8 "
            and int.from_bytes(data[4:8], "little") + 8 == len(data)
            and int.from_bytes(data[16:20], "little") + 20 in (len(data), len(data) - 1)
        ):
            raise ValueError("Unexpected WebP contents or metadata")
        return
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError("Invalid PNG")
    i = 8
    chunks = []
    while i + 12 <= len(data):
        size, tag = struct.unpack_from(">I4s", data, i)
        if tag not in (b"IHDR", b"IDAT", b"IEND"):
            raise ValueError("Unreviewed PNG metadata")
        chunks.append(tag)
        i += 12 + size
    if (
        i != len(data)
        or not chunks
        or chunks[0] != b"IHDR"
        or chunks[-1] != b"IEND"
        or b"IDAT" not in chunks
    ):
        raise ValueError("Unexpected PNG layout")


def audit(name, data):
    """Always report a path and a reason. Never echo suspect bytes."""
    if name not in PUBLIC:
        raise ValueError("File is outside the release allow-list")
    ext = PurePosixPath(name).suffix
    if b"SQLite format 3\x00" in data or data.startswith((b"PK\x03\x04", b"MZ")):
        raise ValueError(f"{name} contains a database, nested archive or executable")
    if ext in BINARY:
        audit_asset(ext, data)
    else:
        if b"\x00" in data:
            raise ValueError(f"Unexpected binary contents in {name}")
        data.decode("utf-8-sig")
        if any(re.search(pattern, data) for pattern in PATTERNS):
            raise ValueError(f"Potential secret or private path found in {name}")
        if ext in (".cmd", ".ps1"):
            if ext == ".ps1" and not data.startswith(b"\xef\xbb\xbf"):
                raise ValueError("Windows PowerShell 5.1 needs a UTF-8 BOM here")
            if b"\n" in data.replace(b"\r\n", b""):
                raise ValueError(f"{name} requires CRLF")


def collect(root):
    """Read from disk once. Build the archive from the inspected bytes only."""
    files = {}
    for name in sorted(PUBLIC):
        src = root / name
        if not src.is_file() or src.resolve() != src or src.is_symlink():
            raise ValueError(f"Missing or linked file: {name}")
        data = src.read_bytes()
        audit(name, data)
        files[name] = data
    return files


def pack(files):
    if set(files) != PUBLIC:
        raise ValueError("Unexpected release manifest")
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, data in sorted(files.items()):
            audit(name, data)
            info = zipfile.ZipInfo(f"xingyu/{name}", date_time=(2026, 12, 15, 0, 0, 0))
            info.create_system = 3
            mode = 0o755 if name in EXECUTABLES else 0o644
            info.external_attr = (stat.S_IFREG | mode) << 16
            archive.writestr(
                info, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9
            )
    blob = buffer.getvalue()
    with zipfile.ZipFile(io.BytesIO(blob)) as check:
        if check.testzip() is not None or len(check.namelist()) != len(PUBLIC):
            raise ValueError("Archive verification failed")
        for name, data in files.items():
            if check.read("xingyu/" + name) != data:
                raise ValueError(f"Archive mismatch: {name}")
    return blob


def main():
    parser = argparse.ArgumentParser(
        description="Verify and package the public files only."
    )
    parser.add_argument(
        "--check", action="store_true", help="Only validate source files"
    )
    opts = parser.parse_args()
    files = collect(ROOT)
    print(f"Checked {len(files)} public files.")
    if opts.check:
        return
    blob = pack(files)
    out = ROOT / "dist"
    if out.is_symlink() or out.resolve() != out:
        raise ValueError("Refusing to publish into a linked directory")
    out.mkdir(exist_ok=True)
    digest = hashlib.sha256(blob).hexdigest()
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        for name, payload in (
            ("xingyu.zip", blob),
            ("SHA256SUMS.txt", f"{digest}  xingyu.zip\n".encode("ascii")),
        ):
            item = Path(tmp) / name
            item.write_bytes(payload)
            item.replace(out / name)
    print(f"dist/xingyu.zip  SHA-256 {digest}")


if __name__ == "__main__":
    main()
