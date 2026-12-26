# 本机 Agent 接入、打包精简与新版检查

v0.3.4 默认在安装时完成本机 Agent 接入；下方配置仅用于参考和特殊环境排错。

## 自动接入（v0.3.4）

安装器默认选中自动接入，无需用户编辑配置。Claude Code 和 Codex 的用户级
配置会提前建立；即使客户端以后才安装，首次读取用户配置时也能发现服务。
DeepSeek Harness 会检测 `$DSH_HOME/profiles/*/package.json` 下已初始化的 profile，
为各 profile 的 `cordis.patch.yml` 添加独立 MCP 客户端条目。

DDL Reminder 启动时补查一次。应用运行时（包括留在托盘）监听已支持的 Agent
配置路径，合并短时间内连续发生的变化，只接入受影响的客户端。
完全退出期间安装的 Agent 会在下次启动时检查。
设置页可关闭或恢复监听，也可点击“一键接入 Agent”立即重试。
安装时仍由无窗口程序执行一次接入；覆盖升级会清理该安装拥有的旧版周期任务。
首次注册客户端后，需要其重载配置或打开新会话；客户端原有审批要求仍生效。

配置修改前备份到原文件同目录的 `*.ddl-backup-*`，保留其他 MCP、模型、
凭据、权限及注释。重复检测不会重复添加或覆盖用户主动停用的 Codex 服务。
同名冲突或损坏配置会跳过并记录报告，不覆盖原文件。
安装时的接入报告为 `%APPDATA%/DDL-Reminder/agent-setup.json`，自动接入偏好为
`agent-autoconnect.json`。运行时的接入结果可以在设置页查看。

自动接入配置仅解决本机 MCP 的发现与连接；Agent 本身仍需已登录且模型可用。
不会修改模型供应商、API 密钥或取消工具权限审批。

官方配置依据：

- [Claude Code 用户级 MCP](https://code.claude.com/docs/en/mcp#user-scope)：`~/.claude.json` 的 `mcpServers`。
- [Codex MCP](https://developers.openai.com/codex/mcp)：`~/.codex/config.toml` 的 `mcp_servers`。
- [DeepSeek Harness MCP 客户端](https://github.com/deepseek-ai/deepseek-harness/blob/master/packages/mcp/mcp-client/README.zh.md)：profile patch 内的 `@deepseek-ai/dsh-mcp-client`。

支持标准用户目录，并尊重 `CLAUDE_CONFIG_DIR`、`CODEX_HOME`、`DSH_HOME`。
客户端使用其他账号、容器或 WSL 时，需在其实际运行环境配置可访问的 MCP 入口。

## 本机 MCP 服务

采用官方 MCP Python SDK 1.x（`mcp>=1.28,<2`）的 stdio transport。
提供 `get_local_time`、`create_task`、`list_tasks`、`get_task` 四个工具。
创建时复用 TaskService：标题最多 30 字，日期必须为有效的 YYYY-MM-DD，
时间必须为 00:00–23:59；省略时间默认 23:59。允许创建已经逾期的任务。
接口首版没有编辑、删除、完成任务工具。

安装包将同时包含 `DDL-Reminder.exe` 和 `DDL-Reminder-MCP.exe`，共享
`_internal` 依赖目录，用户不必单独安装 Python。MCP 由 agent 按需启动，
无需先运行桌面程序。不要把图形界面的 exe 配置成 MCP 命令。

支持 stdio MCP 的客户端可使用以下配置，按本机用户名和实际安装路径修改：

```json
{
  "mcpServers": {
    "ddl-reminder": {
      "command": "C:\\Users\\YOUR_NAME\\AppData\\Local\\Programs\\DDL Reminder\\DDL-Reminder-MCP.exe",
      "args": []
    }
  }
}
```

不同客户端的外层配置格式可能不同；核心是 command 指向 MCP exe，args 为空。
该进程按启动它的 Windows 账号访问
`%APPDATA%/DDL-Reminder/tasks.db`，不监听端口。不要为 MCP 使用另一个账号
或重定向 APPDATA，否则会访问另一个用户数据目录。

开发环境安装依赖后，可运行 `ddl-reminder-mcp`，或在仓库设置 PYTHONPATH=src
后执行 `python -m ddl_reminder.mcp_server`。stdout 专用于协议，日志写 stderr。
桌面程序现有 30 秒刷新会读取 MCP 创建的新任务；未运行桌面程序时仅存储任务，
提醒仍由桌面程序负责。SQLite 写锁等待时间为 15 秒，失败会返回工具错误。
收到创建成功结果后不要重复调用；连接中断导致结果不明时应先查询任务避免重复。

## 体积优化

DDL-Reminder.spec 排除未使用的 Qt 模块，并过滤非 QtQuick/QtQml 的 QML 模块、
翻译文件和关联的大型 Qt 运行库。只分发实际使用的 ico，不分发原始大尺寸 PNG。
保留 QtQuick 控件、样式、实现插件和软件 OpenGL 渲染器以兼顾兼容性。
MCP 使用独立 console exe，与 GUI 共用依赖目录。Inno Setup 改为 LZMA2 最大压缩。
升级安装时清理旧 _internal 目录，避免历史依赖残留；用户数据库不在该目录。

MCP SDK 本身会引入新依赖，最终体积需在后续实际构建后测量，不能据配置预估节省值。
后续必须验证所有 QML 窗口、托盘、通知、网络检查和 stdio exe 都可在干净机器运行。

## 新版检测

启动后延迟 3 秒后台检查 GitHub 最新正式版，运行期间每小时检查是否达到间隔，
成功检查后 24 小时内不自动重复请求。发现新版时也显示托盘通知。
设置页支持随时手动检查。网络超时 15 秒，网络异常只展示状态，不阻止任务操作。
使用 packaging.version 按版本语义比较，跳过预发布与开发版。

从 v0.4.0 开始，安装版可在应用内点击“立即更新”。先保存编辑，关闭正在使用
DDL Reminder MCP 的客户端。软件优先选择当前版本对应的二进制差分包。缺少差分包、
差分包更大或本地基础文件不匹配时，使用发布页提供的签名完整更新包。
应用验证 Ed25519 签名后还原文件并逐一校验 SHA-256，再退出并由独立更新器
备份 SQLite、替换程序和重新启动。启动失败时尝试恢复旧程序。
数据库快照位于 `%APPDATA%\DDL-Reminder\backups`，可手动恢复。
没有可用的应用内更新包时可通过浏览器下载普通安装包。

发布前需同步 pyproject.toml、src/ddl_reminder/version.py 和 installer/DDL-Reminder.iss
中的版本；Release 安装包应命名为 DDL-Reminder-Setup-v<版本>.exe。
v0.3.4 及更早版本需要先手动安装一次 v0.4.0 或更高版本。

### 生成签名更新包

保存每次正式发布时 PyInstaller 生成的原始程序目录。以未来从 0.4.0 升级至
0.4.1 为例，先将源码版本更新为 0.4.1，构建新目录，在发布账户下运行：

```powershell
python tools/build_update.py dist/release-v0.4.1/DDL-Reminder --from-build 0.4.0 dist/release-v0.4.0/DDL-Reminder
```

将 installer_dist 下生成的完整和增量 .ddu 文件与安装包一起上传到对应版本的 GitHub Release。
可多次指定 --from-build，给不同旧版生成直达补丁。文件名必须保留。
客户端用 PyNaCl 验证 Ed25519 签名。Windows 发布与测试环境还需安装
`cryptography` 和 `pywin32`，可用 `python -m pip install -e ".[publisher]"`。
签名密钥保存在发布账户的
`%LOCALAPPDATA%\DDL-Reminder-Publisher\signing.dpapi`，由当前用户 DPAPI 保护。
发布账户和密钥需要安全备份。遗失密钥后需通过手动安装新版本重新建立信任。
更新仅替换程序和 _internal。涉及安装器、系统注册、数据格式不兼容变更时，仅发布安装包。

参考：[官方 MCP SDK 1.x](https://github.com/modelcontextprotocol/python-sdk/tree/v1.x)、
[GitHub Release API](https://docs.github.com/en/rest/releases/releases#get-the-latest-release)。
