# DDL Reminder

A local-first Windows deadline tracker. Ask Codex to create a task through the local Model Context Protocol (MCP) server, then glance at the always-on-top widget to see how much time is left. The app keeps tasks in local SQLite and can send Windows notifications.

[Download the Windows installer](https://github.com/zhang808086-web/DDL-Reminder/releases/download/v0.4.1/DDL-Reminder-Setup-v0.4.1.exe) · [All releases](https://github.com/zhang808086-web/DDL-Reminder/releases) · [中文说明](#中文说明) · [English setup](#english-documentation)

## Demo

![Codex creates a task over MCP and DDL Reminder shows the matching task in the floating widget](docs/demo/ddl-reminder-demo.gif)

[Watch the full-size MP4](https://github.com/zhang808086-web/DDL-Reminder/blob/main/docs/demo/ddl-reminder-demo.mp4)

The 38-second walkthrough uses a real Codex MCP call and an isolated demo task database. It shows the prompt, the tool result, and the matching task in the desktop app and floating widget. The terminal events are condensed for readability.

## Download size and updates

| v0.4.1 release comparison | Before | After | Reduction |
| --- | ---: | ---: | ---: |
| In-app download when updating from v0.4.0 | 80.7 MiB full update | 8.1 MiB delta update | 90.0% |
| Windows installer, v0.3.4 to v0.4.1 | 63.6 MiB | 46.2 MiB | 27.3% |

The delta applies to a compatible v0.4.0 installation. The updater verifies the package signature and can restore the previous files if the new version fails to start. See [v0.4.1 release assets](https://github.com/zhang808086-web/DDL-Reminder/releases/tag/v0.4.1) and the [agent setup and update guide](docs/agent-and-updates.md).

## 中文说明

v0.4.1 的 Windows 安装包为 46.21 MiB，支持应用内增量更新。v0.3.4 或更早版本请先退出应用，再[下载新版安装包](https://github.com/zhang808086-web/DDL-Reminder/releases/download/v0.4.1/DDL-Reminder-Setup-v0.4.1.exe)覆盖安装。详见 [Agent 接入与更新说明](docs/agent-and-updates.md)。

DDL Reminder 是一个 Windows 桌面 DDL 提醒工具，用来让重要截止时间始终保持可见。

它把任务列表、轻量悬浮窗、Windows 通知、系统托盘和开机自启整合在一起。目标很简单：让紧急 DDL 不容易被忘记，同时不把应用做成笨重的效率套件。

## 截图

### 主窗口

![Main Window](docs/screenshots/main-window.png)

### 已完成任务

![Completed Tasks](docs/screenshots/completed-tasks.png)

### 已完成任务详情

![Completed Task Detail](docs/screenshots/completed-task-detail.png)

### 悬浮窗

![Floating Window](docs/screenshots/floating-window.png)

### 任务详情

![Task Detail](docs/screenshots/task-detail-dialog.png)

## 功能

- 创建、编辑、完成、恢复和删除 DDL 任务
- 按进行中、已完成、紧急任务分开展示
- 悬浮窗显示最紧急的 3 个任务
- 显示剩余时间和逾期时间
- 到期前 24 小时提醒、到期前 1 小时提醒、逾期提醒
- 防止重复提醒
- Windows 系统托盘集成
- 单实例运行
- Windows 开机自启
- AppData 下的本地 SQLite 存储
- 使用 PyInstaller 打包 Windows 程序
- 本机 MCP：支持 Agent 创建与查询任务，随安装包提供独立入口
- 后台检查 GitHub 最新正式版，可在设置中下载签名补丁，更新前自动备份任务

## 技术栈

- Python 3.11+
- PySide6 + Qt Quick/QML
- SQLAlchemy
- SQLite
- PyInstaller
- pytest

## 项目结构

```text
src/ddl_reminder/
  application/        # 用例服务
  domain/             # 领域模型和时间规则
  infrastructure/     # SQLite、通知、自启等
  ports/              # 接口定义
  ui/                 # QML 界面与 Python 控制器
  main.py             # 程序入口
tests/
  unit/
  integration/
docs/
  screenshots/
```

## 从源码运行

创建并激活虚拟环境：

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

安装依赖：

```powershell
python -m pip install -e .
```

运行应用：

```powershell
python -m ddl_reminder.main
```

运行测试：

```powershell
python -m pytest
```

## 打包 Windows 程序

安装 PyInstaller：

```powershell
python -m pip install pyinstaller
```

打包：

```powershell
pyinstaller --noconfirm DDL-Reminder.spec
```

打包产物位于：

```text
dist/DDL-Reminder/DDL-Reminder.exe
```

## 数据位置

运行数据保存在：

```text
%APPDATA%/DDL-Reminder/
```

文件包括：

- `tasks.db`：本地 SQLite 数据库
- `ddl-reminder.log`：运行日志

## 文档

- [产品说明](docs/product.md)
- [架构说明](docs/architecture.md)
- [开发记录](docs/development-notes.md)
- [手动验收清单](docs/manual-test-checklist.md)
- [发布说明](docs/release.md)

原始过程文档保存在 [docs/archive](docs/archive/)。

## 当前状态

安装时接入本机 Agent，应用运行时监听配置变化，完全退出后下次启动补查。

已完成：

- 任务管理
- SQLite 持久化
- 主窗口
- 悬浮窗
- 提醒系统
- 系统托盘
- 单实例运行
- 开机自启
- PyInstaller 打包
- 自定义应用图标
- Inno Setup 安装器
- 深色科技风 Qt Quick/QML 界面
- 悬浮窗直接完成任务
- 主窗口按截止时间与创建时间稳定排序

升级安装不会修改 `%APPDATA%/DDL-Reminder/tasks.db`。

## License

MIT License.

---

## English documentation

DDL Reminder is a Windows desktop app for keeping important deadlines visible.

It combines a task list, a lightweight floating window, Windows notifications, system tray integration, and autostart support. The goal is simple: make urgent DDLs hard to forget without turning the app into a heavy productivity suite.

## Screenshots

### Main Window

![Main Window](docs/screenshots/main-window.png)

### Completed Tasks

![Completed Tasks](docs/screenshots/completed-tasks.png)

### Completed Task Detail

![Completed Task Detail](docs/screenshots/completed-task-detail.png)

### Floating Window

![Floating Window](docs/screenshots/floating-window.png)

### Task Detail

![Task Detail](docs/screenshots/task-detail-dialog.png)

## Features

- Create, edit, complete, restore, and delete DDL tasks
- Separate active, completed, and urgent task views
- Floating window showing the three most urgent tasks
- Remaining-time and overdue-time display
- 24-hour reminder, 1-hour reminder, and overdue reminder
- Duplicate reminder prevention
- Windows system tray integration
- Single-instance app lock
- Windows autostart
- Local SQLite storage under AppData
- PyInstaller packaging
- Custom app icon
- Inno Setup installer for Windows

## Tech Stack

- Python 3.11+
- PySide6 + Qt Quick/QML
- SQLAlchemy
- SQLite
- PyInstaller
- pytest

## Project Structure

```text
src/ddl_reminder/
  application/        # Use cases
  domain/             # Domain model and deadline rules
  infrastructure/     # SQLite, notifier, autostart, etc.
  ports/              # Interfaces
  ui/                 # QML UI and Python presentation controllers
  main.py             # App entry point
tests/
  unit/
  integration/
docs/
  screenshots/
```

## Run From Source

Create and activate a virtual environment:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Install dependencies:

```powershell
python -m pip install -e .
```

Run the app:

```powershell
python -m ddl_reminder.main
```

Run tests:

```powershell
python -m pytest
```

## Package For Windows

Install PyInstaller:

```powershell
python -m pip install pyinstaller
```

Build:

```powershell
pyinstaller --noconfirm DDL-Reminder.spec
```

The packaged app is generated at:

```text
dist/DDL-Reminder/DDL-Reminder.exe
```

Build installer:

```powershell
iscc installer\DDL-Reminder.iss
```

The installer is generated at:

```text
installer_dist/DDL-Reminder-Setup.exe
```

## Data Location

Runtime data is stored under:

```text
%APPDATA%/DDL-Reminder/
```

Files:

- `tasks.db`: local SQLite database
- `ddl-reminder.log`: runtime log

## Documentation

- [Product Notes](docs/product.md)
- [Architecture](docs/architecture.md)
- [Development Notes](docs/development-notes.md)
- [Manual Test Checklist](docs/manual-test-checklist.md)
- [Release Notes](docs/release.md)

Original process documents are kept under [docs/archive](docs/archive/).

## Current Status

v0.4.1 includes signed in-app delta updates and a smaller Windows installer (46.21 MiB). Users on v0.3.4 or earlier should exit the app and run the installer once. See [Agent setup and updates](docs/agent-and-updates.md).

Completed:

- Task management
- SQLite persistence
- Main window
- Floating window
- Reminder system
- System tray
- Single instance
- Autostart
- PyInstaller packaging
- Custom app icon
- Inno Setup installer
- Dark technology-style Qt Quick/QML interface
- Direct completion from the floating window
- Stable deadline/creation-time ordering in the main window

Upgrade installs leave `%APPDATA%/DDL-Reminder/tasks.db` unchanged.

## License

MIT License.
