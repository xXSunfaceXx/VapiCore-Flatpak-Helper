# VapiCore Flatpak Helper

[Deutsch](README.md) · [VapiCore](https://github.com/xXSunfaceXx/VapiCore) · [Help](#help)

Install, update, repair or remove VapiCore for your Linux user account. The menu is in German.

## Quick start

1. Download [**VapiCore-Flatpak-Helper.pyz**](https://github.com/xXSunfaceXx/VapiCore-Flatpak-Helper/releases) under **Assets**.
2. Open your Downloads folder in the file manager. Right-click an empty area and choose **Open in Terminal**.
3. Paste this command and press **Enter**.

```bash
python3 VapiCore-Flatpak-Helper.pyz
```

The helper runs directly from the downloaded file. It requires Python 3.10 or later, Flatpak and OpenSSL 3.0 or later. Textual is included. Run it without `sudo`.

## Using the menu

Click a row, press its number or use the arrow keys and **Enter**. **Esc** goes back. Press **0** in the main menu to exit.

Quit VapiCore first, including its tray icon. The helper shows the version and asks you to confirm each change. **Abbrechen** (Cancel) is selected by default.

| Menu item | Action |
| --- | --- |
| Installieren / Aktualisieren | Install or update VapiCore. The helper downloads and verifies the bundle. Flatpak may download required runtimes. |
| Reparieren | Reinstall the same version, for example to restore a missing launcher. Your databases and settings are preserved. |
| Deinstallieren | Remove VapiCore from your account and keep your data. |
| Quelle & Kanal | Switch between GitHub and GitLab for this session and choose whether to include beta releases. |
| Offline aus Flatpak Datei installieren | Use a local file. Selecting the installed version offers a repair. |

**Installiert** shows your user installation. System-wide installations are left untouched. The helper checks GitHub at startup. The overview lists the latest stable and beta versions if they are newer than yours. Your channel selection determines which version to install. When a stable version is installed, betas are off by default.

## Offline installation and repair

1. Download the matching `.flatpak` from [VapiCore releases](https://github.com/xXSunfaceXx/VapiCore/releases). Keep the original filename.
2. Copy the file path in your file manager. Choose **Offline aus Flatpak Datei installieren**.
3. Paste the path with **Ctrl+Shift+V** and press **Enter**. Review the version and action before confirming.

The helper includes signed verification data for **0.2.2 Beta**. For a version the helper does not yet know, place `VapiCore-update.json` from the same release alongside the bundle. The required [Flatpak runtime](https://docs.flatpak.org/en/latest/single-file-bundles.html) must already be installed.

To skip the initial update check as well, run the helper in offline mode.

```bash
python3 VapiCore-Flatpak-Helper.pyz --offline
```

## Help

- **Updateprüfung nicht möglich** – Check your connection or change the download source under **Quelle & Kanal**. You can still select a local file.
- **Reparieren** – Repair requires the exact installed version. If it is unavailable online, select a matching local bundle. Repair restores application files only. It cannot recover lost databases.
- **Verification failed** – Download the file again from the correct release. Check the original filename, verification data and system time.

The helper verifies the update manifest's Ed25519 signature, validity period, platform and architecture. It checks file size and SHA-256 against the signed metadata before handing the bundle to Flatpak. A newer installed version is preserved. VapiCore has access to your home directory and devices, among other permissions.

[Report a problem on GitHub](https://github.com/xXSunfaceXx/VapiCore/issues) · [Report a problem on GitLab](https://gitlab.com/xXSunfaceXx/VapiCore/-/issues)

Include your Linux distribution, Flatpak version and the error message. Remove personal paths and credentials.

<details>
<summary>More startup options</summary>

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
