#!/usr/bin/env -S python3 -I
# SPDX-License-Identifier: GPL-3.0-only
"""VapiCore Flatpak Helper. Run directly on the Linux host."""

from __future__ import annotations

import argparse
import base64
import fcntl
import hashlib
import http.client
import json
import os
import platform
import re
import shutil
import stat
import struct
import termios
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from functools import lru_cache
from pathlib import Path

APP = "xyz.vapicore.VapiCore"
PROJECT = "xXSunfaceXx/VapiCore"
GH = f"https://github.com/{PROJECT}"
GL = f"https://gitlab.com/{PROJECT}"
GL_API = "https://gitlab.com/api/v4/projects/" + urllib.parse.quote(PROJECT, safe="")
APIS = {"GitHub": f"https://api.github.com/repos/{PROJECT}", "GitLab": GL_API}
MANIFEST = "VapiCore-update.json"
CONTEXT = b"VapiCore update manifest v1\0"
KEY_ID = "vapicore-9e14af7aff120232"
PUBLIC_KEY = base64.b64decode("MCowBQYDK2VwAyEApdF7rYW2e+auzffOKWoJ7rWafNVp31HlUs8ZJGyJqAg=")
MIB = 1024 * 1024
MAX_MANIFEST = 128 * 1024
TITLE = "VapiCore Flatpak Helper"
OFFLINE_TITLE = "Offline aus Flatpak Datei installieren"
OFFLINE_PATH_HINT = "Pfad zur .flatpak-Datei einfügen"


class Problem(Exception):
    """A message safe to display in the terminal."""


class ExpiredOffer(Problem):
    """A fresh signed offer may exist for the same release."""


class Cancelled(Exception):
    pass


# The two halves of each block represent two rows of the VC negative space.
# Konsole with a 9 x 20 px cell is the fallback when the PTY knows no pixels.
def cell_ratio():
    try:
        rows, cols, width, height = struct.unpack(
            "HHHH", fcntl.ioctl(sys.stdout, termios.TIOCGWINSZ, bytes(8))
        )
    except (OSError, ValueError, AttributeError):
        return 20 / 9
    return pixel_ratio(cols, rows, width, height)


def pixel_ratio(cols, rows, width, height):
    if rows and width:
        ratio = (height / rows) / (width / cols)
        if 1.3 <= ratio <= 3:
            return ratio
    return 20 / 9


def ink(x, y):
    """Normalized outline of the supplied monochrome VC mark."""
    if (x - 0.5) ** 2 + (y - 0.5) ** 2 > 0.25:
        return False
    if 0.323 + 0.405 * (y - 0.932) < x < 0.323 - 0.422 * (y - 0.932):
        if not 0.323 + 0.405 * (y - 0.653) < x < 0.323 - 0.422 * (y - 0.653):
            return False
    dx, dy = x - 0.773, y - 0.522
    return not (0.209**2 <= dx * dx + dy * dy <= 0.314**2 and dx <= 0.017 + abs(dy) * 0.70)


@lru_cache(maxsize=12)
def logo_pixels(height, ratio):
    width = round(height * ratio)

    def shade(col, row):
        coverage = sum(
            ink((col + (i + 0.5) / 6) / width, (row + (j + 0.5) / 6) / (height * 2))
            for i in range(6)
            for j in range(6)
        )
        return round(coverage * 255 / 36)

    return tuple(
        tuple((shade(x, y), shade(x, y + 1)) for x in range(width)) for y in range(0, 2 * height, 2)
    )


def logo_text(height, ratio):
    return [
        "".join(" ▀▄█"[(upper >= 128) + 2 * (lower >= 128)] for upper, lower in row)
        for row in logo_pixels(height, ratio)
    ]


def menu_items(installed, source, stable, offline=False):
    items = []

    def option(name, command, detail=""):
        items.append((str(len(items) + 1), name, detail, command))

    if offline:
        option(OFFLINE_TITLE, "offline")
    elif source:
        option("Aktualisieren" if installed else "Installieren", "install")
    else:
        option("Lokales Paket prüfen", "install")
    if installed:
        if source or offline:
            option("Reparieren", "repair", display(installed.version))
        option("Deinstallieren", "remove")
    if source:
        channel = "Stabil" if stable else "inkl. Beta"
        option("Quelle & Kanal", "settings", f"{source} · {channel}")
        option(OFFLINE_TITLE, "offline")
    items.append(("0", "Beenden", "", "quit"))
    return items


def action_color(command):
    if command in ("remove", "delete"):
        return "danger"
    if command in ("offline", "path", "GitLab", "beta"):
        return "warning"
    if command in ("install", "confirm"):
        return "success"
    if command in ("back", "quit"):
        return "muted"
    return "accent"


COLORS = {"accent": 2, "success": 5, "warning": 6, "danger": 7, "muted": 8}


@dataclass(frozen=True)
class UpdateLine:
    label: str
    versions: str = ""
    color: str = "muted"
    offers: tuple[Bundle, ...] = ()


class Terminal:
    def __init__(self, light=False):
        self.tty = sys.stdout.isatty() and os.getenv("TERM") != "dumb"
        self.color = self.tty and "NO_COLOR" not in os.environ
        bg = os.getenv("COLORFGBG", "").split(";")[-1]
        self.light = light = light or bg in {"7", "15"}
        self.palette = (
            (26, 32, 25, 25, 28, 28, 166, 160, 240, 249)
            if light
            else (69, 75, 33, 33, 41, 40, 208, 196, 250, 239)
        )

    def paint(self, value, color=None, bold=False):
        if not self.color:
            return value
        codes = ["1"] if bold else []
        if color is not None:
            codes.append(f"38;5;{self.palette[color]}")
        return f"\033[{';'.join(codes)}m{value}\033[0m"

    def note(self, message):
        print(self.paint("  " + message, 8), flush=True)

    def good(self, message):
        print(self.paint("  ✓ " + message, 5, True))

    def warn(self, message):
        print(self.paint("  " + message, 6), flush=True)

    def error(self, message):
        print(self.paint("\n  Fehler · " + message, 7, True))
        self.note("Problem melden")
        for url in (f"{GH}/issues", f"{GL}/-/issues"):
            print(self.paint("  " + url, 2))

    def option(self, number, name, detail="", width=None, color=2):
        width = width or min(45, shutil.get_terminal_size().columns - 5)
        label = self.paint(f"{number}.", color, True)
        pad = max(2, width - len(name) - len(detail) - 4)
        suffix = (" " * pad + self.paint(detail, 8)) if detail else ""
        print(f"  {label}  {self.paint(name, color)}{suffix}")

    def choose(self, choices, prompt="Auswahl"):
        while True:
            answer = input(self.paint("  › " + prompt + "  ", 3, True)).strip()
            if answer in choices:
                return answer
            self.warn("Bitte gib eine der angezeigten Nummern ein.")

    def confirm(self, message):
        answer = input(self.paint("  › " + message + " [j/N] ", 6, True))
        if answer.strip().lower() not in ("ja", "j"):
            raise Cancelled

    def header(self, cols, lines, installed, notice):
        ratio = cell_ratio()
        size = min(14, lines - 12, int((cols - (52 if notice and notice.versions else 42)) / ratio))
        logo = logo_text(size, ratio) if size >= 6 else []
        header = [self.paint("VapiCore", 2, True) + self.paint(" Flatpak Helper", bold=True), ""]
        if installed:
            label = "Benutzer"
            version = display(installed.version)
            space = max(6, cols - 24 - len(label) - round(max(0, size) * ratio))
            if len(version) > space:
                version = version[: space - 1] + "…"
            header.append(
                self.paint("Installiert  ", 8) + self.paint(version, 4, True) + self.paint(" · " + label, 8)
            )
        else:
            header.append(self.paint("Nicht installiert", 8))
        if notice:
            header.append(
                self.paint(notice.label, COLORS[notice.color], True)
                + (self.paint("  " + notice.versions, COLORS[notice.color]) if notice.versions else "")
            )
        if self.tty:
            print("\033[2J\033[H", end="")
        if logo:
            offset = (len(logo) - len(header)) // 2
            for i, line in enumerate(logo):
                text = header[i - offset] if 0 <= i - offset < len(header) else ""
                mark = (
                    (("\033[30m" if self.light else "\033[97m") + line + "\033[0m") if self.color else line
                )
                print("  " + mark + ("    " + text if text else ""))
        else:
            for line in header:
                print("  " + line)

    def menu(self, installed, source, stable, notice=None, offline=False):
        cols, lines = shutil.get_terminal_size((80, 24))
        span = min(max(cols - 5, 24), 66)
        self.header(cols, lines, installed, notice)
        print()
        print(self.paint("  " + "─" * span, 9))
        options = {}
        for number, name, detail, action in menu_items(installed, source, stable, offline):
            options[number] = action
            if action == "offline" and len(name) + 6 >= cols:
                name = "Offline installieren"
            self.option(number, name, detail, min(49, span), COLORS[action_color(action)])
        if not source and not offline:
            self.note("Quelle · Lokales Paket")
        print()
        return options[self.choose(options)]

    def progress(self, count, size, local):
        if not self.tty:
            return
        length = max(5, min(32, shutil.get_terminal_size().columns - 34))
        filled = count * length // size
        bar = self.paint("━" * filled, 3) + self.paint("─" * (length - filled), 9)
        label = "Datei" if local else "Download"
        print(
            f"\r  {label}  {bar}  {100 * count // size:3}%  {count / MIB:.1f} MiB",
            flush=True,
            end="\n" if count == size else "",
        )


ui = Terminal()


def display(version):
    return version.replace("-beta", " Beta") if version else "Version unbekannt"


def semver(value):
    """SemVer precedence, including numeric prerelease identifiers."""
    if not isinstance(value, str) or len(value) > 80:
        return None
    match = re.fullmatch(
        r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)"
        r"(?:-([0-9a-zA-Z-]+(?:\.[0-9a-zA-Z-]+)*))?(?:\+[0-9a-zA-Z-]+(?:\.[0-9a-zA-Z-]+)*)?",
        value,
    )
    if not match:
        return None
    pre = match[4]
    parts = []
    for part in pre.split(".") if pre else ():
        if part.isdigit() and len(part) > 1 and part.startswith("0"):
            return None
        parts.append((0, int(part)) if part.isdigit() else (1, part))
    return int(match[1]), int(match[2]), int(match[3]), not pre, tuple(parts)


def parse_json(raw):
    def unique(pairs):
        obj = dict(pairs)
        if len(pairs) != len(obj):
            raise ValueError
        return obj

    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
    except (ValueError, RecursionError):
        raise Problem("Die Updateinformationen sind unlesbar.") from None


def require(condition):
    if not condition:
        raise Problem("Die Updateinformationen passen nicht zu VapiCore.")


def timestamp(value, *, utc=False):
    require(isinstance(value, str) and (not utc or value.endswith("Z")))
    try:
        stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
        require(stamp.tzinfo is not None)
        return stamp.timestamp()
    except (ValueError, OverflowError):
        raise Problem("Ungültiges Datum in den Updateinformationen.") from None


def decode(value):
    require(isinstance(value, str) and value)
    try:
        data = base64.b64decode(value, validate=True)
    except ValueError:
        raise Problem("Die Signatur oder die Updateinformationen sind beschädigt.") from None
    require(base64.b64encode(data).decode("ascii") == value)
    return data


def verify_signature(raw):
    require(0 < len(raw) <= MAX_MANIFEST)
    envelope = parse_json(raw)
    require(
        isinstance(envelope, dict) and set(envelope) == {"schemaVersion", "keyId", "payload", "signature"}
    )
    require(type(envelope["schemaVersion"]) is int and envelope["schemaVersion"] == 1)
    if envelope["keyId"] != KEY_ID:
        raise Problem("Unbekannter Signierschlüssel. Prüfe, ob es einen neueren Helper gibt.")
    payload = decode(envelope["payload"])
    signature = decode(envelope["signature"])
    require(len(payload) <= 64 * 1024 and len(signature) == 64)
    if not shutil.which("openssl"):
        raise Problem("Für die Signaturprüfung wird OpenSSL 3 benötigt.")
    with tempfile.TemporaryDirectory(prefix="vapicore-signature-") as directory:
        folder = Path(directory)
        (folder / "key").write_bytes(PUBLIC_KEY)
        (folder / "signature").write_bytes(signature)
        (folder / "message").write_bytes(CONTEXT + payload)
        result = subprocess.run(
            [
                "openssl",
                "pkeyutl",
                "-verify",
                "-pubin",
                "-keyform",
                "DER",
                "-inkey",
                "key",
                "-sigfile",
                "signature",
                "-rawin",
                "-in",
                "message",
            ],
            cwd=directory,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=10,
        )
        if result.returncode:
            raise Problem("Signaturprüfung fehlgeschlagen. Prüfe die Quelle und deine OpenSSL-Version.")
    return parse_json(payload)


@dataclass(frozen=True)
class Bundle:
    version: str
    name: str
    size: int
    digest: str
    issued: float
    expires: float
    channel: str = "beta"


def check_time(issued, expires):
    now = time.time()
    if issued > now + 300:
        raise Problem("Das Update liegt in der Zukunft. Prüfe die Systemzeit.")
    if now >= expires:
        raise ExpiredOffer(
            "Das Updateangebot ist abgelaufen. Prüfe die Uhrzeit und suche ein neues Angebot."
        )


def verify_manifest(raw, expected, stable, arch):
    info = verify_signature(raw)
    require(
        isinstance(info, dict)
        and set(info)
        == {"schemaVersion", "application", "version", "channel", "issuedAt", "expiresAt", "artifacts"}
    )
    require(type(info["schemaVersion"]) is int and info["schemaVersion"] == 1)
    require(info["application"] == "VapiCore" and info["channel"] in ("stable", "beta"))
    version = info["version"]
    key = semver(version)
    require(key and (expected is None or version == expected))
    require(info["channel"] != "stable" or key[3])
    require(not stable or info["channel"] == "stable")
    issued = timestamp(info["issuedAt"], utc=True)
    expires = timestamp(info["expiresAt"], utc=True)
    require(expires > issued)
    artifacts = info["artifacts"]
    require(isinstance(artifacts, list) and 1 <= len(artifacts) <= 32)
    names, targets = set(), set()
    bundle = None
    for item in artifacts:
        require(isinstance(item, dict))
        target = tuple(item.get(k) for k in ("platform", "arch", "format"))
        name, size, digest = item.get("name"), item.get("size"), item.get("sha256")
        require(all(isinstance(x, str) for x in target) and target not in targets)
        require(isinstance(name, str) and re.fullmatch(r"VapiCore-[a-zA-Z0-9._+-]{1,171}", name))
        require(name.lower() not in names and type(size) is int and 0 < size <= 8192 * MIB)
        require(isinstance(digest, str) and re.fullmatch(r"[a-f0-9]{64}", digest))
        names.add(name.lower())
        targets.add(target)
        if target == ("linux", arch, "flatpak"):
            require(name == f"VapiCore-{version}-linux-{arch}.flatpak")
            bundle = Bundle(version, name, size, digest, issued, expires, info["channel"])
    check_time(issued, expires)
    return bundle


def asset_url(source, version, name):
    key = urllib.parse.quote(version, safe="")
    filename = urllib.parse.quote(name, safe="")
    if source == "GitHub":
        return f"{GH}/releases/download/v{key}/{filename}"
    return f"{GL}/-/releases/v{key}/downloads/{filename}"


class Redirects(urllib.request.HTTPRedirectHandler):
    """Listings stay on their API. Downloads may follow the provider's asset route."""

    max_redirections = 3

    def __init__(self, source, version, name):
        self.source = source
        self.version = version
        self.name = name

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if self.version and len(newurl) <= 8192 and not re.search(r"[\s\\#]", newurl):
            target = urllib.parse.urlsplit(newurl)
            if self.source == "GitHub":
                allowed = (
                    target.scheme == "https"
                    and target.netloc == "release-assets.githubusercontent.com"
                    and target.path.startswith("/github-production-release-asset/")
                )
            else:
                path = "/".join(urllib.parse.quote(x, safe="") for x in (self.version, self.name))
                allowed = (
                    newurl == f"{GL_API}/packages/generic/vapicore/{path}"
                    and req.full_url == asset_url("GitLab", self.version, self.name)
                )
            if allowed:
                return super().redirect_request(req, fp, code, msg, headers, newurl)
        raise Problem("Unerwartete Weiterleitung. Der Download wurde gestoppt.")


@contextmanager
def remote(source, *, page=None, version=None, name=None, timeout=30):
    if page is not None:
        url = f"{APIS[source]}/releases?per_page=20&page={page}"
    else:
        url = asset_url(source, version, name)
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "VapiCore-Flatpak-Helper",
            "Accept-Encoding": "identity",
            "Accept": "application/json" if page else "application/octet-stream",
        },
    )
    opener = urllib.request.build_opener(Redirects(source, version, name))
    try:
        with opener.open(request, timeout=timeout) as response:
            if response.status != 200 or response.headers.get("Content-Encoding", "identity") != "identity":
                raise Problem(f"Unerwartete Antwort von {source}.")
            yield response
    except urllib.error.HTTPError as error:
        error.close()
        if error.code == 404:
            raise Problem(
                f"Die Veröffentlichung ist auf {source} nicht öffentlich verfügbar (404)."
            ) from None
        if error.code in (403, 429):
            raise Problem(
                f"{source} hat die Anfrage abgewiesen ({error.code}). Versuche es später erneut."
            ) from None
        raise Problem(f"{source} meldet HTTP {error.code}.") from None
    except ValueError:
        raise Problem(f"Ungültige Antwort von {source}.") from None
    except (urllib.error.URLError, http.client.HTTPException, ConnectionError, TimeoutError):
        raise Problem(f"Verbindung zu {source} fehlgeschlagen. Prüfe deinen Internetzugang.") from None


def read_limited(stream, limit):
    raw = stream.read(limit + 1)
    if not raw or len(raw) > limit:
        raise Problem("Die Updateinformationen sind leer oder zu groß.")
    return raw


def release_tags(entries, source, stable):
    require(isinstance(entries, list) and len(entries) <= 20)
    for entry in entries:
        require(isinstance(entry, dict) and isinstance(entry.get("tag_name"), str))
        tag = entry["tag_name"]
        if source == "GitHub":
            require(type(entry.get("draft")) is bool and type(entry.get("prerelease")) is bool)
            if entry["draft"] or (stable and entry["prerelease"]):
                continue
        else:
            if entry.get("upcoming_release") or timestamp(entry.get("released_at")) > time.time():
                continue
        key = semver(tag[1:]) if tag.startswith("v") else None
        if key and (not stable or key[3]):
            yield tag[1:]


@contextmanager
def local_file(directory, name):
    path = directory / name
    try:
        flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
        with open(path, "rb", opener=lambda p, _: os.open(p, flags)) as stream:
            require(stat.S_ISREG(os.fstat(stream.fileno()).st_mode))
            yield stream
    except FileNotFoundError:
        raise Problem(f"Im gewählten Ordner fehlt {name}.") from None


def local_uri(text):
    try:
        url = urllib.parse.urlsplit(text)
        if url.netloc not in ("", "localhost") or url.query or url.fragment or not url.path.startswith("/"):
            raise ValueError
        return urllib.parse.unquote(url.path, errors="strict")
    except ValueError:
        raise Problem("Bitte gib einen lokalen Dateipfad an.") from None


def file_from_input(raw):
    """Treat Konsole / Dolphin paste as one path, never as a shell command."""
    text = raw.strip()
    if len(text) > 1 and text[0] == text[-1] and text[0] in ('"', "'"):
        text = text[1:-1]
    if text.startswith("file:"):
        text = local_uri(text)
    elif "://" in text:
        raise Problem("Füge den lokalen Dateipfad ein. Ein Downloadlink reicht hier nicht.")
    if not text or not text.isprintable() or len(text) > 4096:
        raise Problem("Bitte füge genau einen Dateipfad ein.")
    if text.startswith("~/"):
        text = os.path.expanduser(text)
    path = Path(text)
    if path.suffix.lower() != ".flatpak":
        raise Problem("Wähle die heruntergeladene .flatpak-Datei von VapiCore.")
    try:
        if "\\ " in text and not path.exists():
            path = Path(text.replace("\\ ", " "))
        if not stat.S_ISREG(path.lstat().st_mode):
            raise Problem("Bitte wähle die Datei selbst, keine Verknüpfung.")
    except OSError:
        raise Problem("Datei nicht gefunden oder nicht lesbar. Prüfe den Pfad.") from None
    return path.absolute()


def packaged_manifest(version):
    resource = "releases/" + version + ".json"
    try:
        if __spec__ and hasattr(__spec__.loader, "archive"):
            return __spec__.loader.get_data(resource)
        return (Path(__file__).parent / resource).read_bytes()
    except OSError:
        return None


def package_version(name, arch):
    match = re.fullmatch(r"VapiCore-(.+)-linux-([a-z0-9]+)(?: \([0-9]+\))?\.flatpak", name)
    if not match or not semver(match[1]):
        return None
    if match[2] != arch:
        raise Problem("Das Flatpak passt nicht zur Architektur dieses Rechners.")
    return match[1]


def known_offer(version, arch, stable, offers):
    for offer in offers:
        if offer.name == f"VapiCore-{version}-linux-{arch}.flatpak":
            check_time(offer.issued, offer.expires)
            require(not stable or offer.channel == "stable")
            return offer
    raw = packaged_manifest(version)
    return verify_manifest(raw, version, stable, arch) if raw is not None else None


def adjacent_offer(folder, version, arch, stable):
    with local_file(folder, MANIFEST) as stream:
        bundle = verify_manifest(read_limited(stream, MAX_MANIFEST), None, stable, arch)
    if not bundle:
        raise Problem("Im Ordner gibt es kein passendes Flatpak für diesen Rechner.")
    if version and bundle.version != version:
        raise Problem(
            f"{MANIFEST} gehört zu {display(bundle.version)}. "
            f"Lege die Prüfdaten für {display(version)} neben die Flatpak-Datei."
        )
    return bundle


def local_offer(location, arch, stable=False, offers=()):
    """A shared Downloads folder may contain an unrelated update manifest."""
    if location.suffix.lower() != ".flatpak":
        return adjacent_offer(location, None, arch, stable)
    version = package_version(location.name, arch)
    sidecar = location.parent / MANIFEST
    try:
        bundle = known_offer(version, arch, stable, offers) if version else None
    except ExpiredOffer:
        if not sidecar.exists():
            raise
        bundle = None
    if bundle is None:
        if not sidecar.exists():
            raise Problem(
                f"Die Prüfdaten fehlen. Verwende den ursprünglichen Dateinamen oder lege "
                f"{MANIFEST} aus demselben Release neben die Datei."
            )
        bundle = adjacent_offer(location.parent, version, arch, stable)
    if location.lstat().st_size != bundle.size:
        raise Problem(
            f"Die Dateigröße stimmt für VapiCore {display(bundle.version)} nicht. Prüfe den Download."
        )
    return bundle


def release_versions(source, deadline, timeout):
    versions, stable = set(), set()
    complete = True
    for page in range(1, 6):
        if time.monotonic() >= deadline:
            raise Problem("Die Updatesuche hat zu lange gedauert.")
        with remote(source, page=page, timeout=timeout) as response:
            entries = parse_json(read_limited(response, 2 * MIB))
        versions.update(release_tags(entries, source, False))
        stable.update(release_tags(entries, source, True))
        if len(entries) < 20:
            break
    else:
        complete = False
    candidates = sorted(versions, key=lambda version: (semver(version), version), reverse=True)
    return [(v, v in stable) for v in candidates], complete


def release_bundle(source, version, stable, arch, timeout=30):
    with remote(source, version=version, name=MANIFEST, timeout=timeout) as stream:
        return verify_manifest(read_limited(stream, MAX_MANIFEST), version, stable, arch)


def available_bundles(source, arch, current=None, *, stable_only=False, overview=False):
    """Read the release list once. Check at most five offers per channel."""
    timeout = 5 if overview else 30
    deadline = time.monotonic() + (15 if overview else 120)
    versions, complete = release_versions(source, deadline, timeout)
    if stable_only:
        versions = [item for item in versions if item[1]]
    if not complete and (not versions or (current and semver(versions[0][0]) <= semver(current))):
        raise Problem("Die Versionsliste ist unvollständig. Bitte prüfe die Downloads im Projekt.")
    if not versions:
        hint = " Wähle bei Bedarf auch Beta-Versionen." if stable_only else ""
        raise Problem(f"Auf {source} ist noch keine passende Version veröffentlicht." + hint)
    found = set()
    attempts = {True: 0, False: 0}
    for version, stable in versions:
        if current and semver(version) <= semver(current):
            break
        if stable in found or attempts[stable] >= 5:
            continue
        if time.monotonic() >= deadline:
            raise Problem("Die Updatesuche hat zu lange gedauert.")
        attempts[stable] += 1
        bundle = release_bundle(source, version, stable, arch, timeout)
        if bundle:
            found.add(stable)
            yield bundle
    if not found and any(attempts.values()):
        raise Problem("Die geprüften Versionen enthalten kein passendes Linux-Flatpak.")


def find_bundle(source, stable, directory, arch, current=None, offers=()):
    if directory is not None:
        return local_offer(directory, arch, stable, offers)
    ui.note(f"Suche auf {source} nach einer passenden Version …")
    return next(available_bundles(source, arch, current, stable_only=stable), None)


def update_line(installed, source, directory):
    if not source and directory is None:
        return UpdateLine("Offline")
    current = installed.version if installed else None
    try:
        arch = architecture()
        if directory is not None:
            bundles = (local_offer(directory, arch),)
        else:
            bundles = tuple(available_bundles(source, arch, current, overview=True))
    except (Problem, OSError, subprocess.TimeoutExpired):
        return UpdateLine("Updateprüfung nicht möglich", color="warning")
    return describe_updates(installed, bundles)


def describe_updates(installed, bundles):
    current = installed.version if installed else None
    latest = []
    for bundle in sorted(bundles, key=lambda item: item.channel != "stable"):
        if current and semver(bundle.version) <= semver(current):
            continue
        if bundle.channel == "stable":
            latest.append(bundle.version + " Stabil")
        elif semver(bundle.version)[3]:
            latest.append(bundle.version + " Beta")
        else:
            latest.append(display(bundle.version))
    if installed and not current:
        return UpdateLine(
            "Verfügbar" if latest else "Version unbekannt", " / ".join(latest), "warning", bundles
        )
    if latest:
        return UpdateLine(
            "Update verfügbar" if current else "Verfügbar", " / ".join(latest), "success", bundles
        )
    return UpdateLine("Kein Update verfügbar", color="success", offers=bundles)


@contextmanager
def checked_file(bundle, source, directory):
    check_time(bundle.issued, bundle.expires)
    with tempfile.TemporaryDirectory(prefix="vapicore-flatpak-") as temp:
        path = Path(temp) / bundle.name
        if shutil.disk_usage(temp).free < bundle.size:
            raise Problem("Im temporären Ordner ist zu wenig Speicherplatz frei.")
        digest = hashlib.sha256()
        count = 0
        local = directory is not None
        if local:
            selected = directory if directory.suffix.lower() == ".flatpak" else directory / bundle.name
            origin = local_file(selected.parent, selected.name)
        else:
            origin = remote(source, version=bundle.version, name=bundle.name)
        ui.note("Prüfe das Flatpak …" if local else f"Lade das Flatpak von {source} …")
        last_update = 0.0
        deadline = time.monotonic() + 1800
        with origin as stream, path.open("xb") as target:
            while chunk := stream.read(min(256 * 1024, bundle.size + 1 - count)):
                if time.monotonic() >= deadline:
                    raise Problem("Der Download hat zu lange gedauert.")
                count += len(chunk)
                if count > bundle.size:
                    raise Problem("Die Datei ist größer als angegeben.")
                target.write(chunk)
                digest.update(chunk)
                if count == bundle.size or time.monotonic() - last_update > 0.08:
                    ui.progress(count, bundle.size, local)
                    last_update = time.monotonic()
        if count != bundle.size:
            raise Problem("Die Datei ist unvollständig.")
        if digest.hexdigest() != bundle.digest:
            raise Problem("Die SHA-256-Prüfsumme stimmt nicht. Das Paket wird verworfen.")
        check_time(bundle.issued, bundle.expires)
        ui.note("Signatur, Dateigröße und SHA-256 stimmen.")
        yield path


def flatpak_output(*args):
    result = subprocess.run(
        ["flatpak", *args],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        timeout=20,
        text=True,
        errors="replace",
    )
    if result.returncode:
        raise Problem("Flatpak konnte den Installationsstatus nicht ermitteln.")
    return result.stdout.strip()


@dataclass(frozen=True)
class Installation:
    ref: str
    location: Path
    version: str | None


def installation():
    rows = flatpak_output("list", "--user", "--app", "--columns=ref,version")
    matches = [row.split("\t") for row in rows.splitlines() if row.startswith(APP + "/")]
    if not matches:
        return None
    if len(matches) != 1 or not re.fullmatch(r"[a-z0-9._]+/[a-zA-Z0-9._-]+", matches[0][0][len(APP) + 1 :]):
        raise Problem("Mehrere VapiCore-Installationen im Benutzerkonto. Prüfe den Flatpak-Zweig.")
    ref, *fields = matches[0]
    location = Path(flatpak_output("info", "--user", "--show-location", "app/" + ref))
    if not location.is_absolute():
        raise Problem("Flatpak hat keinen Installationsort gemeldet.")
    version = fields[0] if fields and semver(fields[0]) else None
    # Single-file bundles can lack an AppStream version. Read their build stamp.
    resources = location / "files" / "lib" / APP / "resources"
    for filename in ("vapicore-update-release.json", "vapicore-local-flatpak.json"):
        if not (resources / filename).is_file():
            continue
        try:
            with local_file(resources, filename) as stream:
                info = parse_json(read_limited(stream, MAX_MANIFEST))
        except (OSError, Problem):
            # Keep removal available, but never guess a version for repair or update.
            version = None
            break
        build = info.get("build") if isinstance(info, dict) else None
        version = None
        if (
            isinstance(build, dict)
            and info.get("application") == "VapiCore"
            and build.get("format") == "flatpak"
            and build.get("platform") == "linux"
            and semver(build.get("version"))
        ):
            version = build["version"]
        break
    return Installation(ref, location, version)


def app_closed():
    if APP in flatpak_output("ps", "--columns=application").splitlines():
        ui.warn("VapiCore läuft noch. Beende die App vollständig, auch im Infobereich.")
        raise Cancelled


def flatpak_change(command, *args):
    result = subprocess.run(
        ["flatpak", command, "--user", *args, "--noninteractive"],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        errors="replace",
    )
    if result.returncode and "--no-pull" in args and result.stdout:
        runtime = re.search(r"org\.[A-Za-z0-9._]+/[a-zA-Z0-9_]+/[a-zA-Z0-9._-]+", result.stdout)
        if runtime and any(word in result.stdout.lower() for word in ("runtime", "laufzeit")):
            raise Problem(
                f"Die Flatpak-Laufzeit {runtime[0]} fehlt. Installiere sie zuerst mit Internetzugang."
            )
    if result.stdout and result.returncode:
        for line in result.stdout.splitlines()[-4:]:
            ui.note("".join(c for c in line if c.isprintable())[:240])
    if result.returncode in (-2, 130):
        raise Cancelled
    if result.returncode:
        raise Problem(f"Flatpak konnte den Vorgang nicht abschließen (Code {result.returncode}).")


def architecture():
    arch = {"x86_64": "x64", "aarch64": "arm64"}.get(platform.machine())
    if not arch:
        raise Problem("Für die Architektur dieses Rechners ist kein Flatpak vorgesehen.")
    return arch


@dataclass(frozen=True)
class Change:
    previous: Installation | None
    bundle: Bundle | None
    details: tuple[str, ...]
    source: str | None = None
    local: Path | None = None

    @property
    def repair(self):
        return bool(self.previous and self.bundle and self.previous.version == self.bundle.version)

    @property
    def action(self):
        if not self.bundle:
            return "Deinstallieren"
        if self.repair:
            return "Reparieren"
        return "Aktualisieren" if self.previous else "Installieren"

    @property
    def question(self):
        return f"VapiCore {self.action.lower()}?"


def prepare_install(installed, source, stable, directory, offers=(), *, repair=False):
    if installed and not installed.version:
        raise Problem(
            "Die installierte Version ist unlesbar. Eine sichere Reparatur oder Aktualisierung ist nicht möglich. "
            "Du kannst VapiCore deinstallieren und neu installieren. Deine Daten bleiben erhalten."
        )
    if installed and installed.ref != f"{APP}/{platform.machine()}/master":
        raise Problem("Die vorhandene Installation gehört zu einem anderen Flatpak-Zweig.")
    current = installed.version if installed else None
    if repair and not current:
        raise Problem("VapiCore ist für dieses Benutzerkonto nicht installiert.")
    app_closed()
    arch = architecture()
    if repair and directory is None:
        if not source:
            raise Problem("Wähle die Flatpak-Datei der installierten Version.")
        ui.note(f"Suche VapiCore {display(current)} auf {source} …")
        try:
            bundle = release_bundle(source, current, False, arch)
        except Problem as error:
            raise Problem(f"{error} Für die Reparatur kannst du auch „{OFFLINE_TITLE}“ wählen.") from None
    else:
        bundle = find_bundle(source, stable, directory, arch, current, offers)
    if repair and (not bundle or bundle.version != current):
        raise Problem(f"Zur Reparatur brauchst du das Flatpak für VapiCore {display(current)}.")
    if not bundle:
        ui.good(f"Keine neuere Version auf {source} gefunden. Viel Spaß beim Mischen!")
        return
    if current and current != bundle.version:
        if semver(bundle.version) < semver(current):
            ui.warn("Deine installierte Version ist neuer. Sie bleibt erhalten.")
            return
        if semver(bundle.version) == semver(current):
            raise Problem("Für die Reparatur muss auch die Buildkennung übereinstimmen.")
    lines = [f"{display(bundle.version)} · Benutzer · {bundle.size / MIB:.1f} MiB"]
    if current == bundle.version:
        lines.append(
            "Die gleiche Version wird neu installiert. Datenbanken und Einstellungen bleiben erhalten."
        )
    else:
        lines.append("VapiCore kann auf deinen persönlichen Ordner und Geräte zugreifen.")
    if directory is not None:
        lines.append("Offline · Die benötigte Flatpak-Laufzeit muss bereits installiert sein.")
    else:
        lines.append(f"Download von {source} · Flatpak kann benötigte Laufzeitpakete nachladen.")
    return Change(installed, bundle, tuple(lines), source, directory)


def prepare_removal(installed):
    return Change(
        installed,
        None,
        (f"{display(installed.version)} · Benutzer", "Datenbanken und Einstellungen bleiben erhalten."),
    )


def apply(change, path=None):
    previous, bundle = change.previous, change.bundle
    if installation() != previous:
        raise Problem("Die Installation hat sich inzwischen geändert. Bitte wähle sie erneut.")
    app_closed()
    if bundle:
        check_time(bundle.issued, bundle.expires)
        # Reinstall just this verified bundle. A global repair would affect other apps too.
        args = ["--reinstall" if change.repair else "--or-update"]
        if change.local is not None:
            args.extend(["--no-pull", "--no-related"])
        elif change.repair:
            args.append("--no-related")
        ui.note("Flatpak repariert VapiCore …" if change.repair else "Flatpak richtet VapiCore ein …")
        flatpak_change("install", *args, "--bundle", str(path))
    else:
        ui.note("Flatpak entfernt VapiCore …")
        flatpak_change("uninstall", "--app", "--no-related", "app/" + previous.ref)
    actual = installation()
    if actual == previous and not change.repair:
        raise Cancelled
    if bundle:
        if (
            not actual
            or actual.version != bundle.version
            or actual.ref != f"{APP}/{platform.machine()}/master"
        ):
            raise Problem("Die erwartete Version konnte nach der Installation nicht bestätigt werden.")
        action = "repariert" if change.repair else "aktualisiert" if previous else "installiert"
        ui.good(f"VapiCore {display(bundle.version)} erfolgreich {action}. Viel Spaß beim Mischen!")
    elif actual:
        raise Problem("VapiCore ist weiterhin installiert.")
    else:
        ui.good("VapiCore wurde entfernt. Deine Daten bleiben erhalten.")


def execute_change(change):
    if change.bundle:
        with checked_file(change.bundle, change.source, change.local) as path:
            apply(change, path)
    else:
        apply(change)


def ask_change(change):
    if not change:
        return
    for line in change.details:
        ui.note(line)
    ui.confirm(change.question)
    execute_change(change)


def settings(source, stable):
    ui.note("Downloadquelle")
    for number, provider in enumerate(APIS, 1):
        ui.option(number, provider, "✓" if provider == source else "", color=COLORS[action_color(provider)])
    ui.option(3, "Beta-Versionen einbeziehen" if stable else "Nur stabile Versionen", color=6)
    ui.option(0, "Zurück", color=8)
    choice = ui.choose({"0", "1", "2", "3"})
    if choice == "3":
        stable = not stable
    elif choice != "0":
        source = "GitHub" if choice == "1" else "GitLab"
    return source, stable


def perform(choice, installed, source, stable, directory, offers=()):
    try:
        if choice == "remove":
            ask_change(prepare_removal(installed))
            return
        if choice == "offline" or (choice == "repair" and not source):
            raw = input(ui.paint("  " + OFFLINE_PATH_HINT + "  ", 6, True))
            if not raw.strip():
                return
            directory = file_from_input(raw)
            source, stable = None, False
        ask_change(prepare_install(installed, source, stable, directory, offers, repair=choice == "repair"))
    except Cancelled:
        ui.warn("Abgebrochen.")
    except Problem as error:
        if not sys.stdin.isatty():
            raise
        ui.error(str(error))


def start_options(directory):
    if os.geteuid() == 0:
        raise Problem("Starte den Helper in deinem Benutzerkonto ohne sudo.")
    if not shutil.which("flatpak"):
        raise Problem("Flatpak fehlt. Installiere es über die Softwareverwaltung deiner Distribution.")
    source = None if directory else "GitHub"
    installed = installation()
    stable = bool(source and installed and installed.version and semver(installed.version)[3])
    return installed, source, stable


def menu(directory, offline=False):
    installed, source, stable = start_options(directory)
    if offline:
        source = None
    notice = update_line(installed, source, directory)
    while True:
        choice = ui.menu(installed, source, stable, notice, offline)
        if choice == "quit":
            return
        if choice == "settings":
            before = source
            source, stable = settings(source, stable)
            if source != before:
                notice = update_line(installed, source, directory)
            continue
        perform(choice, installed, source, stable, directory, notice.offers)
        if not sys.stdin.isatty():
            return
        input(ui.paint("\n  Eingabetaste für das Menü ", 8))
        refreshed = installation()
        if installed != refreshed:
            installed = refreshed
            if choice == "offline":
                if notice.offers:
                    notice = describe_updates(installed, notice.offers)
            else:
                notice = update_line(installed, source, directory)


def main(interface=None):
    parser = argparse.ArgumentParser(description=TITLE, add_help=False)
    parser.add_argument("-h", "--help", action="help", help="Hilfe anzeigen")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--offline", action="store_true", help="Ohne Onlineprüfung starten")
    group.add_argument(
        "--local", metavar="PFAD", type=Path, help="Menü mit lokaler Datei oder Releaseordner öffnen"
    )
    group.add_argument("--check", metavar="PFAD", type=Path, help="Lokales Paket prüfen und beenden")
    parser.add_argument("--light", action="store_true", help="Farben für helle Terminals")
    if interface is not None:
        parser.add_argument("--plain", action="store_true", help="Einfaches Textmenü verwenden")
    args = parser.parse_args()
    global ui
    ui = Terminal(args.light)
    try:
        if args.check:
            bundle = find_bundle(None, False, args.check, architecture())
            with checked_file(bundle, None, args.check):
                ui.good(f"VapiCore {display(bundle.version)} geprüft. Keine Installation ausgeführt.")
        elif interface and not args.plain and ui.tty and sys.stdin.isatty() and ui.color:
            return interface(args.local, ui.light, args.offline)
        else:
            menu(args.local, args.offline)
        return 0
    except (KeyboardInterrupt, EOFError):
        print()
        ui.warn("Abgebrochen.")
        return 130
    except Problem as error:
        ui.error(str(error))
    except subprocess.TimeoutExpired:
        ui.error("Das System hat nicht rechtzeitig geantwortet.")
    except OSError as error:
        ui.error(f"Systemfehler · {error.strerror or 'Vorgang fehlgeschlagen'}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
