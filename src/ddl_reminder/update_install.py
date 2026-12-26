"""Run from an independent copy of the windowless installer helper."""

import ctypes
import logging
import os
import sys
from pathlib import Path
import shutil
import sqlite3
import subprocess
import time
from contextlib import closing

from ddl_reminder.infrastructure.app_paths import get_app_data_dir, get_database_path
from ddl_reminder.infrastructure.update_layout import PROGRAM, ROOTS


def backup_database():
    database = get_database_path()
    if not database.exists():
        return
    backups = database.parent / "backups"
    backups.mkdir(exist_ok=True)
    backup = backups / f"tasks-pre-update-{time.time_ns()}.db"
    with closing(sqlite3.connect(database)) as source, closing(sqlite3.connect(backup)) as copy:
        source.backup(copy)
        if copy.execute("PRAGMA integrity_check").fetchone() != ("ok",):
            raise RuntimeError("Database backup failed")


def replace_program(folder, job, launch):
    stage = job / "stage"
    previous = job / "previous"
    previous.mkdir()
    saved = []
    placed = []
    try:
        for name in ROOTS:
            if (folder / name).exists():
                (folder / name).rename(previous / name)
                saved.append(name)
        for name in reversed(ROOTS):
            (stage / name).rename(folder / name)
            placed.append(name)
        launch()
    except Exception:
        for name in reversed(placed):
            (folder / name).rename(stage / name)
        for name in reversed(saved):
            (previous / name).rename(folder / name)
        raise


def start(folder, marker=None):
    env = dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1")
    if marker:
        env["DDL_UPDATE_READY"] = str(marker)
    process = subprocess.Popen([str(folder / PROGRAM)], cwd=folder, env=env)
    if not marker:
        return
    deadline = time.monotonic() + 45
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError("Updated GUI exited during startup")
        if marker.exists():
            return
        time.sleep(0.2)
    process.terminate()
    process.wait(timeout=10)
    raise RuntimeError("Updated GUI startup timed out")


def apply_update(directory, job_path, pid, version):
    folder = Path(directory).resolve()
    job = Path(job_path).resolve()
    if job.parent != folder.parent or not job.name.startswith(".ddl-update-"):
        raise ValueError("Invalid update workspace")
    log = get_app_data_dir() / "update.log"
    logging.basicConfig(filename=log, level=logging.INFO, encoding="utf-8")
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.OpenProcess.restype = ctypes.c_void_p
    kernel.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
    kernel.CloseHandle.argtypes = [ctypes.c_void_p]
    handle = kernel.OpenProcess(0x00100000, False, int(pid))
    if not handle:
        return 1
    try:
        (job / "waiting").touch()
        if kernel.WaitForSingleObject(handle, 60000) != 0:
            return 1
    finally:
        kernel.CloseHandle(handle)
    try:
        backup_database()
        replace_program(folder, job, lambda: start(folder, job / ("ready-" + version)))
    except Exception:
        logging.exception("Update failed")
        (get_app_data_dir() / "update-failed").touch()
        start(folder)
        return 1
    shutil.rmtree(job, ignore_errors=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(apply_update(*sys.argv[1:]))
