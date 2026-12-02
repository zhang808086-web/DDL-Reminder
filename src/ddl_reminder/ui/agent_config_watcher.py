"""Detect changes to supported Agent configurations while the app is running."""

import logging
from pathlib import Path

from PySide6.QtCore import QFileSystemWatcher, QObject, QTimer, Signal

from ddl_reminder.infrastructure.agent_setup import DEEPSEEK_CLIENT, agent_config_locations, connect_agents


def _signature(path: Path):
    try:
        stat = path.stat()
    except OSError:
        return None
    return stat.st_ino, stat.st_mtime_ns, stat.st_size


class AgentConfigWatcher(QObject):
    connected = Signal(list)

    def __init__(self, command: str, parent: QObject | None = None, *, home: Path | None = None):
        super().__init__(parent)
        self._command = command
        self._home = home
        self._snapshot = None
        self._watcher = QFileSystemWatcher(self)
        self._pending = QTimer(self)
        self._pending.setSingleShot(True)
        self._pending.setInterval(350)
        self._pending.timeout.connect(self._check)
        self._watcher.fileChanged.connect(self._queue_check)
        self._watcher.directoryChanged.connect(self._queue_check)
        self._enabled = False

    def set_enabled(self, enabled: bool) -> None:
        if enabled == self._enabled:
            return
        self._enabled = enabled
        if enabled:
            self._queue_check()
        else:
            self._pending.stop()
            self._snapshot = None
            paths = self._watcher.files() + self._watcher.directories()
            if paths:
                self._watcher.removePaths(paths)

    def _queue_check(self, _path: str = "") -> None:
        if self._enabled:
            self._pending.start()

    def _read_locations(self):
        claude, codex, profiles_dir = agent_config_locations(self._home)
        directories = {claude.parent, codex.parent, profiles_dir}
        snapshot = {path: (_signature(path),) for path in (claude, codex)}
        files = {path for path, (signature,) in snapshot.items() if signature is not None}
        if profiles_dir.is_dir():
            for profile in profiles_dir.iterdir():
                if not profile.is_dir():
                    continue
                directories.add(profile)
                marker = profile / "package.json"
                if marker.is_file():
                    patch = profile / "cordis.patch.yml"
                    module = profile / "node_modules" / DEEPSEEK_CLIENT / "package.json"
                    directories.add(module.parent)
                    snapshot[patch] = (_signature(patch), _signature(marker), _signature(module))
                    files.add(marker)
                    if snapshot[patch][0] is not None:
                        files.add(patch)
                    if snapshot[patch][2] is not None:
                        files.add(module)
        watched = {str(path) for path in files}
        for directory in directories:
            # Watch an existing ancestor so new configuration directories are discovered.
            while not directory.is_dir() and directory != directory.parent:
                directory = directory.parent
            if directory.is_dir():
                watched.add(str(directory))
        return snapshot, watched

    def _sync_watches(self, paths: set[str]) -> None:
        current = set(self._watcher.files() + self._watcher.directories())
        if current - paths:
            self._watcher.removePaths(sorted(current - paths))
        if paths - current:
            self._watcher.addPaths(sorted(paths - current))

    def _check(self) -> None:
        if not self._enabled:
            return
        try:
            current, watched = self._read_locations()
            self._sync_watches(watched)
            previous = self._snapshot
            self._snapshot = current
            changed = {path for path, signature in current.items()
                       if previous is None or previous.get(path) != signature}
            if not changed:
                return
            results = connect_agents(self._command, self._home, paths=changed)
            # Registration can create or replace files. Remember our own changes
            # and restore watches that Qt drops after an atomic replacement.
            after, watched = self._read_locations()
            for path in changed & after.keys():
                self._snapshot[path] = after[path]
            self._sync_watches(watched)
            if any(self._snapshot.get(path) != signature for path, signature in after.items()):
                self._queue_check()
            if results:
                self.connected.emit(results)
        except (OSError, ValueError):
            logging.getLogger(__name__).warning("Unable to check local Agent configurations")
