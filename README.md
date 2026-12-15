# 星屿 ASTRIA

在本机看十二星座的日运、周运与月运，读一份配对解析，或打开旧记录接着聊。基础解读在本机完成，无需账号或 API 密钥。可选的 AI 详解支持 OpenAI、OpenCode 和 DeepSeek。

**[下载完整安装包](https://github.com/GPIOX/xingyu/releases/latest/download/xingyu.zip)** · [校验文件](https://github.com/GPIOX/xingyu/releases/latest/download/SHA256SUMS.txt) · [发行记录](https://github.com/GPIOX/xingyu/releases) · [给 Codex 等 Agent 的部署说明](#agent)

![星屿首页，十二个星座与日期切换](docs/首页预览.png)

[每日运势示例](docs/运势解析.png) · [星座配对](docs/配对预览.png) · [手机排版](docs/手机预览.png) · [AI 设置](docs/AI设置.png) · [验证记录](docs/验证记录.md)

## 一键启动

1. 下载上方的 `xingyu.zip`，完整解压到自己有写入权限的文件夹。Windows 可右键选择「全部解压」。不要在压缩包预览窗口里直接运行。
2. 进入 `xingyu` 文件夹，按下表启动。首次安装需要联网，之后可离线使用基础功能。
3. 等浏览器打开 [星屿首页](http://127.0.0.1:8730/)。保持终端窗口开启，按 **Ctrl + C** 停止。再次双击会尝试复用正在运行的服务。

| 平台 | 启动方式 |
| --- | --- |
| Windows 10 / 11，x64 或 ARM64 | 双击 [启动星屿.cmd](启动星屿.cmd)，英文入口为 [Start-Xingyu.cmd](Start-Xingyu.cmd) |
| macOS，Apple 芯片或 Intel | 双击 [启动星屿.command](启动星屿.command)。如解压工具没有保留执行权限，在目录中运行 `bash ./start.sh` |
| Linux，使用 glibc 的 x64 或 ARM64 | 在项目目录中运行 `bash ./start.sh` |

启动器先查找可用的 uv，缺少或版本低于 0.12.2 时，从 [Astral 的 uv 官方发行页](https://github.com/astral-sh/uv/releases/tag/0.13.15) 下载对应架构的工具。[校验表](scripts/uv-checksums.txt)分别锁定下载包和可执行文件的 SHA-256。校验通过才会使用项目内的 `.local/uv/`。启动器不写系统 PATH，也不需要管理员权限。

随后 uv 会查找 Python 3.12，必要时自动安装到当前用户的 uv 管理目录，创建或复用 `.venv`，按 `uv.lock` 补齐运行依赖。Windows 使用系统自带的 Windows PowerShell 5.1，仅为本次进程设置脚本执行策略。macOS 和 Linux 的自动下载需要 Bash、curl、tar 及 SHA-256 校验工具。没有 Node.js 依赖。

<a id="agent"></a>
## 让 Codex 等 Agent 一键部署

把以下一段原样发给有本机终端权限的 Agent 即可。已有项目目录时请直接在该目录内操作。

```text
请在本机部署并启动 https://github.com/GPIOX/xingyu 。若已打开星屿项目就复用它，否则下载 https://github.com/GPIOX/xingyu/releases/latest/download/xingyu.zip 和同一发行版的 SHA256SUMS.txt，核对 SHA-256 后解压到空目录。进入包含 pyproject.toml 的项目根目录。Windows 运行 .\Start-Xingyu.cmd --background，macOS 或 Linux 运行 bash ./start.sh --background。持续检查 http://127.0.0.1:8730/api/health，确认 app 为 xingyu 且 ready 为 true，再确认首页可访问。若端口被其他应用占用，保留原进程并用 --port 8733 重试，检查相应端口。最后告诉我访问地址、是否复用旧服务及如何停止。保留已有 data 目录，不读取或输出密钥，不调用付费模型，不开放公网端口。
```

在已解压的项目根目录里，只需执行当前系统对应的一条命令。

**Windows PowerShell**

```powershell
.\Start-Xingyu.cmd --background
```

**macOS 和 Linux**

```sh
bash ./start.sh --background
```

后台启动会等待本地健康检查通过，打印访问地址和新进程的 PID。复用已有服务时会提示已在运行。需要关闭后台服务时，先确认 PID 对应本项目的 `python -m app.launch`，再用 Windows 的 `Stop-Process -Id <PID>` 或 macOS、Linux 的 `kill <PID>`。更多操作见 [AGENTS.md](AGENTS.md)。

| 可选参数 | 用途 |
| --- | --- |
| `--check` | 安装缺失组件并检查运行环境后退出，不创建占卜记录 |
| `--no-browser` | 前台运行，不自动打开网页 |
| `--background` | 后台运行，不自动打开网页，启动成功后返回 |
| `--port 8733` | 使用指定端口，可与前两种运行方式组合 |

## 启动问题

- **无法下载**　核对 GitHub、Python 下载站和 PyPI 的网络连接。可按 [uv 官方说明](https://docs.astral.sh/uv/getting-started/installation/)手动安装 uv，再运行启动脚本。已装 uv 时也可以直接用 `uv run --frozen --no-dev --python 3.12 python -m app.launch`。
- **校验失败**　停止使用该下载文件，重新下载官方发行包并核对校验值。不要跳过校验。确认是项目内的缓存损坏时，可以先把 `.local/uv/` 移走再启动。
- **启动后网页打不开**　检查终端提示和 [健康检查](http://127.0.0.1:8730/api/health)。若使用其他端口，链接也要改成该端口。去掉 `--background` 可查看启动错误。
- **更新或换机**　先停服务并备份 `data/`。新版解压到新目录后，只迁入备份的 `data/`，让启动器重建环境。系统凭据需在新设备单独设置。


## 怎么玩

- **星座运势**　用日期两侧的箭头翻页，或点日期直接选择。支持日、周、月三种周期，周一为一周的开始。点星座进入综合、感情、事业和财运解读，可在报告上方直接切换周期。展开「星象依据」可看位置和计算时间。
- **按生日查询**　首页十二张卡片下方有入口。只选公历月、日即可，生日不会上传或保存。交界日可能随出生年份和时刻变化。
- **星座配对**　点两张插画分别选星座。可以选女生、男生或不限，也可以交换双方。解读包括吸引点、各自的优势和盲点、常见分歧和对话示例。
- **星座图鉴**　从星座的元素、模式和守护星读到性格、亲密关系和协作习惯。
- **占卜记录**　查看过的基础报告自动保存。同一星座、同一周期共用一条记录。配对保留双方顺序与称呼。可搜索、按类型筛选、收藏和删除。输入完整日期（如 `2026-12-15`、`2026/12/15` 或 `2026年12月15日`）会同时匹配当天创建或更新的记录，以及涵盖这一天的日运、周运和月运。打开旧记录后能接着追问。
- **AI 深度解析**　进入报告，点「AI 深度解析」跳至解读区，再点「生成深度解析」。同一记录、服务和模型会复用已保存的详解。也可以直接追问。点击建议问题将其放入输入框，编辑后再发送。回车发送，Shift + 回车换行。
- **复制**　复制基础解读和已生成的 AI 详解，排除私人追问。剪贴板不可用时可在弹窗里手动复制。

## AI 服务和密钥

点网页右上角的齿轮，或在解读下方点当前服务名，即可打开[解读设置](docs/AI设置.png)。示例截图使用离线演示数据。三家服务的密钥和模型分别管理。

1. **自动读取**　没有手动密钥时，先查对应服务的环境变量，再查 macOS 钥匙串或 Windows 凭据管理器。检测到的来源显示在服务卡片上。无需手动填写时，密钥框留空即可。
2. **手动填写或更换**　选择服务，把新密钥粘贴进「API 密钥」框。眼睛按钮只能显示本次输入的内容。切换服务后，各自的草稿会保留到这次弹窗关闭。点「检查模型」可先用当前输入验证模型列表，检查不会修改已保存的设置，也不会生成付费解读。检查成功不代表账户一定有推理额度。
3. **选择保留时间**　默认只在本次服务运行期间保留手动密钥。刷新页面不会清空它，停止服务后清空。勾选「在这台电脑上记住」可在重启后继续使用。[查看手动填写示例](docs/手动填写.png)
4. **保存**　点「保存设置」一次应用所有标记为「待保存」的改动，当前选中的服务用于后续请求。留空不会覆盖已设置的密钥。换模型或密钥不会重新生成旧报告。关闭弹窗放弃尚未保存的输入。
5. **恢复自动读取**　选择需要恢复的服务，点「恢复自动读取」，再点「保存设置」。只清除星屿自己保存的手动密钥，原有系统条目和环境变量保持不变。要把已记住的密钥改为临时使用，取消勾选并保存即可。
6. **第一次追问**　没有可用密钥时可以先写问题，打开设置填好密钥。草稿仍在原处，确认内容后再发送。其他标签页更改设置时，请重新打开设置核对服务后继续。

系统存储通过 [Python keyring](https://keyring.readthedocs.io/en/latest/) 的原生后端完成。选择记住后，星屿会在 macOS 钥匙串或 [Windows 凭据管理器](https://learn.microsoft.com/en-us/windows/win32/api/wincred/nf-wincred-credwritew) 中建立独立的 `Xingyu/服务名/随机编号` 条目。Windows 写入使用本机持久化范围。其他平台可以用临时手动密钥或环境变量。系统拒绝写入时会提示，可取消勾选后再保存，不会自动改存明文文件。

### 默认模型与自动读取名称

| 服务 | 页面默认模型 | 发给服务的模型标识 | 系统通用凭据名称 | 环境变量 |
| --- | --- | --- | --- | --- |
| OpenAI（默认） | `gpt-6.3-astra` | `gpt-6.3-astra` | `OpenAI-API-Key` | `OPENAI_API_KEY` |
| OpenCode Go | `deepseek-v4.1-flash` | `deepseek-v4.1-flash` | `OpenCode-API-Key` | `OPENCODE_API_KEY` |
| DeepSeek | `deepseek-v4.1-flash` | `deepseek-flash` | `DeepSeek-API-Key` | `DEEPSEEK_API_KEY` |

- 如需使用其他自动读取名称，启动前可设置 `OPENAI_KEYCHAIN_SERVICE`、`OPENCODE_KEYCHAIN_SERVICE` 或 `DEEPSEEK_KEYCHAIN_SERVICE`。修改启动环境变量后需要重启星屿。原有系统条目只读，若系统弹出授权窗口，请核对服务名。
- OpenAI 走 [Responses API](https://developers.openai.com/api/docs/quickstart)，发送 `store: false`。DeepSeek 的 V4.1 Flash 直连使用[文档中的 `deepseek-flash`](https://api-docs.deepseek.com/)，页面保留版本名。服务商可能更新别名指向。
- [OpenCode Go](https://opencode.ai/docs/console/go/) 和普通 [Console](https://opencode.ai/docs/console/api/inference/) 按量端点独立计费。OpenCode 默认走 Go 入口，按每份记录使用稳定的会话标识，客户端名如实标识为 Xingyu-Local-Horoscope。Go 主要面向编程助手，使用请遵循服务商约定。如需按量模式，启动前设置环境变量 `OPENCODE_PLAN` 为 `console`。macOS 终端使用 `export OPENCODE_PLAN=console`，Windows PowerShell 使用 `$env:OPENCODE_PLAN='console'`。然后在同一个终端运行 `uv run --frozen python -m app.launch`。网站不会自动切换到其他计费入口。
- AI 生成和追问可能扣费或消耗订阅额度。基础报告不调用模型。发送追问会将当前报告、对应的详解和最近最多六轮对话发给当次选择的服务。换服务后，之前在这条记录中说过的话也可能作为上下文发送。避免写入真实姓名、联系方式、密码等隐私信息。
- 模型失败时保留本地报告和当前页面上的问题草稿。连接建立失败最多额外尝试一次。已发送的请求超时后，需要手动重试，避免重复计费。

## 数据位置

- 数据库默认为 `data/xingyu.sqlite3`，可在启动前设置 `XINGYU_DB` 改路径。表 `readings` 保存解读快照，`messages` 保存 AI 详解和问答，`settings` 保存服务、模型名和系统凭据的随机引用编号。密钥框中的值不会写入 SQLite、浏览器本地存储、源码或运行日志。星屿不向网页返回已保存的密钥。
- 数据库采用 SQLite WAL，默认未加密。备份时请先停止服务，再复制整个 `data/` 目录。恢复时也先停止服务并另存当前目录。删除一份记录会连同这份记录的所有对话一起删除。密钥随设备单独管理，复制数据库不会复制密钥。换机后可以重新填写密钥或恢复自动读取。若打算移除整个项目，需要先在原设备上为已记住的服务恢复自动读取，以清理相应系统条目。
- 启动器只监听 `127.0.0.1`。站点供单人在本机使用，没有账号系统，勿暴露在公网。手机尺寸是响应式排版预览，其他设备无法直接访问本机的回环地址。
- 更多内容见[资料与解读方法](docs/解读方法.md)和[插画与提示词](docs/插画与提示词.md)。

## 开发和验证

```sh
uv sync --frozen
uv run pytest -q
uv run ruff check app tests scripts
uv run ruff format --check app tests scripts
```

以上测试不调用真实 AI，也不读写系统凭据。用 `uv run python -m tests.check_calendar` 可以离线检查 2000 至 2099 年的全部日、周、月报告和配对组合。

可选的原生凭据测试使用 `uv run python -m tests.check_native_vault`。此命令会在本机系统凭据存储中写入、读取、更换并删除随机测试条目，使用临时数据库，不访问原有密钥或外部服务。

可选的浏览器回归测试需要 Node 与 Playwright。测试脚本使用独立的临时 SQLite 文件，拦截模型调用，覆盖 17 种视口、闰年和跨年、配对、模型切换、失败恢复、对话和记录。

```sh
npm install --no-save --no-package-lock playwright
npx playwright install chromium webkit firefox
node tests/browser.cjs chromium
node tests/browser.cjs webkit
node tests/browser.cjs firefox
```

运行网站无需 Node 或前端打包。后端入口是 `app/main.py`，本地计算见 `app/sky.py`、`app/interpret.py`、`app/practice.py`、`app/relating.py` 和 `app/zodiac.py`，SQLite 和模型请求分别在 `app/storage.py` 与 `app/ai.py`。手动密钥管理在 `app/credentials.py`，系统凭据操作在 `app/vault.py`，设置界面在 `app/static/settings.js`。


### 启动器与发布包自检

```sh
uv run --frozen python tests/check_startup.py --bootstrap
uv run --frozen python scripts/package.py --check
uv run --frozen python scripts/package.py
```

第一条命令会联网下载工具、Python 与依赖，在临时目录中验证首次安装、离线复用和数据重启回读，不触碰现有占卜记录。后两条命令只使用 [发布文件清单](scripts/package.py) 内的文件，生成 `dist/xingyu.zip` 和 `dist/SHA256SUMS.txt`。清单外的个人目录、历史数据库、虚拟环境、环境文件和旧压缩包不会自动加入。

发布前还应在干净目录中复核完整文件清单，用密钥扫描工具检查源码、提交历史和 ZIP，人工查看预览图。程序中的通用格式检查不能替代人工审核。

用 PowerShell 的 `Get-FileHash .\xingyu.zip -Algorithm SHA256` 或 macOS、Linux 的 `shasum -a 256 xingyu.zip` 核对[发行校验值](https://github.com/GPIOX/xingyu/releases/latest/download/SHA256SUMS.txt)。Linux 也可运行 `sha256sum -c SHA256SUMS.txt`。

星座内容仅供娱乐与自我探索。字体授权文本见 [Cinzel](app/static/fonts/Cinzel-OFL.txt) 和 [Noto Serif SC](app/static/fonts/NotoSerifSC-OFL.txt)。
