# VapiCore Flatpak Helper

[English](README.en.md) · [VapiCore](https://github.com/xXSunfaceXx/VapiCore) · [Hilfe](#hilfe)

Mit dem Helper kannst du VapiCore unter Linux für dein Benutzerkonto installieren, aktualisieren, reparieren und entfernen.

<table align="center">
  <tr>
    <td align="center" width="50%">
      <sub>Deutsch</sub><br>
      <a href="docs/screenshots/helper-de.png?raw=true" title="In Originalgröße öffnen"><img src="docs/screenshots/helper-de.png" width="100%" alt="Hauptmenü auf Deutsch"></a>
    </td>
    <td align="center" width="50%">
      <sub>English</sub><br>
      <a href="docs/screenshots/helper-en.png?raw=true" title="In Originalgröße öffnen"><img src="docs/screenshots/helper-en.png" width="100%" alt="Hauptmenü auf Englisch"></a>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <sub>Français</sub><br>
      <a href="docs/screenshots/helper-fr.png?raw=true" title="In Originalgröße öffnen"><img src="docs/screenshots/helper-fr.png" width="100%" alt="Hauptmenü auf Französisch"></a>
    </td>
    <td align="center" width="50%">
      <sub>Español</sub><br>
      <a href="docs/screenshots/helper-es.png?raw=true" title="In Originalgröße öffnen"><img src="docs/screenshots/helper-es.png" width="100%" alt="Hauptmenü auf Spanisch"></a>
    </td>
  </tr>
</table>

## Schnellstart

1. Lade **VapiCore-Flatpak-Helper.pyz** von [GitHub](https://github.com/xXSunfaceXx/VapiCore-Flatpak-Helper/releases/latest/download/VapiCore-Flatpak-Helper.pyz) oder [GitLab](https://gitlab.com/xXSunfaceXx/vapicore-flatpak-helper/-/releases/permalink/latest/downloads/VapiCore-Flatpak-Helper.pyz) herunter.
2. Öffne deinen Downloadordner im Dateimanager. Klicke mit der rechten Maustaste auf eine freie Stelle und wähle **Im Terminal öffnen**.
3. Kopiere diesen Befehl ins Terminal und drücke **Enter**.

```bash
python3 VapiCore-Flatpak-Helper.pyz
```

Der Helper startet direkt. Du brauchst Python ab 3.10, Flatpak und OpenSSL ab 3.0. Textual ist in der Datei enthalten. Starte den Helper ohne `sudo`.

## Bedienung

Klicke auf eine Zeile oder drücke die angezeigte Ziffer. Du kannst auch mit den Pfeiltasten und **Enter** wählen. **Esc** führt zurück, **0** beendet den Helper im Hauptmenü.

Der Helper übernimmt deine Systemsprache. Ist sie nicht verfügbar, startet er auf Englisch. Mit jedem Klick auf **Sprache** direkt über **Beenden** wechselst du sofort zur nächsten Sprache in der Reihenfolge **German → English → Français → Español**. Die Auswahl gilt für diese Sitzung.

Beende VapiCore vor einer Änderung auch im Infobereich. Der Helper zeigt dir vorab die Version und fragt nach deiner Bestätigung. **Abbrechen** ist vorausgewählt.

| Menüpunkt | Funktion |
| --- | --- |
| Installieren / Aktualisieren | Lädt das passende Flatpak herunter und prüft es. Flatpak kann benötigte Laufzeitpakete nachladen. |
| Reparieren | Installiert dieselbe Version erneut, etwa wenn der Menüeintrag fehlt. Datenbanken und Einstellungen bleiben erhalten. |
| Deinstallieren | Entfernt die App aus deinem Benutzerkonto. Deine Daten bleiben erhalten. |
| Quelle & Kanal | Wechselt für diese Sitzung zwischen GitHub und GitLab. Hier kannst du Beta-Versionen ein- oder ausschalten. |
| Offline aus Flatpak Datei installieren | Verwendet eine lokale Datei. Bei gleicher Version bietet der Helper eine Reparatur an. |

**Installiert** zeigt die Version in deinem Benutzerkonto. Systemweite Installationen bleiben unberührt. Beim Start sucht der Helper auf GitHub nach Updates. Die Übersicht zeigt die jeweils neueste verfügbare stabile Version und Beta, sofern sie neuer sind. Die Kanalauswahl gilt für die Installation. Bei einer installierten stabilen Version ist die Beta-Auswahl zunächst aus.

## Offline installieren oder reparieren

1. Lade das passende `.flatpak` aus den [VapiCore-Releases](https://github.com/xXSunfaceXx/VapiCore/releases) herunter. Behalte den Dateinamen bei.
2. Kopiere den Dateipfad im Dateimanager. Wähle im Helper **Offline aus Flatpak Datei installieren**.
3. Drücke im Pfadfeld **Strg+V**, klicke mit der rechten Maustaste ins Feld oder wähle **Einfügen** daneben.
4. Drücke **Enter**, prüfe Version und Aktion und bestätige.

Der Helper liest die Zwischenablage erst beim Einfügen. Er übernimmt einen einzelnen lokalen Pfad oder eine Adresse mit `file://`. Wenn dein Terminal den Rechtsklick selbst abfängt oder der Zugriff auf die Zwischenablage fehlt, nutze die Einfügefunktion deines Terminals, meist **Strg+Umschalt+V**. Das gilt auch im einfachen Textmenü.

Für **0.2.2 Beta** sind die signierten Prüfdaten im Helper enthalten. Für eine noch unbekannte Version legst du zusätzlich `VapiCore-update.json` aus demselben Release neben das Flatpak. Die benötigte [Flatpak-Laufzeit](https://docs.flatpak.org/en/latest/single-file-bundles.html) muss bereits installiert sein.

Willst du auch die Updateprüfung beim Start ausschalten, starte den Helper so.

```bash
python3 VapiCore-Flatpak-Helper.pyz --offline
```

## Hilfe

- **Updateprüfung nicht möglich** – Prüfe die Internetverbindung oder wechsle unter **Quelle & Kanal** die Downloadquelle. Eine lokale Datei kannst du weiterhin auswählen.
- **Reparatur** – Der Helper braucht die genaue installierte Version. Ist sie online nicht mehr verfügbar, wähle das passende lokale Flatpak. Die Reparatur betrifft nur die Programmdateien. Sie stellt keine verlorenen Datenbanken wieder her.
- **Prüfung fehlgeschlagen** – Lade die Datei erneut aus dem passenden Release herunter. Achte auf den Originalnamen, passende Prüfdaten und eine korrekte Systemzeit.

Der Helper prüft die Ed25519-Signatur und Gültigkeit des Updateangebots, die Plattform und die Architektur. Er vergleicht Größe und SHA-256 der Datei mit den signierten Angaben, bevor er sie an Flatpak übergibt. Eine neuere installierte Version bleibt erhalten. VapiCore erhält unter anderem Zugriff auf deinen persönlichen Ordner und Geräte.

[Fehler auf GitHub melden](https://github.com/xXSunfaceXx/VapiCore/issues) · [Fehler auf GitLab melden](https://gitlab.com/xXSunfaceXx/VapiCore/-/issues)

Hilfreich sind die Linux-Distribution, die Flatpak-Version und der Wortlaut der Meldung. Entferne persönliche Pfade und Zugangsdaten.

<details>
<summary>Weitere Startoptionen</summary>

- `--version` zeigt die Version des Helpers.
- `--light` verwendet helle Farben.
- `--plain` öffnet das einfache Textmenü.
- `--local PFAD` öffnet das Menü mit einer lokalen Datei oder einem Releaseordner.
- `--check PFAD` prüft das Paket und beendet den Helper ohne Installation.

</details>

<details>
<summary>Aus dem Quellcode bauen und testen</summary>

Im Projektordner mit Python und pip ausführen.

```bash
python3 -I build.py
python3 -IB test_helper.py
python3 -ISB test_textual.py
```

[requirements.txt](requirements.txt) enthält die festgelegten Paketversionen und Prüfsummen. Für einen Offline-Build mit lokalen Paketen kannst du `--wheelhouse ORDNER` anhängen. Die Tests simulieren Flatpak und beide Downloadquellen. Die Oberflächentests verwenden die gebaute Datei.

Für eine weitere offline unterstützte Version die signierte `VapiCore-update.json` als `releases/<Version>.json` ablegen. Nach dem Build die einzelne Flatpak-Datei ohne zusätzliche Prüfdaten mit `--check` prüfen.

</details>

[GPLv3](LICENSE) · VapiCore-Logo von xXSunfaceXx. Die Lizenztexte der eingebundenen Python-Pakete liegen in ihren jeweiligen Verzeichnissen im Archiv.
