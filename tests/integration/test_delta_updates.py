from pathlib import Path
import sys
import shutil

import pytest
from nacl.exceptions import BadSignatureError
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from ddl_reminder.infrastructure import update_bundle
from ddl_reminder.infrastructure.update_layout import PROGRAM, ROOTS
from ddl_reminder.update_install import replace_program
from ddl_reminder.ui.update_controller import RELEASES_URL, UpdateController
from ddl_reminder.version import APP_VERSION


@pytest.fixture
def builds(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "tools"))
    from build_update import create_package
    key = Ed25519PrivateKey.generate()
    monkeypatch.setattr(update_bundle, "PUBLIC_KEY", key.public_key().public_bytes_raw())
    old = tmp_path / "old"
    new = tmp_path / "new"
    (old / "_internal").mkdir(parents=True)
    for name in ROOTS[:-1]:
        (old / name).write_bytes(b"original" * 5000)
    (old / "_internal/obsolete").write_bytes(b"obsolete")
    shutil.copytree(old, new)
    (new / PROGRAM).write_bytes(b"original" * 4999 + b"modified")
    (new / "_internal/obsolete").unlink()
    (new / "_internal/added").write_bytes(b"added")
    delta = create_package(old, "1.0.0", new, "1.0.1", key)
    full = create_package(None, None, new, "1.0.1", key)
    return old, new, delta, full


def test_signed_patch_and_rollback_after_failed_launch(builds, tmp_path):
    old, new, delta, _ = builds
    job = tmp_path / "job"
    job.mkdir()
    update_bundle.reconstruct(delta, old, job / "stage", "1.0.0", "1.0.1")
    def failed_launch():
        assert (old / PROGRAM).read_bytes() == (new / PROGRAM).read_bytes()
        assert not (old / "_internal/obsolete").exists()
        raise RuntimeError("Failed startup")
    with pytest.raises(RuntimeError, match="Failed startup"):
        replace_program(old, job, failed_launch)
    assert (old / PROGRAM).read_bytes() == b"original" * 5000
    assert (old / "_internal/obsolete").is_file()


def test_tampering_and_wrong_target_rejected_before_staging(builds, tmp_path):
    old, _, delta, _ = builds
    stage = tmp_path / "stage"
    with pytest.raises(BadSignatureError):
        update_bundle.reconstruct(delta + b"x", old, stage, "1.0.0", "1.0.1")
    with pytest.raises(ValueError):
        update_bundle.reconstruct(delta, old, stage, "1.0.0", "1.0.2")
    assert not stage.exists()


def test_full_package_after_base_mismatch(builds, tmp_path):
    old, new, delta, full = builds
    (old / PROGRAM).write_bytes(b"modified")
    with pytest.raises(update_bundle.WrongBase):
        update_bundle.reconstruct(delta, old, tmp_path / "failed", "1.0.0", "1.0.1")
    update_bundle.reconstruct(full, old, tmp_path / "stage", None, "1.0.1")
    replace_program(old, tmp_path, lambda: None)
    assert (old / PROGRAM).read_bytes() == (new / PROGRAM).read_bytes()
    assert (old / "_internal/added").read_bytes() == b"added"


def test_release_prefers_matching_delta_and_rejects_other_sources(monkeypatch):
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    controller = UpdateController()
    controller._latest = "9.0.0"
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    def asset(base, size):
        name = update_bundle.package_name("9.0.0", base)
        return dict(name=name, size=size, browser_download_url=f"{RELEASES_URL}/download/v9.0.0/{name}")
    delta = asset(APP_VERSION, 100)
    full = asset(None, 300)
    assert [p[0] for p in controller._select_packages([full, asset("0.1.0", 5), delta])] == [APP_VERSION, None]
    delta["browser_download_url"] = "https://example.org/update"
    assert [p[0] for p in controller._select_packages([full, delta])] == [None]
    controller.shutdown()
