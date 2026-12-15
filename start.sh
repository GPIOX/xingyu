#!/usr/bin/env bash
# macOS and GNU/Linux. Install missing tools locally and run the locked project.
set -euo pipefail
umask 077
cd -- "$(dirname -- "$0")"
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
export UV_PROJECT_ENVIRONMENT="$PWD/.venv"
fail() { printf '星屿无法启动。%s\n' "$1" >&2; exit 1; }

for item in pyproject.toml uv.lock .python-version app/launch.py scripts/uv-checksums.txt; do
    [[ -f "$item" ]] || fail '缺少项目文件，请先解压完整的 ZIP。'
done

supported_uv() {
    local version
    version=$("$1" --version 2>/dev/null) || return 1
    [[ "$version" =~ ^uv[[:space:]]+([0-9]+)\.([0-9]+)\.([0-9]+) ]] || return 1
    (( BASH_REMATCH[1] > 0 || BASH_REMATCH[2] > 12 || (BASH_REMATCH[2] == 12 && BASH_REMATCH[3] >= 2) ))
}

sha256() {
    if command -v sha256sum >/dev/null; then sha256sum < "$1" | awk '{print $1}'
    else shasum -a 256 < "$1" | awk '{print $1}'; fi
}

uv_path=$(type -P uv || true)
if [[ "${XINGYU_USE_LOCAL_UV:-}" == 1 || -z "$uv_path" ]] || ! supported_uv "$uv_path"; then
    case "$(uname -m)" in
        x86_64|amd64) arch=x86_64 ;;
        arm64|aarch64) arch=aarch64 ;;
        *) fail '当前架构请先手动安装 uv。' ;;
    esac
    case "$(uname -s)" in
        Darwin) target="$arch-apple-darwin" ;;
        Linux) target="$arch-unknown-linux-gnu" ;;
        *) fail '请按 README 手动安装 uv。' ;;
    esac
    list=scripts/uv-checksums.txt
    version=$(head -n 1 "$list")
    archive_hash=$(awk -v t="$target" '$1 == t {print $2}' "$list")
    binary_hash=$(awk -v t="$target" '$1 == t {print $3}' "$list")
    [[ "$version" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ && "$archive_hash" =~ ^[0-9a-f]{64}$ && "$binary_hash" =~ ^[0-9a-f]{64}$ ]] || fail '校验表不完整。'
    folder="$PWD/.local/uv/$version/$target"
    uv_path="$folder/uv"
    if [[ ! -f "$uv_path" ]]; then
        mkdir -p "$folder"
        work=$(mktemp -d "$folder/download.XXXXXXXX")
        clean_download() { rm -f -- "$work/uv.tar.gz" "$work/uv"; rmdir -- "$work"; }
        trap clean_download EXIT
        printf '正在从官方发行页下载 uv %s…\n' "$version"
        curl -qfsSL --retry 2 --proto '=https' --proto-redir '=https' --connect-timeout 15 --max-time 150 \
            "https://github.com/astral-sh/uv/releases/download/$version/uv-$target.tar.gz" \
            -o "$work/uv.tar.gz" || fail '请检查网络或按 README 手动安装 uv。'
        [[ $(sha256 "$work/uv.tar.gz") == "$archive_hash" ]] || fail '压缩包校验失败。'
        tar -xOzf "$work/uv.tar.gz" "uv-$target/uv" > "$work/uv"
        [[ $(sha256 "$work/uv") == "$binary_hash" ]] || fail 'uv 校验失败。'
        chmod 700 "$work/uv"
        mv -n "$work/uv" "$uv_path"
        clean_download
        trap - EXIT
    fi
    [[ -x "$uv_path" && $(sha256 "$uv_path") == "$binary_hash" ]] || fail '本地 uv 校验失败，请移走项目内的 .local/uv 后重试。'
fi
printf '正在检查 Python 3.12 和项目依赖，首次运行会下载缺少的组件…\n'
"$uv_path" sync --frozen --python 3.12 --no-dev --inexact || fail '请检查网络、磁盘空间和目录权限。'
exec "$UV_PROJECT_ENVIRONMENT/bin/python" -m app.launch "$@"
