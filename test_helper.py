# SPDX-License-Identifier: GPL-3.0-only
"""Offline tests. Never call Flatpak or a release provider."""

import base64
import hashlib
import importlib.util
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from string import Formatter
from unittest.mock import patch
from urllib.request import Request

sys.path.insert(0, str(Path(__file__).resolve().parent))

import helper_i18n as i18n
import path_paste

spec = importlib.util.spec_from_file_location(
    "helper", Path(__file__).with_name("vapicore-flatpak-helper.py")
)
h = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = h
spec.loader.exec_module(h)

VERSION = "0.2.2-beta"
NAME = f"VapiCore-{VERSION}-linux-x64.flatpak"
DATA = b"small test fixture"
HASH = hashlib.sha256(DATA).hexdigest()
NOW = 1797465600
REF = f"{h.APP}/x86_64/master"
OLD = h.Installation(REF, Path("/old"), "0.2.1-beta")
NEW = h.Installation(REF, Path("/new"), VERSION)
BUNDLE = h.Bundle(VERSION, NAME, len(DATA), HASH, NOW - 60, NOW + 60)


def encoded(value):
    return base64.b64encode(value).decode()


class Offline(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name)
        self.out = io.StringIO()
        for context in (
            redirect_stdout(self.out),
            patch.object(h, "flatpak_change", side_effect=AssertionError("unexpected Flatpak call")),
            patch.object(h, "flatpak_output", side_effect=AssertionError("unexpected Flatpak query")),
            patch.object(
                h.urllib.request, "build_opener", side_effect=AssertionError("unexpected network")
            ),
            patch.object(h.time, "time", return_value=NOW),
            patch.object(h.platform, "machine", return_value="x86_64"),
        ):
            context.__enter__()
            self.addCleanup(context.__exit__, None, None, None)


class Manifest(Offline):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.folder = temp.name
        subprocess.run(
            ["openssl", "genpkey", "-algorithm", "Ed25519", "-out", "ephemeral"], cwd=temp.name, check=True
        )
        cls.public = subprocess.check_output(
            ["openssl", "pkey", "-in", "ephemeral", "-pubout", "-outform", "DER"], cwd=temp.name
        )

    def setUp(self):
        super().setUp()
        key = patch.object(h, "PUBLIC_KEY", self.public)
        key.start()
        self.addCleanup(key.stop)
        self.info = {
            "schemaVersion": 1,
            "application": "VapiCore",
            "version": VERSION,
            "channel": "beta",
            "issuedAt": "2026-12-16T00:00:00.000Z",
            "expiresAt": "2027-01-01T00:00:00.000Z",
            "artifacts": [
                {
                    "platform": "linux",
                    "arch": "x64",
                    "format": "flatpak",
                    "name": NAME,
                    "size": len(DATA),
                    "sha256": HASH,
                }
            ],
        }

    def signed(self, context=b"VapiCore update manifest v1\0"):
        data = json.dumps(self.info).encode()
        (Path(self.folder) / "message").write_bytes(context + data)
        signature = subprocess.check_output(
            ["openssl", "pkeyutl", "-sign", "-rawin", "-inkey", "ephemeral", "-in", "message"],
            cwd=self.folder,
        )
        return json.dumps(
            {
                "schemaVersion": 1,
                "keyId": h.KEY_ID,
                "payload": encoded(data),
                "signature": encoded(signature),
            }
        ).encode()

    def test_signed_local_package(self):
        (self.directory / h.MANIFEST).write_bytes(self.signed())
        (self.directory / NAME).write_bytes(DATA)
        bundle = h.find_bundle(None, False, self.directory, "x64")
        with h.checked_file(bundle, None, self.directory) as path:
            self.assertEqual(path.read_bytes(), DATA)
            self.assertNotEqual(path.parent, self.directory)
        self.assertFalse(path.exists())

    def test_pasted_package_and_offline_confirmation(self):
        chosen = self.directory / "Meine Datei.flatpak"
        chosen.write_bytes(DATA)
        (self.directory / h.MANIFEST).write_bytes(self.signed())
        (self.directory / NAME).write_bytes(b"other file")
        with (
            patch.object(h, "flatpak_output", return_value=""),
            patch.object(h, "installation", side_effect=[OLD, NEW]),
            patch.object(h, "flatpak_change") as change,
        ):
            prepared = h.prepare_install(OLD, None, False, chosen)
            self.assertIn("Offline", prepared.details[-1])
            with patch("builtins.input", return_value="n"), self.assertRaises(h.Cancelled):
                h.ask_change(prepared)
            change.assert_not_called()
            h.execute_change(prepared)
            args = change.call_args.args
            self.assertEqual(
                args[:-1],
                ("install", "--or-update", "--no-pull", "--no-related", "--bundle"),
            )
            self.assertNotEqual(args[-1], str(chosen))
            self.assertFalse(Path(args[-1]).exists())

    def test_single_file_offline_known_release_and_modified_bytes(self):
        chosen = self.directory / NAME.replace(".flatpak", " (1).flatpak")
        chosen.write_bytes(DATA)
        with patch.object(h, "packaged_manifest", return_value=self.signed()) as lookup:
            bundle = h.local_offer(chosen, "x64")
            lookup.assert_called_once_with(VERSION)
        self.assertEqual(bundle, h.verify_manifest(self.signed(), VERSION, False, "x64"))
        chosen.write_bytes(b"!" * len(DATA))
        with self.assertRaisesRegex(h.Problem, "SHA-256"):
            h.execute_change(h.Change(OLD, bundle, (), local=chosen))
        with self.assertRaises(h.Problem):
            h.local_offer(chosen, "arm64")
        with patch.object(h, "packaged_manifest", return_value=self.signed(b"")):
            with self.assertRaises(h.Problem):
                h.local_offer(chosen, "x64")

    def test_unknown_version_needs_proof(self):
        chosen = self.directory / "VapiCore-99.0.0-linux-x64.flatpak"
        chosen.write_bytes(DATA)
        with self.assertRaisesRegex(h.Problem, "VapiCore-update.json"):
            h.local_offer(chosen, "x64")

    def test_downloads_with_previous_release_manifest(self):
        old_name = NAME.replace(VERSION, OLD.version)
        with (
            patch.dict(self.info, version=OLD.version),
            patch.dict(self.info["artifacts"][0], name=old_name),
        ):
            (self.directory / h.MANIFEST).write_bytes(self.signed())
        # Both signed fixtures even have identical sizes and hashes.
        with patch.object(h, "packaged_manifest", return_value=self.signed()):
            for name in (NAME, NAME.replace(".flatpak", " (1).flatpak")):
                chosen = self.directory / name
                chosen.write_bytes(DATA)
                self.assertEqual(h.local_offer(chosen, "x64").version, VERSION)
                chosen.write_bytes(DATA[:-1])
                with self.assertRaises(h.Problem):
                    h.local_offer(chosen, "x64")
        self.assertEqual(h.local_offer(self.directory, "x64").version, OLD.version)

    def test_sidecar_must_match_version_and_architecture(self):
        (self.directory / h.MANIFEST).write_bytes(self.signed())
        for name, reason in (
            ("VapiCore-0.8.0-linux-x64.flatpak", "0.8.0"),
            ("VapiCore-0.8.0-linux-arm64.flatpak", "Architektur"),
        ):
            path = self.directory / name
            path.write_bytes(DATA)
            with self.assertRaisesRegex(h.Problem, reason):
                h.local_offer(path, "x64")

    def test_sidecar_for_new_release_and_signature_renewal(self):
        version = "0.8.0"
        path = self.directory / NAME.replace(VERSION, version)
        path.write_bytes(DATA)
        with (
            patch.dict(self.info, version=version, channel="stable"),
            patch.dict(self.info["artifacts"][0], name=path.name),
        ):
            (self.directory / h.MANIFEST).write_bytes(self.signed())
            self.assertEqual(h.local_offer(path, "x64").version, version)
            with patch.dict(self.info, expiresAt="2026-12-16T20:00:00Z"):
                expired = self.signed()
            with patch.object(h, "packaged_manifest", return_value=expired):
                self.assertEqual(h.local_offer(path, "x64").version, version)
                (self.directory / h.MANIFEST).write_bytes(self.signed(b"bad"))
                with self.assertRaises(h.Problem):
                    h.local_offer(path, "x64")

    def test_new_release_uses_validated_session_metadata_offline(self):
        name = "VapiCore-0.8.0-linux-x64.flatpak"
        chosen = self.directory / name
        chosen.write_bytes(DATA)
        with (
            patch.dict(self.info, version="0.8.0", channel="stable"),
            patch.dict(self.info["artifacts"][0], name=name),
            patch.object(h, "release_versions", return_value=([("0.8.0", True)], True)),
            patch.object(h, "remote", return_value=io.BytesIO(self.signed())),
        ):
            preview = h.update_line(OLD, "GitHub", None)
        self.assertEqual(preview.versions, "0.8.0 Stabil")
        proof = h.local_offer(chosen, "x64", offers=preview.offers)
        with h.checked_file(proof, None, chosen) as path:
            self.assertEqual(path.read_bytes(), DATA)
        with patch.object(h.time, "time", return_value=proof.expires), self.assertRaises(h.Problem):
            h.local_offer(chosen, "x64", offers=preview.offers)

    def test_overview_both_providers_latest_signed_stable_and_beta(self):
        for source in h.APIS:
            versions = ["0.2.3-beta", "0.2.3", "0.2.5-beta", "0.2.4", "0.2.2-beta"]
            entries = [
                dict(tag_name="v" + v, draft=False, prerelease="-" in v, released_at=self.info["issuedAt"])
                for v in versions
            ]
            files = {}
            for v in ["0.2.4", "0.2.5-beta"]:
                with (
                    patch.dict(self.info, version=v, channel="beta" if "-" in v else "stable"),
                    patch.dict(self.info["artifacts"][0], name=NAME.replace(VERSION, v)),
                ):
                    files[v] = self.signed()

            def response(
                provider, *, page=None, version=None, name=None, timeout=None, files=files, entries=entries
            ):
                if page:
                    return io.BytesIO(json.dumps(entries).encode())
                self.assertEqual(name, h.MANIFEST)
                return io.BytesIO(files[version])

            with patch.object(h, "remote", side_effect=response) as get:
                status = h.update_line(OLD, source, None)
                self.assertEqual(status.label, "Update verfügbar")
                self.assertEqual(status.versions, "0.2.4 Stabil / 0.2.5 Beta")
                self.assertEqual(get.call_count, 3)
                self.assertEqual(h.find_bundle(source, True, None, "x64", OLD.version).version, "0.2.4")
                self.assertEqual(
                    h.find_bundle(source, False, None, "x64", OLD.version).version, "0.2.5-beta"
                )
                stable = h.Installation(REF, Path("/current"), "0.2.4")
                self.assertEqual(h.update_line(stable, source, None).versions, "0.2.5 Beta")
                self.assertEqual(h.update_line(None, source, None).label, "Verfügbar")
                self.assertEqual(
                    h.update_line(h.Installation(REF, Path("/current"), "0.2.5"), source, None).label,
                    "Kein Update verfügbar",
                )

    def test_unavailable_or_invalid_is_not_up_to_date(self):
        for error in (h.Problem("Private repo"), TimeoutError()):
            with patch.object(h, "remote", side_effect=error):
                self.assertIn("nicht möglich", h.update_line(OLD, "GitHub", None).label)
        with (
            patch.object(h, "release_versions", return_value=([(VERSION, False)], True)),
            patch.object(h, "remote", return_value=io.BytesIO(self.signed(b"bad"))),
        ):
            self.assertEqual(h.update_line(OLD, "GitHub", None).color, "warning")
        self.assertEqual(h.update_line({}, None, None).label, "Offline")

    def test_signature_domain_key_id_payload_and_limit(self):
        valid = self.signed()
        tampered = json.loads(valid)
        tampered["payload"] = encoded(b"{}")
        for raw in [
            self.signed(b""),
            json.dumps(tampered).encode(),
            valid.replace(h.KEY_ID.encode(), b"fake"),
            valid + b" " * h.MAX_MANIFEST,
            b'{"a":1,"a":2}',
        ]:
            with self.assertRaises(h.Problem):
                h.verify_manifest(raw, VERSION, False, "x64")

    def test_release_binding(self):
        raw = self.signed()
        self.assertIsNone(h.verify_manifest(raw, VERSION, False, "arm64"))
        with self.assertRaises(h.Problem):
            h.verify_manifest(raw, VERSION, True, "x64")
        with self.assertRaises(h.Problem):
            h.verify_manifest(raw, "0.2.3-beta", False, "x64")

    def test_expired_future_wrong_app_and_stable_label(self):
        for change in (
            {"expiresAt": "2026-12-16T20:00:00Z"},
            {"issuedAt": "2026-12-23T00:00:00Z"},
            {"channel": "stable"},
            {"application": "Other"},
        ):
            with patch.dict(self.info, change), self.assertRaises(h.Problem):
                h.verify_manifest(self.signed(), VERSION, False, "x64")

    def test_wrong_package_or_duplicates(self):
        item = self.info["artifacts"][0]
        for change in ({"name": "../x.flatpak"}, {"size": True}, {"sha256": "0" * 63}):
            with patch.dict(item, change), self.assertRaises(h.Problem):
                h.verify_manifest(self.signed(), VERSION, False, "x64")
        self.info["artifacts"].append(dict(item))
        with self.assertRaises(h.Problem):
            h.verify_manifest(self.signed(), VERSION, False, "x64")

    def test_both_release_routes_through_download(self):
        listing = [
            {
                "tag_name": "v" + VERSION,
                "prerelease": True,
                "draft": False,
                "released_at": "2026-12-16T12:00:00Z",
                "url": "https://invalid.invalid/",
            }
        ]
        for source in ("GitHub", "GitLab"):
            blobs = iter((json.dumps(listing).encode(), self.signed(), DATA))
            addresses = []

            def response(request, timeout, addresses=addresses, blobs=blobs):
                addresses.append(request.full_url)
                self.assertNotIn("Authorization", request.headers)
                item = io.BytesIO(next(blobs))
                item.status, item.headers = 200, {}
                return item

            with patch.object(h.urllib.request, "build_opener") as build:
                build.return_value.open.side_effect = response
                bundle = h.find_bundle(source, False, None, "x64", OLD.version)
                with h.checked_file(bundle, source, None) as path:
                    self.assertEqual(path.read_bytes(), DATA)
            self.assertEqual(
                addresses,
                [f"{h.APIS[source]}/releases?per_page=20&page=1"]
                + [h.asset_url(source, VERSION, f) for f in (h.MANIFEST, NAME)],
            )

    def test_repair_exact_release_on_both_sources(self):
        for source in h.APIS:
            with (
                patch.object(h, "flatpak_output", return_value=""),
                patch.object(h, "installation", return_value=NEW),
                patch.object(
                    h, "remote", side_effect=[io.BytesIO(self.signed()), io.BytesIO(DATA)]
                ) as provider,
                patch.object(h, "flatpak_change") as change,
            ):
                prepared = h.prepare_install(NEW, source, True, None, repair=True)
                self.assertEqual(prepared.action, "Reparieren")
                self.assertIn("Datenbanken", prepared.details[1])
                change.assert_not_called()
                h.execute_change(prepared)
                self.assertEqual([x.kwargs["version"] for x in provider.call_args_list], [VERSION, VERSION])
                self.assertEqual([x.kwargs["name"] for x in provider.call_args_list], [h.MANIFEST, NAME])
                self.assertEqual(
                    change.call_args.args[:-1], ("install", "--reinstall", "--no-related", "--bundle")
                )
                self.assertIn("erfolgreich repariert", self.out.getvalue())

    def test_bad_repair_manifest_or_changed_download(self):
        with patch.object(h, "flatpak_output", return_value=""):
            for current, proof in [(OLD, self.signed()), (NEW, self.signed(b"wrong"))]:
                with (
                    patch.object(h, "remote", return_value=io.BytesIO(proof)),
                    self.assertRaises(h.Problem),
                ):
                    h.prepare_install(current, "GitHub", False, None, repair=True)
            with patch.object(
                h, "remote", side_effect=[io.BytesIO(self.signed()), io.BytesIO(b"X" * len(DATA))]
            ):
                action = h.prepare_install(NEW, "GitLab", False, None, repair=True)
                with self.assertRaisesRegex(h.Problem, "SHA-256"):
                    h.execute_change(action)

    def test_offline_same_version_is_a_confirmed_repair(self):
        chosen = self.directory / NAME
        chosen.write_bytes(DATA)
        with (
            patch.object(h, "packaged_manifest", return_value=self.signed()),
            patch.object(h, "flatpak_output", return_value=""),
            patch.object(h, "installation", return_value=NEW),
            patch.object(h, "flatpak_change") as change,
        ):
            for selected in ("offline", "repair"):
                with patch("builtins.input", side_effect=[str(chosen), "j"]):
                    h.perform(selected, NEW, None, False, None)
                self.assertEqual(
                    change.call_args.args[:-1],
                    ("install", "--reinstall", "--no-pull", "--no-related", "--bundle"),
                )
            self.assertEqual(change.call_count, 2)


class Releases(Offline):
    def test_precedence(self):
        versions = ["0.2.1", "0.2.2-beta", "0.2.2-beta.2", "0.2.2-beta.11", "0.2.2", "0.3.0"]
        self.assertEqual(sorted(reversed(versions), key=h.semver), versions)
        self.assertEqual(h.semver("1.0.0"), h.semver("1.0.0+build"))
        for bad in ["v2", "0.2.2-01", "0.2.02", "1.2.3/a", "0.2.2\n", "a" * 81]:
            self.assertIsNone(h.semver(bad))

    def test_beta_drafts_and_upcoming(self):
        base = {"draft": False, "prerelease": False, "released_at": "2026-12-16T00:00:00Z"}
        items = [
            dict(base, tag_name="v1.0.0"),
            dict(base, tag_name="v2.0.0-beta", prerelease=True),
            dict(base, tag_name="v3.0.0", draft=True, upcoming_release=True),
            dict(base, tag_name="v4.0.0", draft=True, released_at="2099-01-01T00:00:00Z"),
        ]
        for provider in h.APIS:
            self.assertEqual(list(h.release_tags(items, provider, True)), ["1.0.0"])
            self.assertEqual(list(h.release_tags(items, provider, False)), ["1.0.0", "2.0.0-beta"])

    def test_redirects(self):
        for provider, target in [
            (
                "GitHub",
                "https://release-assets.githubusercontent.com/github-production-release-asset/a?b=c",
            ),
            ("GitLab", f"{h.GL_API}/packages/generic/vapicore/{VERSION}/{NAME}"),
        ]:
            req = Request(h.asset_url(provider, VERSION, NAME))
            follow = h.Redirects(provider, VERSION, NAME).redirect_request
            self.assertEqual(follow(req, None, 302, "", {}, target).full_url, target)
            for bad in ("http:" + target[6:], "file:///tmp/file", "https://evil.invalid/", target + "#foo"):
                with self.assertRaises(h.Problem):
                    follow(req, None, 302, "", {}, bad)
            with self.assertRaises(h.Problem):
                h.Redirects(provider, None, None).redirect_request(req, None, 302, "", {}, target)

    def test_reject_bad_bytes_and_links(self):
        for data in (DATA[:-1], DATA + b"x", b"!" * len(DATA)):
            (self.directory / NAME).write_bytes(data)
            with self.assertRaises(h.Problem), h.checked_file(BUNDLE, None, self.directory):
                self.fail("unverified file")
        (self.directory / NAME).rename(self.directory / "copy")
        (self.directory / NAME).symlink_to("copy")
        with self.assertRaises(OSError), h.checked_file(BUNDLE, None, self.directory):
            self.fail("followed a symlink")


REAL_CHANGE = h.flatpak_change


class Installations(Offline):
    def test_no_runtime_offline(self):
        with patch.object(h.subprocess, "run") as process:
            process.return_value.returncode = 1
            process.return_value.stdout = "The application requires the runtime org.freedesktop.Platform/x86_64/25.08 which was not found"
            with self.assertRaisesRegex(h.Problem, "Laufzeit"):
                REAL_CHANGE("install", "--no-pull", "--bundle", "example.flatpak")

    def test_paste_formats_and_invalid_paths(self):
        chosen = self.directory / "weiß & grün 1.flatpak"
        chosen.write_bytes(DATA)
        link = self.directory / "link.flatpak"
        link.symlink_to(chosen)
        for text in [
            str(chosen),
            '"' + str(chosen) + '"',
            "'" + str(chosen) + "'",
            str(chosen).replace(" ", "\\ "),
            chosen.as_uri(),
        ]:
            self.assertEqual(h.file_from_input(text), chosen)
        with patch.dict(os.environ, HOME=str(self.directory)):
            self.assertEqual(h.file_from_input("~/" + chosen.name), chosen)
        for text in [
            "",
            "a.txt",
            "https://invalid.invalid/x.flatpak",
            "file://host/a.flatpak",
            str(chosen) + "\n" + str(chosen),
            str(link),
            str(self.directory),
            "\0.flatpak",
            "missing.flatpak",
        ]:
            with self.assertRaises(h.Problem):
                h.file_from_input(text)

    def test_user_only_and_flatpak_failure(self):
        for command in ("install", "uninstall"):
            with patch.object(h.subprocess, "run") as process:
                process.return_value.returncode = 0
                REAL_CHANGE(command, "target")
                self.assertEqual(
                    process.call_args.args[0], ["flatpak", command, "--user", "target", "--noninteractive"]
                )
                process.return_value.returncode = 1
                process.return_value.stdout = ""
                with self.assertRaises(h.Problem):
                    REAL_CHANGE(command, "target")
        with patch.object(h.os, "geteuid", return_value=0), self.assertRaisesRegex(h.Problem, "ohne sudo"):
            h.start_options(None)

    def test_user_installation_and_build_metadata(self):
        folder = self.directory / "files" / "lib" / h.APP / "resources"
        folder.mkdir(parents=True)
        for marker in ["vapicore-local-flatpak.json", "vapicore-update-release.json"]:
            path = folder / marker
            path.write_text(
                json.dumps(
                    {
                        "application": "VapiCore",
                        "build": {"format": "flatpak", "platform": "linux", "version": VERSION},
                    }
                )
            )
            outputs = [f"{h.APP}.Other/x86_64/master\n{REF}", str(self.directory)]
            with patch.object(h, "flatpak_output", side_effect=outputs) as read:
                self.assertEqual(h.installation(), h.Installation(REF, self.directory, VERSION))
                self.assertEqual(
                    [call.args for call in read.call_args_list],
                    [
                        ("list", "--user", "--app", "--columns=ref,version"),
                        ("info", "--user", "--show-location", "app/" + REF),
                    ],
                )
            path.unlink()

    def test_damaged_version_stamp_does_not_trap_user(self):
        folder = self.directory / "files" / "lib" / h.APP / "resources"
        folder.mkdir(parents=True)
        for data in (b"damaged", b'{"build": {}}'):
            (folder / "vapicore-update-release.json").write_bytes(data)
            with patch.object(h, "flatpak_output", side_effect=[REF, str(self.directory)]):
                installed = h.installation()
            self.assertIsNone(installed.version)
            self.assertEqual(h.prepare_removal(installed).action, "Deinstallieren")
            for repair in (False, True):
                with self.assertRaisesRegex(h.Problem, "unlesbar"):
                    h.prepare_install(installed, "GitHub", False, None, repair=repair)

    def test_first_install_and_update(self):
        for initial in (None, OLD):
            with (
                patch.object(h, "flatpak_output", return_value=""),
                patch.object(h, "flatpak_change") as change,
                patch.object(h, "installation", side_effect=[initial, NEW]),
            ):
                h.apply(h.Change(initial, BUNDLE, ()), self.directory / NAME)
                change.assert_called_once_with(
                    "install", "--or-update", "--bundle", str(self.directory / NAME)
                )

    def test_uninstall_exact_target(self):
        with (
            patch("builtins.input", return_value="j"),
            patch.object(h, "flatpak_output", return_value=""),
            patch.object(h, "installation", side_effect=[OLD, None]),
            patch.object(h, "flatpak_change") as change,
        ):
            h.ask_change(h.prepare_removal(OLD))
            change.assert_called_once_with("uninstall", "--app", "--no-related", "app/" + REF)

    def test_confirm_required(self):
        for answer in ["", "n", "1", "yes please"]:
            with patch("builtins.input", return_value=answer), self.assertRaises(h.Cancelled):
                h.ask_change(h.prepare_removal(OLD))
        with (
            patch.object(h, "flatpak_output", return_value=""),
            patch.object(h, "find_bundle", return_value=BUNDLE),
            patch("builtins.input", return_value="n"),
        ):
            for installed in (None, OLD, NEW):
                with self.assertRaises(h.Cancelled):
                    h.ask_change(h.prepare_install(installed, None, False, self.directory))

    def test_changed_install_and_running_app(self):
        for change in (h.prepare_removal(OLD), h.Change(OLD, BUNDLE, ()), h.Change(NEW, BUNDLE, ())):
            other = NEW if change.previous == OLD else OLD
            with patch.object(h, "installation", return_value=other), self.assertRaises(h.Problem):
                h.apply(change, self.directory / NAME)
            with (
                patch.object(h, "installation", return_value=change.previous),
                patch.object(h, "flatpak_output", return_value=h.APP),
                self.assertRaises(h.Cancelled),
            ):
                h.apply(change, self.directory / NAME)

    def test_no_downgrades(self):
        with (
            patch.object(h, "flatpak_output", return_value=""),
            patch.object(h, "find_bundle", return_value=BUNDLE),
        ):
            future = h.Installation(REF, Path("/future"), "0.2.3-beta")
            self.assertIsNone(h.prepare_install(future, None, False, self.directory))
            self.assertIn("neuer", self.out.getvalue())
            for installed in (OLD, future, None, h.Installation(REF, Path("/unknown"), None)):
                with self.assertRaises(h.Problem):
                    h.prepare_install(installed, None, False, self.directory, repair=True)
            with self.assertRaises(h.Problem):
                h.prepare_install(
                    h.Installation(REF, Path("/same"), VERSION + "+other"), None, False, self.directory
                )

    def test_no_success_after_failed_or_missing_change(self):
        for before, after, error in [
            (OLD, OLD, h.Cancelled),
            (OLD, None, h.Problem),
            (NEW, None, h.Problem),
            (NEW, OLD, h.Problem),
        ]:
            with (
                patch.object(h, "installation", side_effect=[before, after]),
                patch.object(h, "flatpak_output", return_value=""),
                patch.object(h, "flatpak_change"),
                self.assertRaises(error),
            ):
                h.apply(h.Change(before, BUNDLE, ()), self.directory / NAME)
        self.assertNotIn("erfolgreich", self.out.getvalue())


class Interface(Offline):
    def test_terminal_sizes(self):
        for cols, lines in [(42, 16), (56, 20), (80, 24), (90, 28), (132, 42)]:
            for light in (False, True):
                term = h.Terminal(light)
                term.color = True
                out = io.StringIO()
                with (
                    patch.object(
                        h.shutil, "get_terminal_size", return_value=os.terminal_size((cols, lines))
                    ),
                    patch("builtins.input", return_value="0"),
                    redirect_stdout(out),
                ):
                    self.assertEqual(term.menu(NEW, "GitHub", False), "quit")
                text = re.sub(r"\033\[[0-9;]*m", "", out.getvalue())
                self.assertIn(h.TITLE, text)
                self.assertLess(len(text.splitlines()), lines)
                self.assertLess(max(map(len, text.splitlines())), cols)
                if cols >= 55:
                    self.assertIn("█", text)

    def test_plain_text_and_invalid_input(self):
        with (
            patch.dict(os.environ, {"NO_COLOR": "1"}),
            patch("builtins.input", side_effect=["x", "9", "0"]),
        ):
            self.assertEqual(h.Terminal().menu(None, "GitHub", False), "quit")
            self.assertIn("Nummern", self.out.getvalue())
            self.assertNotIn("\033[", self.out.getvalue())

    def test_flip_source_or_channel(self):
        with patch("builtins.input", side_effect=["2", "3", "0"]):
            self.assertEqual(h.settings("GitHub", False), ("GitLab", False))
            self.assertEqual(h.settings("GitLab", False), ("GitLab", True))
            self.assertEqual(h.settings("GitHub", False), ("GitHub", False))

    def test_show_issues(self):
        h.ui.error("Test")
        self.assertIn(f"{h.GH}/issues", self.out.getvalue())
        self.assertIn(f"{h.GL}/-/issues", self.out.getvalue())


class Languages(unittest.TestCase):
    def setUp(self):
        self.addCleanup(i18n.set_language, "de")

    def test_version_without_flatpak_or_network(self):
        out = io.StringIO()
        with (
            patch.object(sys, "argv", ["helper", "--version"]),
            patch.object(h, "start_options", side_effect=AssertionError("unexpected Flatpak call")),
            patch.object(h, "remote", side_effect=AssertionError("unexpected network call")),
            redirect_stdout(out),
            self.assertRaises(SystemExit) as result,
        ):
            h.main()
        self.assertEqual(result.exception.code, 0)
        self.assertEqual(out.getvalue().strip(), f"{h.TITLE} {h.HELPER_VERSION}")

    def test_catalogue_and_parameters(self):
        def fields(text):
            return sorted(field for _, field, _, _ in Formatter().parse(text) if field)

        for key, row in i18n.MESSAGES.items():
            self.assertEqual(len(row), len(i18n.LANGUAGES), key)
            for code, text in zip(i18n.LANGUAGES, row):
                i18n.set_language(code)
                self.assertTrue(text.strip(), key)
                self.assertEqual(fields(text), fields(row[0]), key)
                self.assertTrue(i18n.tr(key, **dict.fromkeys(fields(text), "example")))

    def test_system_and_session(self):
        for tag, code in (
            ("de_CH.UTF-8", "de"),
            ("es-MX", "es"),
            ("fr_CA.UTF-8", "fr"),
            ("C", "en"),
            ("en_GB", "en"),
            ("nb_NO", "en"),
        ):
            with patch.dict(os.environ, {"LANG": tag}, clear=True):
                self.assertEqual(i18n.system_language(), code)
        with patch.dict(
            os.environ, {"LC_ALL": "es_ES", "LC_MESSAGES": "fr_FR", "LANG": "de_DE"}, clear=True
        ):
            self.assertEqual(i18n.system_language(), "es")
        for code, word in zip(i18n.LANGUAGES, ("ja", "yes", "oui", "sí")):
            i18n.set_language(code)
            self.assertTrue(i18n.is_yes(word.upper()))
            self.assertTrue(i18n.is_yes(word[0]))
            for invalid in ("", "no", "n", "x", "0"):
                self.assertFalse(i18n.is_yes(invalid))
            for change in (
                h.prepare_removal(OLD),
                h.Change(None, BUNDLE, ()),
                h.Change(OLD, BUNDLE, ()),
                h.Change(NEW, BUNDLE, ()),
            ):
                self.assertIn("VapiCore", change.question)
                self.assertTrue(change.action)
                self.assertTrue(i18n.tr("done_" + change.operation, version=VERSION))

    def test_plain_menu_language_does_not_repeat_update_check(self):
        out = io.StringIO()
        with (
            patch.object(h, "start_options", return_value=(None, "GitHub", False)),
            patch.object(h, "update_line", return_value=h.UpdateLine("unavailable")) as check,
            patch.object(h, "perform") as perform,
            patch("builtins.input", side_effect=["4", "4", "4", "4", "0"]),
            redirect_stdout(out),
        ):
            h.menu(None)
        check.assert_called_once()
        perform.assert_not_called()
        for name in i18n.NAMES:
            self.assertIn(name, out.getvalue())
        self.assertIn("Falló la búsqueda de actualizaciones", out.getvalue())
        self.assertEqual(i18n.language_name(), "German")


class Clipboard(unittest.TestCase):
    def test_no_display_does_not_spawn_reader(self):
        with patch.dict(os.environ, {}, clear=True), patch.object(path_paste, "read_text") as reader:
            self.assertIsNone(path_paste.clipboard_text())
            reader.assert_not_called()

    def test_wayland_and_kde_fallback(self):
        with (
            patch.dict(os.environ, {"WAYLAND_DISPLAY": "test", "XDG_CURRENT_DESKTOP": "KDE"}, clear=True),
            patch.object(path_paste.shutil, "which", side_effect=lambda name: name),
            patch.object(
                path_paste, "read_text", side_effect=[None, "file:///tmp/Caf%C3%A9.flatpak\n"]
            ) as reader,
        ):
            raw = path_paste.clipboard_text()
            self.assertEqual(h.parse_path(raw), Path("/tmp/Café.flatpak"))
            self.assertEqual([call.args[0][0] for call in reader.call_args_list], ["wl-paste", "qdbus-qt6"])

    def test_reader_failure_timeout_and_bounds(self):
        for program, expected in (
            ("print('test file.flatpak')", "test file.flatpak\n"),
            ("import sys; sys.exit(1)", None),
            ("print('x'*20000)", ""),
            ("import time; time.sleep(10)", None),
        ):
            command = [sys.executable, "-IS", "-c", program]
            budget = 0.1 if "sleep" in program else 2
            self.assertEqual(path_paste.read_text(command, time.monotonic() + budget), expected)

    def test_never_join_multiple_uris_or_truncate_clipboard(self):
        for raw in (
            "file:///tmp/a.flatpak\nfile:///tmp/b.flatpak",
            "file:///tmp/new%0Aline.flatpak",
            "file://remote/test.flatpak",
            "file:///tmp/" + "%61" * 1500 + ".flatpak",
        ):
            with self.assertRaises(h.Problem):
                h.parse_path(raw)


if __name__ == "__main__":
    unittest.main()
