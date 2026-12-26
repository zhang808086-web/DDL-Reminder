"""Build signed full and optional incremental DDL Reminder release assets."""

import argparse
import io
import json
import os
from pathlib import Path
import sys
import tempfile
from zipfile import ZIP_DEFLATED, ZipFile

import bsdiff4
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from ddl_reminder.infrastructure.update_bundle import (
    PUBLIC_KEY, checked_path, digest, package_name, reconstruct,
)
from ddl_reminder.version import APP_VERSION


def create_package(source, base, target, version, key):
    entries = []
    stream = io.BytesIO()
    with ZipFile(stream, "w", ZIP_DEFLATED) as bundle:
        for path in sorted(target.rglob("*")):
            if not path.is_file():
                continue
            name = path.relative_to(target).as_posix()
            checked_path(name)
            data = path.read_bytes()
            entry = {"path": name, "sha256": digest(data), "mode": "full"}
            entries.append(entry)
            if source and (source / name).is_file():
                old = (source / name).read_bytes()
                if old == data:
                    entry.update(mode="copy", old=entry["sha256"])
                    continue
                if old and data and max(len(old), len(data)) <= 64 * 1024**2:
                    delta = bsdiff4.diff(old, data)
                    if len(delta) < len(data):
                        entry.update(mode="bsdiff", old=digest(old))
                        data = delta
            bundle.writestr(name, data)
        manifest = dict(format=1, target=version, base=base, files=entries)
        bundle.writestr("manifest.json", json.dumps(manifest, separators=(",", ":")))
    body = stream.getvalue()
    return key.sign(body) + body


def main():
    import win32crypt

    parser = argparse.ArgumentParser()
    parser.add_argument("target", type=Path)
    parser.add_argument("--from-build", nargs=2, action="append", default=[], metavar=("VERSION", "DIRECTORY"))
    parser.add_argument("--output", type=Path, default=Path("installer_dist"))
    args = parser.parse_args()
    protected = Path(os.environ["LOCALAPPDATA"]) / "DDL-Reminder-Publisher" / "signing.dpapi"
    key = Ed25519PrivateKey.from_private_bytes(win32crypt.CryptUnprotectData(protected.read_bytes())[1])
    if key.public_key().public_bytes_raw() != PUBLIC_KEY:
        raise ValueError("Publisher key does not match the application")
    args.output.mkdir(parents=True, exist_ok=True)
    for base, directory in [(None, None), *args.from_build]:
        source = Path(directory) if directory else None
        if source and not (source / "DDL-Reminder.exe").is_file():
            parser.error("Base build directory is missing")
        package = create_package(source, base, args.target, APP_VERSION, key)
        with tempfile.TemporaryDirectory() as tmp:
            reconstruct(package, source, Path(tmp) / "stage", base, APP_VERSION)
        output = args.output / package_name(APP_VERSION, base)
        output.write_bytes(package)
        print(output, len(package), "bytes", flush=True)


if __name__ == "__main__":
    main()
