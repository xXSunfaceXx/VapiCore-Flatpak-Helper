# SPDX-License-Identifier: GPL-3.0-only
"""Test the actual packaged UI. No network or changes to Flatpak."""

import sys
from threading import Event
import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).with_name("VapiCore-Flatpak-Helper.pyz")))

import helper as core
import helper_i18n as i18n
import path_paste
from textual import events
from textual_ui import Helper, Output, UpdatesReady

OLD = core.Installation(f"{core.APP}/x86_64/master", Path("/old"), "0.2.1-beta")
NEW = core.Installation(OLD.ref, Path("/new"), "0.2.2-beta")


def screen_lines(app):
    return [strip.text.rstrip() for strip in app.screen._compositor.render_strips()]


class Interface(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        i18n.set_language("de")
        self.addCleanup(i18n.set_language, "de")
        self.clipboard = stack.enter_context(patch.object(path_paste, "clipboard_text", return_value=None))
        self.start = stack.enter_context(
            patch.object(core, "start_options", return_value=(OLD, "GitHub", False))
        )
        for fn in ("flatpak_change", "flatpak_output", "remote"):
            stack.enter_context(patch.object(core, fn, side_effect=AssertionError(fn)))
        self.updates = stack.enter_context(
            patch.object(core, "update_line", return_value=core.UpdateLine("up_to_date"))
        )
        self.stack = stack

    def init(self, light=False, offline=False):
        app = Helper(None, light, offline)
        self.stack.enter_context(patch.object(core, "ui", Output(app)))
        return app

    async def test_updates_placement_and_menu_colors(self):
        self.updates.return_value = core.UpdateLine(
            "new_update",
            (
                core.Bundle("0.2.4", "stable.flatpak", 7, "0" * 64, 1, 2, "stable"),
                core.Bundle("0.2.5-beta", "beta.flatpak", 7, "0" * 64, 1, 2),
            ),
            "success",
        )
        for light in (False, True):
            app = self.init(light)
            async with app.run_test(size=(160, 40)) as pilot:
                colors = app.swatches
                for w, h in [(160, 40), (80, 24), (55, 20), (42, 16)]:
                    await pilot.resize_terminal(w, h)
                    await pilot.pause()
                    lines = screen_lines(app)
                    installed = next(i for i, line in enumerate(lines) if "Installiert" in line)
                    self.assertIn("Update verfügbar", lines[installed + 1])
                    self.assertIn("0.2.5 Beta", "\n".join(lines))
                    self.assertIn("Beenden", "\n".join(lines))
                    if w >= 80:
                        self.assertIn(self.updates.return_value.versions, lines[installed + 1])
                        self.assertIn(i18n.tr("offline_install"), "\n".join(lines))
                self.assertEqual(
                    [c.tone for c in app.choices],
                    [
                        colors.success,
                        colors.accent,
                        colors.danger,
                        colors.accent,
                        colors.warning,
                        colors.accent,
                        colors.muted,
                    ],
                )
                await pilot.press("3")
                self.assertEqual(app.choices[0].tone, colors.danger)
                self.assertEqual(app.choices[1].tone, colors.muted)

    async def test_offline_path_paste_direct_confirmation_and_cancel(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "Test mit Leerzeichen 123.flatpak"
            path.write_bytes(b"fixture")
            app = self.init()
            bundle = core.Bundle(NEW.version, "test.flatpak", 7, "0" * 64, 1, 2)
            change = core.Change(OLD, bundle, ("Offline",), local=path)
            with (
                patch.object(core, "prepare_install", return_value=change) as prepare,
                patch.object(core, "execute_change") as apply,
            ):
                async with app.run_test(size=(80, 24)) as pilot:
                    await pilot.press("5")
                    self.assertIs(app.focused, app.path_input)
                    await pilot.press("q", "1", "space", "0")
                    self.assertEqual(app.path_input.value, "q1 0")
                    app.path_input.value = ""
                    app.path_input.post_message(events.Paste(path.as_uri()))
                    await pilot.pause()
                    await pilot.press("enter")
                    await pilot.pause()
                    prepare.assert_called_once_with(OLD, None, False, path, (), repair=False)
                    self.assertEqual(app.page, "confirm")
                    self.assertEqual(app.focused.command, "back")
                    await pilot.press("enter")
                    self.assertEqual(app.page, "home")
                    self.assertEqual(app.path_input.value, "")
                    apply.assert_not_called()

    async def test_repair_online_and_offline(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "Testdatei.flatpak"
            path.write_bytes(b"fixture")
            bundle = core.Bundle(OLD.version, "test.flatpak", 7, "0" * 64, 1, 2)
            for offline in (False, True):
                app = self.init(offline=offline)
                change = core.Change(OLD, bundle, ("Datenbanken und Einstellungen bleiben erhalten.",))
                with (
                    patch.object(core, "prepare_install", return_value=change) as prepare,
                    patch.object(core, "execute_change") as apply,
                    patch.object(core, "installation", return_value=OLD),
                ):
                    async with app.run_test(size=(80, 24)) as pilot:
                        await pilot.press("2")
                        if offline:
                            self.assertIs(app.focused, app.path_input)
                            app.path_input.value = str(path)
                            await pilot.press("enter")
                        await pilot.pause()
                        self.assertTrue(prepare.call_args.kwargs["repair"])
                        self.assertEqual(prepare.call_args.args[1], None if offline else "GitHub")
                        self.assertEqual(prepare.call_args.args[3], path if offline else None)
                        self.assertEqual(app.page, "confirm")
                        self.assertEqual(app.choices[0].title, "Reparieren")
                        self.assertIn("VapiCore reparieren?", app.message.content.plain)
                        self.assertEqual(app.focused.command, "back")
                        apply.assert_not_called()
                        await pilot.press("1")
                        await pilot.pause()
                        apply.assert_called_once_with(change)
                        self.assertEqual(app.page, "result")

    async def test_offline_mode_no_lookup_and_bad_input(self):
        app = self.init(offline=True)
        async with app.run_test(size=(80, 24)) as pilot:
            self.assertEqual(
                [item[3] for item in app.items], ["offline", "repair", "remove", "language", "quit"]
            )
            await pilot.press("1")
            app.path_input.post_message(events.Paste("one.flatpak\ntwo.flatpak"))
            await pilot.pause()
            self.assertIn("genau einen", app.message.content.plain)
            self.assertFalse(app.path_input.value)
            app.path_input.value = "https://invalid.invalid/x.flatpak"
            await pilot.press("enter")
            self.assertIn("lokalen Dateipfad", app.message.content.plain)
            await pilot.press("escape")
            self.assertEqual(app.page, "home")
            self.updates.assert_not_called()

    async def test_stale_lookup_cannot_replace_new_source(self):
        app = self.init()
        async with app.run_test() as pilot:
            previous = app.generation
            await pilot.press("4", "2", "escape")
            app.post_message(UpdatesReady(previous, core.UpdateLine("offline")))
            await pilot.pause()
            self.assertNotEqual(app.notice.label, "Offline")
            self.assertEqual(self.updates.call_count, 2)

    async def test_responsive_monochrome_header(self):
        app = self.init()
        async with app.run_test(size=(160, 40)) as pilot:
            await pilot.press("down")
            for width, height in [(160, 40), (80, 24), (55, 20), (42, 16), (90, 33)]:
                await pilot.resize_terminal(width, height)
                await pilot.pause()
                rows = screen_lines(app)
                self.assertRegex("\n".join(rows), r"Installiert +0\.2\.1 Beta · Benutzer")
                self.assertNotIn("Nicht installiert", "\n".join(rows))
                self.assertIn("Beenden", "\n".join(rows))
                self.assertEqual(app.focused.command, "repair")
                self.assertLessEqual(app.choices[-1].region.bottom, height)
                if width >= 55:
                    self.assertTrue(app.mark.display)
                    self.assertLessEqual(abs(app.mark.size.width - app.mark.size.height * app.ratio), 0.51)
                    for span in app.mark.content.spans:
                        for color in (span.style.color, span.style.bgcolor):
                            r, g, b = color.get_truecolor()
                            self.assertEqual(r, g)
                            self.assertEqual(g, b)

    async def test_sources_mouse_keyboard_and_back(self):
        app = self.init(True)
        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.click("#row3", offset=(6, 0))
            self.assertEqual(app.page, "settings")
            await pilot.click("#row1", offset=(5, 0))
            self.assertEqual(app.source, "GitLab")
            await pilot.press("3", "escape")
            self.assertTrue(app.stable)
            self.assertEqual(app.page, "home")
            self.assertIn("GitLab · Stabil", "\n".join(screen_lines(app)))

    async def test_uninstall_has_one_confirmation_and_can_be_cancelled(self):
        app = self.init()
        async with app.run_test() as pilot:
            self.assertNotIn("System", "\n".join(screen_lines(app)))
            await pilot.press("3")
            self.assertEqual(app.pending.previous, OLD)
            self.assertEqual(app.pending.action, "Deinstallieren")
            self.assertEqual(app.focused.command, "back")
            await pilot.press("enter")
            self.assertIsNone(app.pending)
            self.assertEqual(app.page, "home")

    async def test_fresh_installation_in_user_account(self):
        self.start.return_value = (None, "GitHub", False)
        app = self.init()
        async with app.run_test():
            self.assertEqual(
                [x[-1] for x in app.items], ["install", "settings", "offline", "language", "quit"]
            )
            self.assertNotIn("System", "\n".join(screen_lines(app)))

    async def test_no_install_and_local_menu(self):
        self.start.return_value = (None, None, False)
        app = self.init()
        async with app.run_test() as pilot:
            self.assertIn("Nicht installiert", "\n".join(screen_lines(app)))
            self.assertEqual([x[-1] for x in app.items], ["install", "language", "quit"])
            await pilot.press("3")
            self.assertEqual(app.page, "home")

    async def test_confirm_then_refresh(self):
        app = self.init()
        bundle = core.Bundle(NEW.version, "test.flatpak", 456, "0" * 64, 1, 2)
        update = core.Change(OLD, bundle, ("Benutzer",), source="GitHub")

        def execute(*args):
            core.ui.progress(16, 16, False)
            core.ui.good("Erfolgreich aktualisiert.")

        with (
            patch.object(core, "prepare_install", return_value=update),
            patch.object(core, "execute_change", side_effect=execute) as change,
            patch.object(core, "installation", return_value=NEW),
        ):
            async with app.run_test() as pilot:
                await pilot.press("1")
                await pilot.pause()
                self.assertEqual(app.page, "confirm")
                await pilot.press("enter")
                change.assert_not_called()
                await pilot.press("1")
                await pilot.pause()
                await pilot.click("#row0", offset=(4, 0))
                await pilot.pause()
                self.assertEqual(app.page, "result")
                self.assertIn("Erfolgreich", app.message.content.plain)
                self.assertEqual(app.installed, NEW)
                change.assert_called_once_with(update)

    async def test_failure_is_visible_with_issue_links(self):
        app = self.init()
        with patch.object(core, "prepare_install", side_effect=core.Problem("Keine Verbindung.")):
            async with app.run_test() as pilot:
                await pilot.press("enter")
                await pilot.pause()
                self.assertEqual(app.page, "error")
                for phrase in ("Keine Verbindung.", core.GH + "/issues", core.GL + "/-/issues"):
                    self.assertIn(phrase, app.message.content.plain)
                await pilot.press("escape")
                self.assertEqual(app.page, "home")

    async def test_language_row_switches_live_without_lookup(self):
        versions = (core.Bundle("0.3.0", "stable.flatpak", 1, "0" * 64, 1, 2, "stable"),)
        self.updates.return_value = core.describe_updates(OLD, versions)
        app = self.init()
        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.pause()
            self.assertEqual(app.items[-2][1:], ("Sprache", "German", "language"))
            self.assertEqual(app.items[-1][3], "quit")
            await pilot.press("4", "2", "3", "escape")
            self.assertEqual(app.source, "GitLab")
            self.assertTrue(app.stable)
            for index, (language, name, quit_label, update, version) in enumerate(
                (
                    ("Language", "English", "Quit", "Update available", "0.3.0 Stable"),
                    ("Langue", "Français", "Quitter", "Mise à jour disponible", "0.3.0 Stable"),
                    ("Idioma", "Español", "Salir", "Actualización disponible", "0.3.0 Estable"),
                    ("Sprache", "German", "Beenden", "Update verfügbar", "0.3.0 Stabil"),
                )
            ):
                if index == 1:
                    await pilot.press("enter")
                elif index == 2:
                    await pilot.press("6")
                else:
                    await pilot.click("#row5", offset=(5, 0))
                await pilot.pause()
                self.assertEqual(app.items[-2][1:], (language, name, "language"))
                self.assertEqual(app.focused.command, "language")
                self.assertEqual(app.items[-1][1], quit_label)
                text = "\n".join(screen_lines(app))
                for label in (update, name, version, quit_label, "GitLab"):
                    self.assertIn(label, text)
                self.assertTrue(app.stable)
            self.assertEqual(self.updates.call_count, 2)
            self.clipboard.assert_not_called()

    async def test_all_locales_small_terminal_and_delayed_status(self):
        app = self.init(light=True)
        async with app.run_test(size=(42, 16)) as pilot:
            for paste, cancel, err in (
                ("Paste", "Cancel", "local file path"),
                ("Coller", "Annuler", "chemin du fichier"),
                ("Pegar", "Cancelar", "ruta del archivo"),
                ("Einfügen", "Abbrechen", "lokalen Dateipfad"),
            ):
                await pilot.press("6")
                app.post_message(
                    UpdatesReady(app.generation, core.UpdateLine("unavailable", color="warning"))
                )
                await pilot.pause()
                self.assertIn(i18n.tr("unavailable"), app.identity.content.plain)
                self.assertIn(i18n.language_name(), "\n".join(screen_lines(app)))
                self.assertIn(i18n.tr("quit"), "\n".join(screen_lines(app)))
                await pilot.press("3")
                self.assertEqual(app.focused.title, cancel)
                await pilot.press("escape", "5")
                self.assertIn(paste, "\n".join(screen_lines(app)))
                self.assertGreater(app.path_input.content_size.width, 12)
                self.assertEqual(app.paste_button.region.y, app.path_input.region.y)
                self.assertGreaterEqual(app.paste_button.region.x, app.path_input.region.right)
                self.clipboard.return_value = "https://example.invalid/x.flatpak"
                await pilot.press("ctrl+v")
                await pilot.pause()
                self.assertIn(err, app.message.content.plain)
                self.assertFalse(app.path_input.value)
                await pilot.press("escape")

    async def test_system_paste_keyboard_mouse_button_and_native(self):
        app = self.init(offline=True)
        with (
            patch.object(core, "prepare_install") as prepare,
            patch.object(core, "execute_change") as apply,
        ):
            async with app.run_test(size=(80, 24)) as pilot:
                await pilot.press("ctrl+v")
                self.clipboard.assert_not_called()
                await pilot.press("1")
                self.clipboard.return_value = "/tmp/Café libre.flatpak\n"
                await pilot.press("ctrl+v")
                await pilot.pause()
                self.assertEqual(app.path_input.value, "/tmp/Café libre.flatpak")
                self.clipboard.return_value = "file:///tmp/Die%20Datei.flatpak"
                await pilot.click("#path", offset=(3, 1), button=3)
                await pilot.pause()
                self.assertEqual(app.path_input.value, self.clipboard.return_value)
                self.clipboard.return_value = "'/tmp/Noch eine.flatpak'"
                await pilot.click("#paste", offset=(2, 1))
                await pilot.pause()
                self.assertEqual(app.path_input.value, self.clipboard.return_value)
                self.assertIs(app.focused, app.path_input)
                self.assertEqual(app.path_input.cursor_position, len(app.path_input.value))
                app.path_input.post_message(events.Paste("/tmp/autre.flatpak\r\n"))
                await pilot.pause()
                self.assertEqual(app.path_input.value, "/tmp/autre.flatpak")
                self.assertEqual(self.clipboard.call_count, 3)
                self.assertEqual(app.page, "path")
                prepare.assert_not_called()
                apply.assert_not_called()

    async def test_failed_or_invalid_paste_leaves_input_untouched(self):
        app = self.init(offline=True)
        async with app.run_test() as pilot:
            await pilot.press("2")
            app.path_input.value = "/tmp/keep.flatpak"
            for bad in (
                None,
                "",
                "unrelated text",
                "one.flatpak\ntwo.flatpak",
                "/tmp/\x1b.flatpak",
                "a" * 4100 + ".flatpak",
            ):
                self.clipboard.return_value = bad
                await pilot.press("ctrl+v")
                await pilot.pause()
                self.assertEqual(app.path_input.value, "/tmp/keep.flatpak")
                self.assertEqual(app.message.content.style, app.swatches.danger)
                if bad is None:
                    self.assertIn("Strg+Umschalt+V", app.message.content.plain)
            self.clipboard.return_value = "/tmp/next.flatpak"
            await pilot.press("ctrl+v")
            await pilot.pause()
            self.assertEqual(app.path_input.value, "/tmp/next.flatpak")
            self.assertIn("reparieren", app.message.content.plain)
            self.assertEqual(app.message.content.style, app.swatches.warning)

    async def test_delayed_paste_cannot_overwrite_typing_or_another_visit(self):
        app = self.init(offline=True)
        async with app.run_test() as pilot:
            await pilot.press("1")
            for leave in (False, True):
                unblock = Event()

                def read():
                    unblock.wait(timeout=3)
                    return "/tmp/stale.flatpak"

                self.clipboard.side_effect = read
                try:
                    await pilot.press("ctrl+v")
                    if leave:
                        await pilot.press("escape", "1")
                    else:
                        await pilot.press("n")
                finally:
                    unblock.set()
                await app.workers.wait_for_complete()
                await pilot.pause()
                self.assertEqual(app.path_input.value, "" if leave else "n")
                app.path_input.value = ""

    def test_pixel_aspects(self):
        self.assertAlmostEqual(core.pixel_ratio(160, 40, 1440, 800), 20 / 9)
        self.assertAlmostEqual(core.pixel_ratio(80, 24, 800, 432), 1.8)
        self.assertAlmostEqual(core.pixel_ratio(80, 24, 0, 0), 20 / 9)


if __name__ == "__main__":
    unittest.main()
