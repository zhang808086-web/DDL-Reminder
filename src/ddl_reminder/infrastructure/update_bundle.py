"""Signed Windows updates. Authenticate the complete archive before parsing it."""

import hashlib
import os
import io
import json
import re
from pathlib import Path, PureWindowsPath
from zipfile import ZipFile

import bsdiff4
from nacl.signing import VerifyKey
from packaging.version import Version

from ddl_reminder.infrastructure.update_layout import ROOTS

PUBLIC_KEY = bytes.fromhex("88aeb7a38c701be7ba6dd61e371201ccb53379b7527aed22a6cd7d680442a0bd")
MAX_PACKAGE = 256 * 1024 * 1024


class WrongBase(Exception):
    """The installed build differs from the published base."""


def package_name(target: str, base: str | None) -> str:
    source = f"v{base}-to-" if base else "full-"
    return f"DDL-Reminder-{source}v{target}.ddu"


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def checked_path(name: str) -> Path:
    path = PureWindowsPath(name)
    if (path.drive or path.root or path.as_posix() != name or ":" in name
            or any(part == ".." or part.endswith((" ", ".")) or
                   (os.path.isreserved(part) if hasattr(os.path, "isreserved") else PureWindowsPath(part).is_reserved())
                   for part in path.parts)
            or not (name in ROOTS[:-1] or name.startswith("_internal/"))):
        raise ValueError("Invalid file path")
    return Path(name)


def reconstruct(package: bytes, installed: Path, stage: Path, base: str | None, target: str):
    if len(package) > MAX_PACKAGE or not re.fullmatch(r"\d+\.\d+\.\d+", target):
        raise ValueError("Invalid update")
    signature, archive = package[:64], package[64:]
    VerifyKey(PUBLIC_KEY).verify(archive, signature)
    with ZipFile(io.BytesIO(archive)) as bundle:
        manifest = json.loads(bundle.read("manifest.json"))
        if (manifest["format"] != 1 or manifest["target"] != target or manifest["base"] != base
                or (base and Version(base) >= Version(target))):
            raise ValueError("Unexpected release")
        stage.mkdir()
        for entry in manifest["files"]:
            relative = checked_path(entry["path"])
            destination = stage / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            if entry["mode"] == "full":
                data = bundle.read(entry["path"])
            else:
                if not base or entry["mode"] not in ("copy", "bsdiff"):
                    raise ValueError("Invalid patch mode")
                source = installed / relative
                if not source.resolve().is_relative_to(installed.resolve()):
                    raise WrongBase()
                try:
                    data = source.read_bytes()
                except OSError as exc:
                    raise WrongBase() from exc
                if digest(data) != entry["old"]:
                    raise WrongBase()
                if entry["mode"] == "bsdiff":
                    data = bsdiff4.patch(data, bundle.read(entry["path"]))
            if digest(data) != entry["sha256"]:
                raise ValueError("Reconstructed file checksum mismatch")
            with destination.open("xb") as stream:
                stream.write(data)
        if not all((stage / name).exists() for name in ROOTS):
            raise ValueError("Incomplete application")
