# 星屿本机部署

在用户指定的工作目录中操作。启动入口与 `pyproject.toml` 位于同一目录。如果尚未取得项目，可从 [发布页](https://github.com/GPIOX/xingyu/releases/latest) 下载 `xingyu.zip` 和 `SHA256SUMS.txt`，验证校验值并解压到新目录。也可以用 `git clone https://github.com/GPIOX/xingyu.git` 获取源码。

## 快速部署

- Windows PowerShell 运行 `.\Start-Xingyu.cmd --background`。
- macOS 或 Linux 运行 `bash ./start.sh --background`。
- 如需仅安装和检查环境，把 `--background` 换成 `--check`。启动器负责 uv、Python 3.12、虚拟环境和锁定依赖，不需要全局 pip 或 Node.js。
- 默认监听 `127.0.0.1:8730`。检查 `GET /api/health` 返回 HTTP 200、`app` 等于 `xingyu`、`ready` 为 true，并确认 `GET /` 能打开。若有其他应用占用端口，可追加 `--port 8733` 并改查新端口。保留已有应用进程。
- 使用后台模式时，向用户返回准确的本机 URL、新进程 PID 和停止方式。如果运行工具会在退出时回收子进程，请使用该工具提供的持久终端会话，改为前台 `--no-browser`，并在返回前复核健康检查。
- 前台服务按 Ctrl+C 停止。停止后台服务前核实 PID 和命令行，Windows 使用 `Stop-Process -Id <PID>`，macOS 或 Linux 使用 `kill <PID>`。

## 数据与检查

- 升级时保留 `data/`。项目默认只供本机使用。安装、首页和健康检查不需要配置模型或发出推理请求。
- 不打印密钥、请求授权头或数据库内容。不要将本机配置、凭据、对话、缓存或虚拟环境放进分发文件。
- 修改后可运行 `uv run --frozen pytest -q`、`uv run --frozen ruff check app tests scripts` 和 `uv run --frozen ruff format --check app tests scripts`。离线测试不调用外部模型。
- 如需验证启动器，`python tests/check_startup.py --bootstrap` 使用临时项目和独立缓存，会联网下载运行环境，不读取原有占卜记录。发布步骤见 [README](README.md#开发和验证)。
