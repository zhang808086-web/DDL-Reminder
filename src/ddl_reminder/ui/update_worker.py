"""Download and prepare updates without blocking the Qt event loop."""

import logging
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
from urllib.request import urlopen

from PySide6.QtCore import QThread, Signal

from ddl_reminder.infrastructure.update_bundle import MAX_PACKAGE, WrongBase, reconstruct


class UpdateWorker(QThread):
    progress = Signal(str, int)
    prepared = Signal()
    failed = Signal(str)

    def __init__(self, version, packages, parent):
        super().__init__(parent)
        self.version = version
        self.packages = packages

    def download(self, url, size, label):
        data = bytearray()
        percent = -1
        with urlopen(url, timeout=25) as response:
            if not response.url.startswith("https://") or not 0 < size <= MAX_PACKAGE:
                raise ValueError("Unexpected download")
            while chunk := response.read(128 * 1024):
                if self.isInterruptionRequested():
                    raise InterruptedError()
                data.extend(chunk)
                if len(data) > size:
                    raise ValueError("Update exceeds advertised size")
                current = len(data) * 100 // size
                if current != percent:
                    percent = current
                    self.progress.emit(label, percent)
        if len(data) != size:
            raise ValueError("Incomplete download")
        return bytes(data)

    def run(self):
        folder = Path(sys.executable).parent
        job = None
        try:
            job = Path(tempfile.mkdtemp(prefix=".ddl-update-", dir=folder.parent))
            stage = job / "stage"
            for base, url, size in self.packages:
                label = "正在下载增量补丁" if base else "正在下载完整更新包"
                self.progress.emit(label, 0)
                package = self.download(url, size, label)
                self.progress.emit("正在验证签名并还原文件", -1)
                try:
                    reconstruct(package, folder, stage, base, self.version)
                    break
                except WrongBase:
                    shutil.rmtree(stage)
            else:
                raise WrongBase()
            if self.isInterruptionRequested():
                return
            self.progress.emit("正在准备备份和重启", -1)
            helper = Path(os.environ["LOCALAPPDATA"]) / "DDL-Reminder" / "DDL-Reminder-Updater.exe"
            helper.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(folder / helper.name, helper)
            proc = subprocess.Popen(
                [str(helper), str(folder), str(job), str(os.getpid()), self.version],
                cwd=helper.parent, env=dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1"),
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
            deadline = time.monotonic() + 30
            while not (job / "waiting").exists():
                if proc.poll() is not None or time.monotonic() > deadline:
                    raise RuntimeError("Updater did not start")
                time.sleep(0.1)
            job = None  # The helper owns this directory after the handshake.
            self.prepared.emit()
        except WrongBase:
            self.failed.emit("本机文件与补丁不匹配，请下载完整安装包。")
        except Exception:
            logging.exception("Update preparation failed")
            self.failed.emit("更新下载或校验失败，已保留当前版本。请重试或下载完整安装包。")
        finally:
            if job is not None:
                shutil.rmtree(job, ignore_errors=True)
