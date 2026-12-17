# VapiCore Flatpak Helper

[Deutsch](README.md) · [VapiCore](https://github.com/xXSunfaceXx/VapiCore) · [Help](#help)

Install, update, repair or remove VapiCore for your Linux user account.

<table align="center">
  <tr>
    <td align="center" width="50%">
      <sub>Deutsch</sub><br>
      <a href="docs/screenshots/helper-de.png?raw=true" title="View full size"><img src="docs/screenshots/helper-de.png" width="100%" alt="Main menu in German"></a>
    </td>
    <td align="center" width="50%">
      <sub>English</sub><br>
      <a href="docs/screenshots/helper-en.png?raw=true" title="View full size"><img src="docs/screenshots/helper-en.png" width="100%" alt="Main menu in English"></a>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <sub>Français</sub><br>
      <a href="docs/screenshots/helper-fr.png?raw=true" title="View full size"><img src="docs/screenshots/helper-fr.png" width="100%" alt="Main menu in French"></a>
    </td>
    <td align="center" width="50%">
      <sub>Español</sub><br>
      <a href="docs/screenshots/helper-es.png?raw=true" title="View full size"><img src="docs/screenshots/helper-es.png" width="100%" alt="Main menu in Spanish"></a>
    </td>
  </tr>
</table>

## Quick start

1. Download **VapiCore-Flatpak-Helper.pyz** from [GitHub](https://github.com/xXSunfaceXx/VapiCore-Flatpak-Helper/releases/latest/download/VapiCore-Flatpak-Helper.pyz) or [GitLab](https://gitlab.com/xXSunfaceXx/vapicore-flatpak-helper/-/releases/permalink/latest/downloads/VapiCore-Flatpak-Helper.pyz).
2. Open your Downloads folder in the file manager. Right-click an empty area and choose **Open in Terminal**.
3. Paste this command and press **Enter**.

```bash
python3 VapiCore-Flatpak-Helper.pyz
```

The helper runs directly from the downloaded file. It requires Python 3.10 or later, Flatpak and OpenSSL 3.0 or later. Textual is included. Run it without `sudo`.

## Using the menu

Click a row, press its number or use the arrow keys and **Enter**. **Esc** goes back. Press **0** in the main menu to exit.

The helper starts in your system language and uses English if that language is unavailable. Click **Language** just above **Quit** to cycle through **German → English → Français → Español**. Each click changes the language immediately for the current session.

Quit VapiCore first, including its tray icon. The helper shows the version and asks you to confirm each change. **Cancel** is selected by default.

| Menu item | Action |
| --- | --- |
| Install / Update | Install or update VapiCore. The helper downloads and verifies the bundle. Flatpak may download required runtimes. |
| Repair | Reinstall the same version, for example to restore a missing launcher. Your databases and settings are preserved. |
| Uninstall | Remove VapiCore from your account and keep your data. |
| Source & channel | Switch between GitHub and GitLab for this session and choose whether to include beta releases. |
| Install offline from a Flatpak file | Use a local file. Selecting the installed version offers a repair. |

**Installed** shows your user installation. System-wide installations are left untouched. The helper checks GitHub at startup. The overview lists the latest stable and beta versions if they are newer than yours. Your channel selection determines which version to install. When a stable version is installed, betas are off by default.

## Offline installation and repair

1. Download the matching `.flatpak` from [VapiCore releases](https://github.com/xXSunfaceXx/VapiCore/releases). Keep the original filename.
2. Copy the file path in your file manager. Choose **Install offline from a Flatpak file**.
3. Press **Ctrl+V** in the path field, right-click the field or click **Paste** next to it.
4. Press **Enter**, review the version and action, then confirm.

The helper only reads the clipboard when you paste. It accepts a single local path or a `file://` URL. If your terminal handles right-clicks itself or clipboard access is unavailable, use your terminal’s paste shortcut, usually **Ctrl+Shift+V**. Use this shortcut in the plain text menu too.

The helper includes signed verification data for **0.2.2 Beta**. For a version the helper does not yet know, place `VapiCore-update.json` from the same release alongside the bundle. The required [Flatpak runtime](https://docs.flatpak.org/en/latest/single-file-bundles.html) must already be installed.

To skip the initial update check as well, run the helper in offline mode.

```bash
python3 VapiCore-Flatpak-Helper.pyz --offline
```

## Help

- **Update check failed** – Check your connection or change the download source under **Source & channel**. You can still select a local file.
- **Repair** – Repair requires the exact installed version. If it is unavailable online, select a matching local bundle. Repair restores application files only. It cannot recover lost databases.
- **Verification failed** – Download the file again from the correct release. Check the original filename, verification data and system time.

The helper verifies the update manifest's Ed25519 signature, validity period, platform and architecture. It checks file size and SHA-256 against the signed metadata before handing the bundle to Flatpak. A newer installed version is preserved. VapiCore has access to your home directory and devices, among other permissions.

[Report a problem on GitHub](https://github.com/xXSunfaceXx/VapiCore/issues) · [Report a problem on GitLab](https://gitlab.com/xXSunfaceXx/VapiCore/-/issues)

Include your Linux distribution, Flatpak version and the error message. Remove personal paths and credentials.

<details>
<summary>More startup options</summary>

- `--version` shows the helper version.
- `--light` uses light colours.
- `--plain` opens the simple text menu.
- `--local PATH` opens the menu with a local file or release directory.
- `--check PATH` verifies the bundle and exits without installing it.

</details>

<details>
<summary>Build from source and run the tests</summary>

Run these commands in the project directory with Python and pip installed.

```bash
python3 -I build.py
python3 -IB test_helper.py
python3 -ISB test_textual.py
```

[requirements.txt](requirements.txt) pins the dependency versions and checksums. For an offline build, append `--wheelhouse DIRECTORY` to the build command. Tests simulate Flatpak and both providers. The interface tests use the built file.

To include another release for single-file offline installs, save its signed `VapiCore-update.json` unchanged as `releases/<version>.json`. After building, run `--check` on the standalone bundle without a separate manifest.

</details>

[GPLv3](LICENSE) · VapiCore logo by xXSunfaceXx. Bundled Python packages include their own licences in their respective directories inside the archive.
