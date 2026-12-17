# SPDX-License-Identifier: GPL-3.0-only
"""Interactive view for the VapiCore Flatpak Helper zipapp."""

from __future__ import annotations

import asyncio
import subprocess
from dataclasses import dataclass
from threading import Thread

from rich.style import Style
from rich.text import Text
from textual import events, work
from textual.app import App, ComposeResult
from textual.color import Color
from textual.containers import Horizontal, VerticalScroll
from textual.message import Message
from textual.widgets import Button, Input, Static
from textual.worker import Worker, WorkerState

import helper as core
import path_paste
from helper_i18n import cycle_language, tr


@dataclass(frozen=True)
class Palette:
    background: str
    panel: str
    ink: str
    muted: str
    accent: str
    success: str
    warning: str
    danger: str
    key: str


DARK = Palette(
    "#0e1116", "#181818", "#f5f7fb", "#abb2bd", "#409cff", "#15e879", "#ff941f", "#ff4848", "#090d14"
)
LIGHT = Palette(
    "#e9edf0", "#ffffff", "#101827", "#596273", "#005bdc", "#007936", "#b74700", "#d30d18", "#ffffff"
)


def mark(height, ratio, light):
    """Two grayscale samples per cell. The terminal supplies the glyphs."""

    def gray(alpha):
        value = 255 - alpha if light else round(24 + (255 - 24) * alpha / 255)
        return f"#{value:02x}{value:02x}{value:02x}"

    result = Text(no_wrap=True, overflow="crop")
    for index, row in enumerate(core.logo_pixels(height, ratio)):
        if index:
            result.append("\n")
        for top, bottom in row:
            result.append("▀" if top != bottom else " ", Style(color=gray(top), bgcolor=gray(bottom)))
    return result


class UpdatesReady(Message):
    def __init__(self, generation, notice):
        super().__init__()
        self.generation = generation
        self.notice = notice


class PathInput(Input):
    def action_paste(self):
        self.app.request_paste()

    def on_mouse_down(self, event: events.MouseDown):
        if event.button == 3:
            event.prevent_default()
            event.stop()
            self.app.request_paste()

    def on_paste(self, event: events.Paste):
        # The terminal may deliver text directly, including via Ctrl+Shift+V.
        event.prevent_default()
        event.stop()
        self.app.receive_path(event.text)


class Choice(Static, can_focus=True):
    """One full-width menu target for both the mouse and keyboard."""

    def set_item(self, item):
        self.number, self.title, self.detail, self.command = item
        self.tone = getattr(self.app.swatches, core.action_color(self.command))
        self.highlight(self.mouse_hover)

    def highlight(self, hover):
        if not hasattr(self, "tone"):
            return
        base = Color.parse("#eff3f7" if self.app.light else "#20252d")
        key = Color.parse(self.tone)
        amount = 0.19 if hover else 0.12 if self.has_focus else 0
        self.styles.background = base.blend(key, amount)
        self.styles.border_left = ("tall", key if amount else base)
        self.refresh()

    def render(self):
        palette = self.app.swatches
        key = self.tone
        title = self.title
        detail = self.detail
        if self.command == "offline" and self.content_size.width < len(title) + 5:
            title = tr("offline_short")
            detail = ".flatpak"
        room = self.content_size.width - 6 - len(title)
        if room < len(detail):
            detail = detail.replace(tr("with_beta"), tr("beta"))
        if room < len(detail):
            detail = ""
        text = Text(no_wrap=True, overflow="ellipsis")
        text.append(f" {self.number} ", Style(color=palette.key, bgcolor=key, bold=True))
        text.append("  " + title, Style(color=key, bold=True))
        if detail:
            text.append(
                " " * (room + 1 - len(detail)) + detail,
                Style(color=palette.ink if self.has_focus else palette.muted),
            )
        return text

    def on_click(self, event: events.Click):
        if event.button == 1 and (event.chain == 1 or self.command == "language") and self.display:
            self.focus()
            self.app.choose(self.command)

    def on_focus(self):
        self.highlight(self.mouse_hover)

    def on_blur(self):
        self.highlight(self.mouse_hover)

    def on_enter(self):
        self.highlight(True)

    def on_leave(self):
        self.highlight(False)


class Output:
    """Only the main event loop paints terminal output."""

    def __init__(self, app):
        self.app = app

    def send(self, message, color="muted"):
        self.app.call_from_thread(self.app.report, message, color)

    def note(self, message):
        self.send(message)

    def warn(self, message):
        self.send(message, "warning")

    def good(self, message):
        self.send("✓ " + message, "success")

    def progress(self, count, size, local):
        filled = count * 18 // size
        bar = "━" * filled + "─" * (18 - filled)
        label = tr("file") if local else tr("download")
        self.send(f"{label}  {bar}  {100 * count // size:3}%   {count / core.MIB:.1f} MiB", "accent")


class Helper(App):
    TITLE = core.TITLE
    ENABLE_COMMAND_PALETTE = False
    BINDINGS = [
        ("up", "focus_previous", ""),
        ("down", "focus_next", ""),
        ("escape", "back", ""),
        ("q", "quit", ""),
        ("ctrl+c", "quit", ""),
    ]
    CSS = """
    Screen { align: center middle; background: #0e1116; }
    #window {
        width: 84; max-width: 100%; height: auto; max-height: 100%;
        background: #181818; padding: 1 2; overflow-x: hidden;
        scrollbar-size-vertical: 1;
    }
    #hero { height: auto; align: left middle; padding: 0 2; }
    #mark { width: auto; height: auto; margin-right: 4; }
    #identity { width: 1fr; height: auto; content-align: left middle; }
    #message { height: auto; padding: 0 2; margin-top: 1; }
    Choice {
        width: 100%; height: 3; background: #202630;
        padding: 0 2; border-left: tall #202630; content-align: left middle;
        color: #f5f7fb; pointer: pointer;
    }
    #path_row { height: 3; margin: 1 1 0 1; }
    #paste {
        width: auto; min-width: 9; height: 3; margin-left: 1;
        background: #273549; color: #b6dafe; border: none; text-style: bold;
    }
    #paste:hover, #paste:focus { background: #3a5374; color: #ffffff; }
    #paste.-active { background: #409cff; color: #090d14; }
    Screen.light #paste { background: #e0edff; color: #0052b8; }
    Screen.light #paste:hover, Screen.light #paste:focus { background: #c5deff; }
    Screen.light #paste.-active { background: #005bdc; color: #ffffff; }
    #path {
        width: 1fr; background: #20252d; color: #f5f7fb; border: tall #ff941f;
        padding: 0 1; height: 3;
    }
    #path > .input--placeholder { color: #abb2bd; }
    #row0 { margin-top: 1; }
    #keys { margin-top: 1; height: auto; padding: 0 2; }
    Screen.light { background: #e9edf0; }
    Screen.light #window { background: #ffffff; }
    Screen.light #path { background: #eff3f7; color: #101827; border: tall #b74700; }
    Screen.light #path > .input--placeholder { color: #596273; }
    Screen.narrow #window { padding: 0 1; }
    Screen.narrow #hero, Screen.narrow #message, Screen.narrow #keys { padding: 0 1; }
    Screen.narrow Choice { padding: 0 1; }
    Screen.narrow #mark { margin-right: 2; }
    """

    def __init__(self, directory, light, offline=False):
        super().__init__()
        self.light = light
        self.directory = directory
        self.swatches = LIGHT if light else DARK
        self.ratio = core.cell_ratio()
        self.installed, self.source, self.stable = core.start_options(directory)
        self.offline = offline
        if offline:
            self.source = None
        self.generation = 0
        self.notice = core.UpdateLine("searching")
        self.selected = None
        self.page = "home"
        self.pending = None
        self.busy = False
        self.items = []
        self.feedback = Text()
        self.choices = [Choice(id=f"row{index}") for index in range(7)]
        self.path_input = PathInput(max_length=4096, id="path")
        self.paste_button = Button(id="paste", flat=True)
        self.path_row = Horizontal(self.path_input, self.paste_button, id="path_row")
        self.message = Static(id="message")
        self.mark = Static(id="mark")
        self.identity = Static(id="identity")
        self.keys = Static(id="keys")

    def compose(self) -> ComposeResult:
        with VerticalScroll(id="window", can_focus=False):
            with Horizontal(id="hero"):
                yield self.mark
                yield self.identity
            yield self.message
            yield self.path_row
            yield from self.choices
            yield self.keys

    def on_mount(self):
        self.screen.set_class(self.light, "light")
        self.home()
        self.check_updates()

    def check_updates(self):
        self.generation += 1
        if self.offline:
            self.notice = core.UpdateLine("offline")
            self.layout_menu()
            return
        self.notice = core.UpdateLine("searching")
        self.layout_menu()
        generation, installed, source = self.generation, self.installed, self.source

        def lookup():
            notice = core.update_line(installed, source, self.directory)
            self.post_message(UpdatesReady(generation, notice))

        # A slow DNS lookup must not keep the terminal open after the user quits.
        Thread(target=lookup, name="release-check", daemon=True).start()

    def on_updates_ready(self, message: UpdatesReady):
        if message.generation == self.generation:
            notice = message.notice
            self.notice = core.describe_updates(self.installed, notice.offers) if notice.offers else notice
            self.layout_menu()

    def on_resize(self, event: events.Resize):
        if event.pixel_size and event.pixel_size.width and event.pixel_size.height:
            self.ratio = core.pixel_ratio(
                event.size.width, event.size.height, event.pixel_size.width, event.pixel_size.height
            )
        else:
            self.ratio = core.cell_ratio()
        if self.items or self.busy:
            self.layout_menu(event.size)

    def layout_menu(self, dimensions=None):
        w, h = dimensions or self.size
        narrow = w < 64
        self.screen.set_class(narrow, "narrow")
        row_h = 3 if h >= 31 else 2 if h >= 23 else 1
        for row in self.choices:
            row.styles.height = row_h
        # Reserve enough space for every menu option and the keyboard hints.
        size = min(
            13, h - len(self.items) * row_h - 5, int((min(84, w) - (42 if narrow else 51)) / self.ratio)
        )
        if self.page != "home":
            size = min(size, max(0, h - 22))
        self.mark.display = size >= 5
        self.identity.styles.min_height = size if self.mark.display else 0
        if self.mark.display:
            self.mark.update(mark(size, self.ratio, self.light))
        space = min(w, 84) - (4 if narrow else 8)
        if self.mark.display:
            space -= round(size * self.ratio) + (2 if narrow else 4)
        self.header(h, narrow, space)
        tip = f"↑ ↓  {tr('choose')}   {tr('enter')}"
        if self.page == "path":
            tip = f"{tr('control')}+V  {tr('paste')}   {tr('enter')}"
            if not narrow:
                tip += "  " + tr("next")
        elif not narrow:
            tip += "  " + tr("open")
        if not narrow:
            tip += "     " + (
                "0  " + tr("quit") if self.page == "home" else tr("escape") + "  " + tr("back")
            )
        self.keys.update(Text(tip, style=self.swatches.muted))
        self.keys.display = not self.busy and h >= 15

    def header(self, h, narrow, space):
        colors = self.swatches
        title = Text("VapiCore ", style=Style(bold=True, color=colors.accent))
        title.append("Flatpak Helper", Style(bold=True, color=colors.ink))
        title.append("\n\n" if h >= 20 else "\n")
        status_width = 13 if narrow else 18
        if self.installed:
            title.append(tr("installed").ljust(status_width), Style(color=colors.muted, bold=False))
            title.append(core.display(self.installed.version), Style(color=colors.success, bold=True))
            title.append(" · " + tr("user"), Style(color=colors.ink, bold=False))
        else:
            title.append(tr("missing"), Style(color=colors.muted, bold=False))
        tone = getattr(colors, self.notice.color)
        title.append("\n" + self.notice.label, Style(color=tone, bold=False))
        if self.notice.latest:
            gap = max(2, status_width - len(self.notice.label))
            join = " " * gap if len(self.notice.label) + gap + len(self.notice.versions) <= space else "\n"
            for index, bundle in enumerate(self.notice.latest):
                title.append(" / " if index else join, style=colors.muted)
                tint = colors.warning if bundle.channel == "beta" else tone
                title.append(core.release_label(bundle), Style(color=tint, bold=True))
        self.identity.update(title)

    def show_menu(self, page, entries, message=None, initial=0):
        self.page = page
        self.items = entries
        self.workers.cancel_group(self, "paste")
        self.path_row.display = page == "path"
        self.message.display = bool(message)
        self.message.update(message or "")
        for i, row in enumerate(self.choices):
            row.display = i < len(entries)
            if row.display:
                row.set_item(entries[i])
        self.layout_menu()
        if self.path_row.display:
            self.path_input.focus(scroll_visible=False)
        elif entries:
            self.choices[initial].focus(scroll_visible=False)
        self.query_one("#window").scroll_home(animate=False)

    def home(self, initial=0):
        self.pending = None
        self.selected = None
        self.path_input.value = ""
        entries = core.menu_items(self.installed, self.source, self.stable, self.offline)
        note = Text(tr("local_source"), style=self.swatches.muted) if self.directory else None
        self.show_menu("home", entries, note, initial=initial)

    def switch_language(self):
        cycle_language()
        self.home(next(i for i, item in enumerate(self.items) if item[3] == "language"))

    def file_entry(self, repair=False):
        self.repair_file = repair
        self.path_input.placeholder = tr("path_hint")
        self.paste_button.label = tr("paste")
        self.path_title = (
            tr("repair_file", version=core.display(self.installed.version))
            if repair
            else tr("offline_install")
        )
        self.show_menu(
            "path",
            [("1", tr("next"), "", "path"), ("0", tr("back"), "", "back")],
            Text(self.path_title, style=self.swatches.warning),
        )

    def path_problem(self, reason):
        self.message.update(Text(reason, style=self.swatches.danger))
        self.path_input.focus()

    def on_button_pressed(self, event: Button.Pressed):
        if event.button is self.paste_button:
            self.request_paste()

    def request_paste(self):
        if self.page == "path" and not self.busy:
            self.path_input.focus()
            self.read_path(self.path_input.value)

    @work(exclusive=True, group="paste")
    async def read_path(self, previous):
        text = await asyncio.to_thread(path_paste.clipboard_text)
        if self.page == "path" and previous == self.path_input.value:
            self.receive_path(text)

    def receive_path(self, text):
        if self.page != "path":
            return
        if text is None:
            self.path_problem(tr("paste_failed"))
            return
        try:
            core.parse_path(text)
        except core.Problem as error:
            self.path_problem(str(error))
            return
        self.message.update(Text(self.path_title, style=self.swatches.warning))
        self.path_input.value = text.strip()
        self.path_input.cursor_position = len(self.path_input.value)
        self.path_input.focus()

    def on_input_submitted(self, event: Input.Submitted):
        if self.page == "path":
            self.choose("path")

    def submit_file(self):
        try:
            self.selected = core.file_from_input(self.path_input.value)
        except core.Problem as error:
            self.path_problem(str(error))
            return
        self.start("prepare", self.repair_file)

    def settings(self, initial=0):
        entries = [
            (str(i), name, tr("selected") if self.source == name else "", name)
            for i, name in enumerate(core.APIS, 1)
        ]
        entries.append(("3", tr("beta_versions"), tr("off") if self.stable else tr("on"), "beta"))
        entries.append(("0", tr("back"), "", "back"))
        self.show_menu("settings", entries, Text(tr("source"), style=self.swatches.accent), initial)

    def removal(self):
        self.confirm(core.prepare_removal(self.installed))

    def confirm(self, change):
        self.pending = change
        detail = Text(change.question, style=Style(color=self.swatches.warning, bold=True))
        for line in change.details:
            detail.append("\n" + line, Style(color=self.swatches.ink, bold=False))
        confirm = ("1", change.action, tr("user"), "confirm" if change.bundle else "delete")
        self.show_menu("confirm", [confirm, ("0", tr("cancel"), "", "back")], detail, initial=1)

    def on_key(self, event: events.Key):
        if self.busy or self.focused is self.path_input:
            return
        if event.key in ("enter", "space") and self.focused in self.choices:
            self.choose(self.focused.command)
            event.stop()
            return
        for number, _, _, command in self.items:
            if event.key == number:
                self.choose(command)
                event.stop()
                return

    def choose(self, command):
        if self.busy or command not in {entry[3] for entry in self.items}:
            return
        navigation = {
            "quit": self.exit,
            "back": self.action_back,
            "settings": self.settings,
            "language": self.switch_language,
            "remove": self.removal,
            "offline": self.file_entry,
            "path": self.submit_file,
        }
        if command in navigation:
            navigation[command]()
        elif command in core.APIS:
            if self.source != command:
                self.source = command
                self.check_updates()
            self.settings(list(core.APIS).index(command))
        elif command == "beta":
            self.stable = not self.stable
            self.settings(2)
        elif command in ("confirm", "delete") and self.pending:
            self.start("apply", self.pending)
        elif command == "repair" and self.offline:
            self.file_entry(repair=True)
        elif command in ("install", "repair"):
            self.start("prepare", command == "repair")

    def action_back(self):
        if self.busy:
            return
        if self.page == "error" and self.selected:
            self.file_entry(self.repair_file)
        elif self.page != "home":
            self.home()

    async def action_quit(self):
        if not self.busy:
            self.exit()

    def report(self, message, color):
        self.feedback = Text(message, style=getattr(self.swatches, color))
        self.message.update(self.feedback)

    def start(self, job, data):
        self.busy = True
        self.pending = None
        self.feedback = Text(tr("checking"), style=self.swatches.muted)
        self.show_menu("progress", [], self.feedback)
        self.transaction(job, data)

    @work(thread=True, exit_on_error=False, group="transaction")
    def transaction(self, job, data):
        if job == "prepare":
            if self.selected is not None:
                return core.prepare_install(
                    self.installed, None, False, self.selected, self.notice.offers, repair=data
                )
            return core.prepare_install(
                self.installed, self.source, self.stable, self.directory, repair=data
            )
        try:
            core.execute_change(data)
        finally:
            self.call_from_thread(self.update_installation, core.installation())

    def update_installation(self, installed):
        if installed != self.installed:
            self.installed = installed
            if self.selected is not None:
                if self.notice.offers:
                    self.notice = core.describe_updates(installed, self.notice.offers)
                self.layout_menu()
            else:
                self.check_updates()

    def on_worker_state_changed(self, event: Worker.StateChanged):
        worker = event.worker
        if worker.group != "transaction" or event.state not in (
            WorkerState.SUCCESS,
            WorkerState.ERROR,
            WorkerState.CANCELLED,
        ):
            return
        self.busy = False
        if worker.error and not isinstance(worker.error, core.Cancelled):
            self.failure(worker.error)
        elif worker.result is not None:
            self.confirm(worker.result)
        else:
            if (worker.error or worker.is_cancelled) and self.feedback.style != self.swatches.warning:
                self.feedback = Text(tr("cancelled"), style=self.swatches.warning)
            self.show_menu("result", [("0", tr("back"), "", "back")], self.feedback)

    def failure(self, error):
        if isinstance(error, core.Problem):
            reason = str(error)
        elif isinstance(error, subprocess.TimeoutExpired):
            reason = tr("timeout")
        elif isinstance(error, OSError):
            reason = error.strerror or tr("system_error")
        else:
            reason = tr("failed")
        lines = Text(tr("error") + " · " + reason, style=self.swatches.danger)
        lines.append("\n\n" + tr("report"), style=self.swatches.muted)
        for link in (core.GH + "/issues", core.GL + "/-/issues"):
            lines.append("\n" + link, style=Style(color=self.swatches.accent, link=link))
        self.show_menu("error", [("0", tr("back"), "", "back")], lines)


def run(directory, light, offline=False):
    app = Helper(directory, light, offline)
    terminal = core.ui
    try:
        core.ui = Output(app)
        app.run()
        return app.return_code or 0
    finally:
        core.ui = terminal
