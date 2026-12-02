import json
from time import monotonic

from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication


def _wait_for(predicate, seconds=4):
    deadline = monotonic() + seconds
    while not predicate() and monotonic() < deadline:
        QTest.qWait(25)
    return predicate()


def test_connects_profile_created_after_start_and_stops_when_disabled(tmp_path, monkeypatch):
    from ddl_reminder.ui import agent_config_watcher

    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance() or QApplication([])
    home = tmp_path / "home"
    for variable in ("CLAUDE_CONFIG_DIR", "CODEX_HOME", "DSH_HOME"):
        monkeypatch.delenv(variable, raising=False)
    monkeypatch.setenv("APPDATA", str(tmp_path / "appdata"))
    home.mkdir()
    command = tmp_path / "mcp.exe"
    command.touch()
    watcher = agent_config_watcher.AgentConfigWatcher(str(command), home=home)
    reports = []
    watcher.connected.connect(reports.append)
    watcher.set_enabled(True)
    try:
        assert _wait_for((home / ".codex" / "config.toml").is_file)
        QTest.qWait(700)
        reports.clear()
        (home / "unrelated-download.exe").touch()
        QTest.qWait(700)
        assert reports == []

        profile = home / ".dsh" / "profiles" / "test-profile"
        profile.mkdir(parents=True)
        (profile / "package.json").write_text(json.dumps({"name": "test-profile"}), encoding="utf-8")
        assert _wait_for(lambda: bool(reports))
        assert reports[0][0]["success"] is False
        reports.clear()
        module = profile / "node_modules" / "@deepseek-ai" / "dsh-mcp-client" / "package.json"
        module.parent.mkdir(parents=True)
        module.write_text('{"name":"@deepseek-ai/dsh-mcp-client"}', encoding="utf-8")
        patch = profile / "cordis.patch.yml"
        assert _wait_for(patch.is_file)
        assert "ddl-reminder" in patch.read_text(encoding="utf-8")
        QTest.qWait(700)
        assert [[item["client"] for item in result] for result in reports] == [
            ["DeepSeek Harness (test-profile)"],
        ]

        watcher.set_enabled(False)
        other = profile.with_name("disabled-profile")
        other.mkdir()
        (other / "package.json").write_text('{"name":"disabled-profile"}', encoding="utf-8")
        QTest.qWait(700)
        assert not (other / "cordis.patch.yml").exists()
    finally:
        watcher.set_enabled(False)
