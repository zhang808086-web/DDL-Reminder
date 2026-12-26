"""Asynchronous GitHub release checks and signed updates."""

import json
import sys
import re
import time

from packaging.version import Version
from PySide6.QtCore import QObject, Property, QSettings, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest

from ddl_reminder.version import APP_VERSION
from ddl_reminder.infrastructure.update_bundle import MAX_PACKAGE, package_name
from ddl_reminder.ui.update_worker import UpdateWorker


REPOSITORY = "zhang808086-web/DDL-Reminder"
RELEASES_URL = f"https://github.com/{REPOSITORY}/releases"


class UpdateController(QObject):
    stateChanged = Signal()
    updateAvailable = Signal(str)
    restartRequested = Signal()

    def __init__(self, parent: QObject | None = None, *, network=None, settings=None):
        super().__init__(parent)
        self._network = network if network is not None else QNetworkAccessManager(self)
        self._settings = settings if settings is not None else QSettings("DDL-Reminder", "Updates")
        self._reply = None
        self._status = "可检查是否有新版本"
        self._latest = ""
        self._release_url = ""
        self._download_url = ""
        self._closed = False
        self._packages = []
        self._worker = None
        self._progress = -1
        self._auto_timer = QTimer(self)
        self._auto_timer.setInterval(3_600_000)
        self._auto_timer.timeout.connect(self.checkAutomatically)
        self._auto_timer.start()

    @Property(str, constant=True)
    def currentVersion(self):
        return APP_VERSION

    @Property(bool, notify=stateChanged)
    def checking(self):
        return self._reply is not None or self._worker is not None

    @Property(int, notify=stateChanged)
    def progress(self):
        return self._progress

    @Property(bool, notify=stateChanged)
    def canInstall(self):
        return bool(self._packages)

    @Property(str, notify=stateChanged)
    def updateSummary(self):
        if not self._packages:
            return "请下载完整安装包，退出应用后运行安装包。"
        base, _, size = self._packages[0]
        kind = "增量补丁" if base else "完整更新包"
        amount = f"{size / 1024:.1f} KiB" if size < 1024**2 else f"{size / 1024**2:.1f} MiB"
        fallback = "补丁不匹配时将下载完整更新包。" if base and len(self._packages) > 1 else ""
        return f"{kind} · {amount}。{fallback}更新前将备份任务，完成后自动重启。请先保存编辑。"

    def _select_packages(self, assets):
        if not getattr(sys, "frozen", False) or not re.fullmatch(r"\d+\.\d+\.\d+", self._latest):
            return []
        packages = []
        for base in (APP_VERSION, None):
            name = package_name(self._latest, base)
            url = f"{RELEASES_URL}/download/v{self._latest}/{name}"
            for asset in assets:
                size = asset.get("size", 0)
                if (asset.get("name") == name and asset.get("browser_download_url") == url
                        and isinstance(size, int) and 0 < size <= MAX_PACKAGE):
                    packages.append((base, url, size))
                    break
        if len(packages) == 2 and packages[0][2] >= packages[1][2]:
            return packages[1:]
        return packages

    @Property(str, notify=stateChanged)
    def status(self):
        return self._status

    @Property(str, notify=stateChanged)
    def latestVersion(self):
        return self._latest

    @Property(bool, notify=stateChanged)
    def hasUpdate(self):
        return bool(self._release_url)

    @Slot()
    def checkAutomatically(self):
        try:
            last = float(self._settings.value("lastSuccessfulCheck", 0))
        except (TypeError, ValueError):
            last = 0
        elapsed = time.time() - last
        if elapsed < 0 or elapsed >= 86400:
            self.checkNow()

    @Slot()
    def checkNow(self):
        if self.checking or self._closed:
            return
        request = QNetworkRequest(QUrl(
            f"https://api.github.com/repos/{REPOSITORY}/releases/latest"
        ))
        request.setRawHeader(b"Accept", b"application/vnd.github+json")
        request.setRawHeader(b"User-Agent", f"DDL-Reminder/{APP_VERSION}".encode())
        request.setTransferTimeout(15000)
        self._status = "正在检查更新…"
        reply = self._network.get(request)
        self._reply = reply
        reply.downloadProgress.connect(
            lambda received, total: reply.abort() if max(received, total) > 2_000_000 else None
        )
        reply.finished.connect(self._finished)
        self.stateChanged.emit()

    def _finished(self):
        reply = self._reply
        self._reply = None
        available = False
        self._packages = []
        try:
            status = reply.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute)
            if status == 404:
                self._status = "暂无可用的正式版本"
                return
            if reply.error() != QNetworkReply.NetworkError.NoError or status != 200:
                self._status = "暂时无法检查更新，请稍后重试"
                return
            data = json.loads(bytes(reply.readAll()))
            latest = Version(data["tag_name"].removeprefix("v"))
            if data.get("draft") or data.get("prerelease") or latest.is_prerelease or latest.is_devrelease:
                raise ValueError("Not a stable release")
            self._latest = str(latest)
            self._release_url = ""
            self._download_url = ""
            if latest > Version(APP_VERSION):
                release_url = data.get("html_url", "")
                if not release_url.startswith(RELEASES_URL + "/tag/"):
                    raise ValueError("Unexpected release URL")
                self._release_url = release_url
                expected = f"DDL-Reminder-Setup-v{latest}.exe"
                for asset in data.get("assets", []):
                    url = asset.get("browser_download_url", "")
                    if asset.get("name") == expected and url.startswith(RELEASES_URL + "/download/"):
                        self._download_url = url
                        break
                self._status = f"发现新版本 {latest}"
                self._packages = self._select_packages(data.get("assets", []))
                available = True
            else:
                self._status = f"当前已是最新版本（{APP_VERSION}）"
            self._settings.setValue("lastSuccessfulCheck", time.time())
        except (ValueError, KeyError, TypeError, AttributeError):
            self._status = "更新信息无效，请稍后重试"
            self._release_url = ""
            self._download_url = ""
        finally:
            reply.deleteLater()
            self.stateChanged.emit()
            if available:
                self.updateAvailable.emit(self._latest)

    @Slot()
    def installUpdate(self):
        if self.checking or self._closed or not self.canInstall:
            return
        worker = UpdateWorker(self._latest, self._packages, self)
        self._worker = worker
        worker.progress.connect(self._show_progress)
        worker.failed.connect(self._failed)
        worker.prepared.connect(self.restartRequested.emit)
        worker.finished.connect(self._finished_worker)
        worker.start()
        self.stateChanged.emit()

    @Slot(str, int)
    def _show_progress(self, message, percent):
        self._progress = percent
        self._status = message + (f" {percent}%" if percent >= 0 else "")
        self.stateChanged.emit()

    @Slot(str)
    def _failed(self, message):
        self._packages = []
        self._show_progress(message, -1)

    @Slot()
    def _finished_worker(self):
        self._worker.deleteLater()
        self._worker = None
        self.stateChanged.emit()

    @Slot(result=bool)
    def openDownload(self):
        url = self._download_url or self._release_url
        return bool(url) and QDesktopServices.openUrl(QUrl(url))

    def shutdown(self):
        self._closed = True
        self._auto_timer.stop()
        if self._worker:
            self._worker.requestInterruption()
            self._worker.wait()
        if self._reply is not None:
            self._reply.abort()
