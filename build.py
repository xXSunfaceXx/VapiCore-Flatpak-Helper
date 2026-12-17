#!/usr/bin/env -S python3 -I
# SPDX-License-Identifier: GPL-3.0-only
"""Build a standalone Textual zipapp, including package metadata and licenses."""

import argparse
import subprocess
import sys
import tempfile
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parent
TARGET = ROOT / "VapiCore-Flatpak-Helper.pyz"
MAIN = b"""import sys

if sys.version_info < (3, 10):
    sys.exit("VapiCore Flatpak Helper | Python >= 3.10")
if not (sys.flags.isolated and sys.flags.no_site):
    import os
    os.execv(sys.executable, [sys.executable, "-IS", "--", *sys.argv])

import helper

def interactive(directory, light, offline):
    from textual_ui import run
    return run(directory, light, offline)

if __name__ == "__main__":
    raise SystemExit(helper.main(interactive))
"""


def build(wheelhouse):
    with tempfile.TemporaryDirectory(dir=ROOT) as folder:
        temp = Path(folder)
        wheels = temp / "wheels"
        command = [
            sys.executable,
            "-I",
            "-m",
            "pip",
            "--isolated",
            "--disable-pip-version-check",
            "download",
            "--no-cache-dir",
            "--require-hashes",
            "--only-binary=:all:",
            "--dest",
            str(wheels),
            "-r",
            str(ROOT / "requirements.txt"),
        ]
        if wheelhouse:
            command.extend(["--no-index", "--find-links", str(wheelhouse.resolve())])
        subprocess.run(command, check=True)
        result = temp / TARGET.name
        result.write_bytes(b"#!/usr/bin/env -S python3 -IS\n")
        with ZipFile(result, "a") as archive:

            def add(name, data):
                if name in archive.NameToInfo:
                    raise ValueError(f"Duplicate zip entry: {name}")
                archive.writestr(ZipInfo(name), data, compress_type=ZIP_DEFLATED, compresslevel=9)

            add("__main__.py", MAIN)
            add("helper.py", (ROOT / "vapicore-flatpak-helper.py").read_bytes())
            for name in (
                "textual_ui.py",
                "helper_i18n.py",
                "path_paste.py",
                "LICENSE",
                "requirements.txt",
                "README.md",
                "README.en.md",
            ):
                add(name, (ROOT / name).read_bytes())
            for lang in ("de", "en", "fr", "es"):
                name = f"docs/screenshots/helper-{lang}.png"
                add(name, (ROOT / name).read_bytes())
            for offer in sorted((ROOT / "releases").glob("*.json")):
                add("releases/" + offer.name, offer.read_bytes())
            for wheel in sorted(wheels.glob("*.whl")):
                if not wheel.name.endswith("-none-any.whl"):
                    raise ValueError("Expected pure Python packages")
                with ZipFile(wheel) as incoming:
                    for name in sorted(incoming.namelist()):
                        if not name.endswith("/"):
                            add(name, incoming.read(name))
        result.chmod(0o755)
        subprocess.run(
            [
                sys.executable,
                "-IS",
                "-c",
                "import sys; sys.path.insert(0,sys.argv[1]); import textual_ui",
                str(result),
            ],
            check=True,
        )
        result.replace(TARGET)
    print(TARGET.name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wheelhouse", type=Path, help="Local wheel directory for an offline build")
    build(parser.parse_args().wheelhouse)
