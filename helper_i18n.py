# SPDX-License-Identifier: GPL-3.0-only
"""Shared messages for the standalone helper and its plain terminal menu."""

import os

LANGUAGES = ("de", "en", "fr", "es")
NAMES = ("German", "English", "Français", "Español")
YES = (("ja", "j"), ("yes", "y"), ("oui", "o"), ("sí", "si", "s"))
_index = 0


def system_language():
    for variable in ("LC_ALL", "LC_MESSAGES", "LANG"):
        value = os.getenv(variable)
        if value:
            code = value.lower().split(".", 1)[0].replace("_", "-").split("-", 1)[0]
            return code if code in LANGUAGES else "en"
    return "en"


def set_language(code):
    global _index
    _index = LANGUAGES.index(code)


def cycle_language():
    set_language(LANGUAGES[(_index + 1) % len(LANGUAGES)])


def language_name():
    return NAMES[_index]


def is_yes(answer):
    return answer.strip().casefold() in YES[_index]


def tr(key, **params):
    return MESSAGES[key][_index].format(**params)


# Each row follows the same order as LANGUAGES.
MESSAGES = {
    # Menu and status
    "language": ("Sprache", "Language", "Langue", "Idioma"),
    "install": ("Installieren", "Install", "Installer", "Instalar"),
    "update": ("Aktualisieren", "Update", "Mettre à jour", "Actualizar"),
    "repair": ("Reparieren", "Repair", "Réparer", "Reparar"),
    "remove": ("Deinstallieren", "Uninstall", "Désinstaller", "Desinstalar"),
    "check_local": (
        "Lokales Paket prüfen",
        "Verify local bundle",
        "Vérifier le paquet local",
        "Verificar paquete local",
    ),
    "offline_install": (
        "Offline aus Flatpak Datei installieren",
        "Install offline from a Flatpak file",
        "Installer hors ligne depuis un fichier Flatpak",
        "Instalar sin conexión desde un archivo Flatpak",
    ),
    "offline_short": (
        "Offline installieren",
        "Install offline",
        "Installer hors ligne",
        "Instalar sin conexión",
    ),
    "source": ("Quelle & Kanal", "Source & channel", "Source et canal", "Fuente y canal"),
    "stable": ("Stabil", "Stable", "Stable", "Estable"),
    "beta": ("Beta", "Beta", "Bêta", "Beta"),
    "with_beta": ("inkl. Beta", "incl. beta", "avec bêtas", "con betas"),
    "quit": ("Beenden", "Quit", "Quitter", "Salir"),
    "back": ("Zurück", "Back", "Retour", "Volver"),
    "next": ("Weiter", "Continue", "Continuer", "Continuar"),
    "cancel": ("Abbrechen", "Cancel", "Annuler", "Cancelar"),
    "choose": ("Auswahl", "Select", "Choisir", "Elegir"),
    "open": ("Öffnen", "Open", "Ouvrir", "Abrir"),
    "user": ("Benutzer", "User", "Utilisateur", "Usuario"),
    "installed": ("Installiert", "Installed", "Installé", "Instalado"),
    "missing": ("Nicht installiert", "Not installed", "Non installé", "Sin instalar"),
    "unknown": ("Version unbekannt", "Unknown version", "Version inconnue", "Versión desconocida"),
    "available": ("Verfügbar", "Available", "Disponible", "Disponible"),
    "new_update": (
        "Update verfügbar",
        "Update available",
        "Mise à jour disponible",
        "Actualización disponible",
    ),
    "up_to_date": (
        "Kein Update verfügbar",
        "No update available",
        "Aucune mise à jour disponible",
        "No hay actualizaciones",
    ),
    "searching": (
        "Suche nach Updates …",
        "Checking for updates …",
        "Recherche de mises à jour…",
        "Buscando actualizaciones…",
    ),
    "unavailable": (
        "Updateprüfung nicht möglich",
        "Update check failed",
        "Échec de la recherche de mises à jour",
        "Falló la búsqueda de actualizaciones",
    ),
    "offline": ("Offline", "Offline", "Hors ligne", "Sin conexión"),
    "local_source": (
        "Quelle · Lokales Paket",
        "Source · Local bundle",
        "Source · Paquet local",
        "Fuente · Paquete local",
    ),
    "repair_file": (
        "VapiCore {version} reparieren",
        "Repair VapiCore {version}",
        "Réparer VapiCore {version}",
        "Reparar VapiCore {version}",
    ),
    "selected": ("Ausgewählt", "Selected", "Sélectionnée", "Seleccionada"),
    "beta_versions": ("Beta-Versionen", "Beta versions", "Versions bêta", "Versiones beta"),
    "off": ("Aus", "Off", "Non", "No"),
    "on": ("Ein", "On", "Oui", "Sí"),
    "download_source": (
        "Downloadquelle",
        "Download source",
        "Source de téléchargement",
        "Fuente de descarga",
    ),
    "enable_beta": (
        "Beta-Versionen einbeziehen",
        "Include beta versions",
        "Inclure les versions bêta",
        "Incluir versiones beta",
    ),
    "stable_only": (
        "Nur stabile Versionen",
        "Stable versions only",
        "Versions stables uniquement",
        "Solo versiones estables",
    ),
    "invalid_choice": (
        "Bitte gib eine der angezeigten Nummern ein.",
        "Enter one of the numbers shown.",
        "Saisis un des numéros affichés.",
        "Introduce uno de los números que aparecen.",
    ),
    "return_menu": (
        "Eingabetaste für das Menü",
        "Press Enter to return to the menu",
        "Appuie sur Entrée pour revenir au menu",
        "Pulsa Intro para volver al menú",
    ),
    "confirm_keys": ("[j/N]", "[y/N]", "[o/N]", "[s/N]"),
    "enter": ("Enter", "Enter", "Entrée", "Intro"),
    "escape": ("Esc", "Esc", "Échap", "Esc"),
    "control": ("Strg", "Ctrl", "Ctrl", "Ctrl"),
    # Local file
    "path_hint": (
        "Pfad zur .flatpak-Datei einfügen",
        "Paste the path to the .flatpak file",
        "Coller le chemin du fichier .flatpak",
        "Pegar la ruta del archivo .flatpak",
    ),
    "paste": ("Einfügen", "Paste", "Coller", "Pegar"),
    "paste_failed": (
        "Zwischenablage nicht verfügbar. Nutze Strg+Umschalt+V im Terminal.",
        "Clipboard unavailable. Use Ctrl+Shift+V in the terminal.",
        "Presse-papiers indisponible. Utilise Ctrl+Maj+V dans le terminal.",
        "Portapapeles no disponible. Usa Ctrl+Mayús+V en el terminal.",
    ),
    "local_path": (
        "Bitte gib einen lokalen Dateipfad an.",
        "Enter a local file path.",
        "Indique un chemin de fichier local.",
        "Introduce una ruta de archivo local.",
    ),
    "download_link": (
        "Füge den lokalen Dateipfad ein. Ein Downloadlink reicht hier nicht.",
        "Paste the local file path instead of a download link.",
        "Colle le chemin du fichier local à la place du lien de téléchargement.",
        "Pega la ruta del archivo local en lugar del enlace de descarga.",
    ),
    "single_path": (
        "Bitte füge genau einen Dateipfad ein.",
        "Paste just one file path.",
        "Colle un seul chemin de fichier.",
        "Pega una sola ruta de archivo.",
    ),
    "choose_file": (
        "Wähle die heruntergeladene .flatpak-Datei von VapiCore.",
        "Choose the VapiCore .flatpak file you downloaded.",
        "Sélectionne le fichier .flatpak de VapiCore que tu as téléchargé.",
        "Elige el archivo .flatpak de VapiCore que descargaste.",
    ),
    "no_link": (
        "Bitte wähle die Datei selbst, keine Verknüpfung.",
        "Select the file itself instead of a shortcut.",
        "Sélectionne le fichier lui-même plutôt qu’un raccourci.",
        "Elige el archivo original en lugar de un acceso directo.",
    ),
    "file_not_found": (
        "Datei nicht gefunden oder nicht lesbar. Prüfe den Pfad.",
        "File missing or unreadable. Check the path.",
        "Fichier introuvable ou illisible. Vérifie le chemin.",
        "No se encuentra el archivo o no se puede leer. Comprueba la ruta.",
    ),
    "file_missing": (
        "Im gewählten Ordner fehlt {name}.",
        "The selected folder does not contain {name}.",
        "Le dossier choisi ne contient pas {name}.",
        "Falta {name} en la carpeta seleccionada.",
    ),
    "wrong_arch": (
        "Das Flatpak passt nicht zur Architektur dieses Rechners.",
        "This Flatpak is for a different processor architecture.",
        "Ce Flatpak est destiné à une autre architecture de processeur.",
        "Este Flatpak es para otra arquitectura de procesador.",
    ),
    "no_package": (
        "Im Ordner gibt es kein passendes Flatpak für diesen Rechner.",
        "The folder contains no compatible Flatpak for this computer.",
        "Ce dossier ne contient aucun Flatpak compatible avec cet ordinateur.",
        "La carpeta no contiene ningún Flatpak compatible con este equipo.",
    ),
    "wrong_offer": (
        "{manifest} gehört zu {other}. Lege die Prüfdaten für {version} neben die Flatpak-Datei.",
        "{manifest} is for {other}. Place the verification file for {version} next to the Flatpak file.",
        "{manifest} correspond à la version {other}. Place le fichier de vérification de la version {version} à côté du fichier Flatpak.",
        "{manifest} corresponde a {other}. Coloca el archivo de verificación de {version} junto al archivo Flatpak.",
    ),
    "no_proof": (
        "Die Prüfdaten fehlen. Verwende den ursprünglichen Dateinamen oder lege {manifest} aus demselben Release neben die Datei.",
        "Missing verification data. Use the original filename or place {manifest} from the same release next to the file.",
        "Les données de vérification manquent. Garde le nom d’origine ou place {manifest} de la même version à côté du fichier.",
        "Faltan los datos de verificación. Usa el nombre original o coloca {manifest} de la misma versión junto al archivo.",
    ),
    "wrong_size": (
        "Die Dateigröße stimmt für VapiCore {version} nicht. Prüfe den Download.",
        "The file size does not match VapiCore {version}. Check the download.",
        "La taille du fichier ne correspond pas à VapiCore {version}. Vérifie le téléchargement.",
        "El tamaño del archivo no corresponde a VapiCore {version}. Comprueba la descarga.",
    ),
    # Signed updates
    "bad_json": (
        "Die Updateinformationen sind unlesbar.",
        "The update information is unreadable.",
        "Les informations de mise à jour sont illisibles.",
        "No se puede leer la información de actualización.",
    ),
    "bad_update": (
        "Die Updateinformationen passen nicht zu VapiCore.",
        "The update information does not match VapiCore.",
        "Les informations de mise à jour ne correspondent pas à VapiCore.",
        "La información de actualización no corresponde a VapiCore.",
    ),
    "bad_date": (
        "Ungültiges Datum in den Updateinformationen.",
        "Invalid date in the update information.",
        "Date incorrecte dans les informations de mise à jour.",
        "Fecha incorrecta en la información de actualización.",
    ),
    "damaged": (
        "Die Signatur oder die Updateinformationen sind beschädigt.",
        "The signature or update information is corrupt.",
        "La signature ou les informations de mise à jour sont endommagées.",
        "La firma o la información de actualización están dañadas.",
    ),
    "unknown_key": (
        "Unbekannter Signierschlüssel. Prüfe, ob es einen neueren Helper gibt.",
        "Unknown signing key. Check for a newer helper.",
        "Clé de signature inconnue. Vérifie si une version plus récente du Helper existe.",
        "Clave de firma desconocida. Comprueba si hay una versión más reciente del Helper.",
    ),
    "openssl": (
        "Für die Signaturprüfung wird OpenSSL 3 benötigt.",
        "Signature verification requires OpenSSL 3.",
        "La vérification de la signature nécessite OpenSSL 3.",
        "Se necesita OpenSSL 3 para verificar la firma.",
    ),
    "bad_signature": (
        "Signaturprüfung fehlgeschlagen. Prüfe die Quelle und deine OpenSSL-Version.",
        "Signature verification failed. Check the source and your OpenSSL version.",
        "Échec de la vérification de la signature. Vérifie la source et ta version d’OpenSSL.",
        "No se pudo verificar la firma. Comprueba la fuente y tu versión de OpenSSL.",
    ),
    "future": (
        "Das Update liegt in der Zukunft. Prüfe die Systemzeit.",
        "The update is dated in the future. Check the system clock.",
        "La date de la mise à jour est dans le futur. Vérifie l’horloge du système.",
        "La fecha de la actualización está en el futuro. Comprueba la hora del sistema.",
    ),
    "expired": (
        "Das Updateangebot ist abgelaufen. Prüfe die Uhrzeit und suche ein neues Angebot.",
        "The update offer has expired. Check your clock and look for a new offer.",
        "L’offre de mise à jour a expiré. Vérifie l’heure et recherche une nouvelle mise à jour.",
        "La oferta de actualización ha caducado. Comprueba la hora y busca una actualización.",
    ),
    "bad_length": (
        "Die Updateinformationen sind leer oder zu groß.",
        "The update information is empty or too large.",
        "Les informations de mise à jour sont vides ou trop volumineuses.",
        "La información de actualización está vacía o es demasiado grande.",
    ),
    "redirect": (
        "Unerwartete Weiterleitung. Der Download wurde gestoppt.",
        "Unexpected redirect. Download stopped.",
        "Redirection inattendue. Téléchargement interrompu.",
        "Redirección inesperada. Se detuvo la descarga.",
    ),
    "unexpected": (
        "Unerwartete Antwort von {source}.",
        "Unexpected response from {source}.",
        "Réponse inattendue de {source}.",
        "Respuesta inesperada de {source}.",
    ),
    "not_public": (
        "Die Veröffentlichung ist auf {source} nicht öffentlich verfügbar (404).",
        "The release is not publicly available on {source} (404).",
        "La version n’est pas accessible au public sur {source} (404).",
        "La versión no está disponible públicamente en {source} (404).",
    ),
    "rejected": (
        "{source} hat die Anfrage abgewiesen ({code}). Versuche es später erneut.",
        "{source} rejected the request ({code}). Try again later.",
        "{source} a refusé la demande ({code}). Réessaie plus tard.",
        "{source} rechazó la solicitud ({code}). Inténtalo más tarde.",
    ),
    "http": (
        "{source} meldet HTTP {code}.",
        "{source} returned HTTP {code}.",
        "{source} a renvoyé le code HTTP {code}.",
        "{source} devolvió el código HTTP {code}.",
    ),
    "invalid_reply": (
        "Ungültige Antwort von {source}.",
        "Invalid response from {source}.",
        "Réponse incorrecte de {source}.",
        "Respuesta no válida de {source}.",
    ),
    "no_connection": (
        "Verbindung zu {source} fehlgeschlagen. Prüfe deinen Internetzugang.",
        "Could not connect to {source}. Check your internet connection.",
        "Connexion à {source} impossible. Vérifie ta connexion Internet.",
        "No se pudo conectar con {source}. Comprueba tu conexión a Internet.",
    ),
    "search_timeout": (
        "Die Updatesuche hat zu lange gedauert.",
        "The update check timed out.",
        "La recherche de mises à jour a pris trop de temps.",
        "Se agotó el tiempo de búsqueda de actualizaciones.",
    ),
    "incomplete_list": (
        "Die Versionsliste ist unvollständig. Bitte prüfe die Downloads im Projekt.",
        "The version list is incomplete. Check the project downloads.",
        "La liste des versions est incomplète. Vérifie les téléchargements du projet.",
        "La lista de versiones está incompleta. Revisa las descargas del proyecto.",
    ),
    "try_beta": (
        "Wähle bei Bedarf auch Beta-Versionen.",
        "You can also include beta versions.",
        "Tu peux aussi inclure les versions bêta.",
        "También puedes incluir versiones beta.",
    ),
    "no_version": (
        "Auf {source} ist noch keine passende Version veröffentlicht.",
        "No compatible version is available on {source} yet.",
        "Aucune version compatible n’est encore disponible sur {source}.",
        "Todavía no hay una versión compatible en {source}.",
    ),
    "no_flatpak": (
        "Die geprüften Versionen enthalten kein passendes Linux-Flatpak.",
        "None of the checked releases include a compatible Linux Flatpak.",
        "Aucune version vérifiée ne contient de Flatpak compatible pour Linux.",
        "Ninguna de las versiones revisadas incluye un Flatpak compatible para Linux.",
    ),
    "search_source": (
        "Suche auf {source} nach einer passenden Version …",
        "Looking for a compatible version on {source} …",
        "Recherche d’une version compatible sur {source}…",
        "Buscando una versión compatible en {source}…",
    ),
    # Verification and installation
    "checking": (
        "VapiCore wird geprüft …",
        "Checking VapiCore …",
        "Vérification de VapiCore…",
        "Comprobando VapiCore…",
    ),
    "file": ("Datei", "File", "Fichier", "Archivo"),
    "download": ("Download", "Download", "Téléchargement", "Descarga"),
    "disk_full": (
        "Im temporären Ordner ist zu wenig Speicherplatz frei.",
        "Not enough free space in the temporary folder.",
        "Espace insuffisant dans le dossier temporaire.",
        "No hay suficiente espacio en la carpeta temporal.",
    ),
    "verify": (
        "Prüfe das Flatpak …",
        "Verifying the Flatpak …",
        "Vérification du Flatpak…",
        "Verificando el Flatpak…",
    ),
    "downloading": (
        "Lade das Flatpak von {source} …",
        "Downloading the Flatpak from {source} …",
        "Téléchargement du Flatpak depuis {source}…",
        "Descargando el Flatpak de {source}…",
    ),
    "download_timeout": (
        "Der Download hat zu lange gedauert.",
        "The download timed out.",
        "Le téléchargement a pris trop de temps.",
        "Se agotó el tiempo de descarga.",
    ),
    "too_large": (
        "Die Datei ist größer als angegeben.",
        "The file is larger than expected.",
        "Le fichier est plus volumineux que prévu.",
        "El archivo es más grande de lo esperado.",
    ),
    "incomplete": (
        "Die Datei ist unvollständig.",
        "The file is incomplete.",
        "Le fichier est incomplet.",
        "El archivo está incompleto.",
    ),
    "checksum": (
        "Die SHA-256-Prüfsumme stimmt nicht. Das Paket wird verworfen.",
        "SHA-256 checksum mismatch. Discarding the bundle.",
        "La somme de contrôle SHA-256 ne correspond pas. Le paquet sera rejeté.",
        "La suma de comprobación SHA-256 no coincide. Se descartará el paquete.",
    ),
    "verified": (
        "Signatur, Dateigröße und SHA-256 stimmen.",
        "Signature, file size and SHA-256 verified.",
        "Signature, taille du fichier et somme SHA-256 vérifiées.",
        "Firma, tamaño del archivo y suma SHA-256 verificados.",
    ),
    "status_unknown": (
        "Flatpak konnte den Installationsstatus nicht ermitteln.",
        "Flatpak could not determine the installation status.",
        "Flatpak n’a pas pu déterminer l’état de l’installation.",
        "Flatpak no pudo determinar el estado de la instalación.",
    ),
    "multiple": (
        "Mehrere VapiCore-Installationen im Benutzerkonto. Prüfe den Flatpak-Zweig.",
        "Multiple VapiCore installations in your account. Check the Flatpak branch.",
        "Plusieurs installations de VapiCore sur ton compte. Vérifie la branche Flatpak.",
        "Hay varias instalaciones de VapiCore en tu cuenta. Comprueba la rama de Flatpak.",
    ),
    "no_location": (
        "Flatpak hat keinen Installationsort gemeldet.",
        "Flatpak did not report an installation location.",
        "Flatpak n’a pas indiqué le dossier d’installation.",
        "Flatpak no indicó la ubicación de la instalación.",
    ),
    "running": (
        "VapiCore läuft noch. Beende die App vollständig, auch im Infobereich.",
        "VapiCore is still running. Quit the app, including its tray icon.",
        "VapiCore est encore ouvert. Quitte aussi l’application dans la zone de notification.",
        "VapiCore sigue abierto. Cierra la aplicación también en la bandeja del sistema.",
    ),
    "runtime": (
        "Die Flatpak-Laufzeit {runtime} fehlt. Installiere sie zuerst mit Internetzugang.",
        "The Flatpak runtime {runtime} is missing. Install it first with an internet connection.",
        "L’environnement d’exécution Flatpak {runtime} manque. Connecte-toi à Internet pour l’installer d’abord.",
        "Falta el entorno de ejecución de Flatpak {runtime}. Conéctate a Internet para instalarlo primero.",
    ),
    "flatpak_error": (
        "Flatpak konnte den Vorgang nicht abschließen (Code {code}).",
        "Flatpak could not complete the operation (code {code}).",
        "Flatpak n’a pas pu terminer l’opération (code {code}).",
        "Flatpak no pudo completar la operación (código {code}).",
    ),
    "unsupported": (
        "Für die Architektur dieses Rechners ist kein Flatpak vorgesehen.",
        "No Flatpak is available for this processor architecture.",
        "Aucun Flatpak n’est prévu pour cette architecture de processeur.",
        "No hay ningún Flatpak para esta arquitectura de procesador.",
    ),
    "ask_install": (
        "VapiCore installieren?",
        "Install VapiCore?",
        "Installer VapiCore ?",
        "¿Instalar VapiCore?",
    ),
    "ask_update": (
        "VapiCore aktualisieren?",
        "Update VapiCore?",
        "Mettre à jour VapiCore ?",
        "¿Actualizar VapiCore?",
    ),
    "ask_repair": ("VapiCore reparieren?", "Repair VapiCore?", "Réparer VapiCore ?", "¿Reparar VapiCore?"),
    "ask_remove": (
        "VapiCore deinstallieren?",
        "Uninstall VapiCore?",
        "Désinstaller VapiCore ?",
        "¿Desinstalar VapiCore?",
    ),
    "unreadable": (
        "Die installierte Version ist unlesbar. Eine sichere Reparatur oder Aktualisierung ist nicht möglich. Du kannst VapiCore deinstallieren und neu installieren. Deine Daten bleiben erhalten.",
        "Cannot read the installed version. Repairing or updating it safely is not possible. You can uninstall and reinstall VapiCore. Your data will be kept.",
        "La version installée est illisible. Impossible de la réparer ou de la mettre à jour en toute sécurité. Tu peux désinstaller puis réinstaller VapiCore. Tes données seront conservées.",
        "No se puede leer la versión instalada ni repararla o actualizarla de forma segura. Puedes desinstalar y volver a instalar VapiCore. Se conservarán tus datos.",
    ),
    "wrong_branch": (
        "Die vorhandene Installation gehört zu einem anderen Flatpak-Zweig.",
        "The current installation uses a different Flatpak branch.",
        "L’installation actuelle utilise une autre branche Flatpak.",
        "La instalación actual usa otra rama de Flatpak.",
    ),
    "no_install": (
        "VapiCore ist für dieses Benutzerkonto nicht installiert.",
        "VapiCore is not installed for this user account.",
        "VapiCore n’est pas installé pour ce compte.",
        "VapiCore no está instalado en esta cuenta.",
    ),
    "choose_current": (
        "Wähle die Flatpak-Datei der installierten Version.",
        "Choose the Flatpak file for the installed version.",
        "Sélectionne le fichier Flatpak de la version installée.",
        "Selecciona el archivo Flatpak de la versión instalada.",
    ),
    "search_version": (
        "Suche VapiCore {version} auf {source} …",
        "Looking for VapiCore {version} on {source} …",
        "Recherche de VapiCore {version} sur {source}…",
        "Buscando VapiCore {version} en {source}…",
    ),
    "repair_hint": (
        "Für die Reparatur kannst du auch „{action}“ wählen.",
        "You can also choose “{action}” to repair VapiCore.",
        "Pour la réparation, tu peux aussi choisir « {action} ».",
        "Para reparar VapiCore también puedes elegir «{action}».",
    ),
    "repair_version": (
        "Zur Reparatur brauchst du das Flatpak für VapiCore {version}.",
        "Repair requires the Flatpak for VapiCore {version}.",
        "Pour la réparation, il te faut le Flatpak de VapiCore {version}.",
        "Para la reparación necesitas el Flatpak de VapiCore {version}.",
    ),
    "no_newer": (
        "Keine neuere Version auf {source} gefunden. Viel Spaß beim Mischen!",
        "No newer version found on {source}. Happy mixing!",
        "Aucune version plus récente sur {source}. Bons mélanges !",
        "No hay versiones más recientes en {source}. ¡Disfruta de tus mezclas!",
    ),
    "keep_newer": (
        "Deine installierte Version ist neuer. Sie bleibt erhalten.",
        "Your installed version is newer. It will be kept.",
        "Ta version est plus récente. Elle sera conservée.",
        "Tu versión es más reciente. Se conservará.",
    ),
    "wrong_build": (
        "Für die Reparatur muss auch die Buildkennung übereinstimmen.",
        "The build ID must also match for a repair.",
        "L’identifiant de compilation doit aussi correspondre pour la réparation.",
        "Para la reparación también debe coincidir el identificador de compilación.",
    ),
    "reinstall": (
        "Die gleiche Version wird neu installiert. Datenbanken und Einstellungen bleiben erhalten.",
        "This will reinstall the same version and keep your databases and settings.",
        "La même version sera réinstallée. Tes bases de données et paramètres seront conservés.",
        "Se reinstalará la misma versión. Se conservarán tus bases de datos y ajustes.",
    ),
    "access": (
        "VapiCore kann auf deinen persönlichen Ordner und Geräte zugreifen.",
        "VapiCore can access your home folder and devices.",
        "VapiCore peut accéder à ton dossier personnel et à tes périphériques.",
        "VapiCore puede acceder a tu carpeta personal y a tus dispositivos.",
    ),
    "runtime_offline": (
        "Offline · Die benötigte Flatpak-Laufzeit muss bereits installiert sein.",
        "Offline · The required Flatpak runtime must already be installed.",
        "Hors ligne · L’environnement d’exécution Flatpak requis doit déjà être installé.",
        "Sin conexión · El entorno de ejecución de Flatpak necesario ya debe estar instalado.",
    ),
    "runtime_online": (
        "Download von {source} · Flatpak kann benötigte Laufzeitpakete nachladen.",
        "Download from {source} · Flatpak may download required runtimes.",
        "Téléchargement depuis {source} · Flatpak peut télécharger les environnements d’exécution nécessaires.",
        "Descarga de {source} · Flatpak puede descargar los entornos de ejecución necesarios.",
    ),
    "keep_data": (
        "Datenbanken und Einstellungen bleiben erhalten.",
        "Your databases and settings will be kept.",
        "Tes bases de données et paramètres seront conservés.",
        "Se conservarán tus bases de datos y ajustes.",
    ),
    "changed": (
        "Die Installation hat sich inzwischen geändert. Bitte wähle sie erneut.",
        "The installation has changed. Select it again.",
        "L’installation a changé. Sélectionne-la à nouveau.",
        "La instalación ha cambiado. Vuelve a seleccionarla.",
    ),
    "repairing": (
        "Flatpak repariert VapiCore …",
        "Flatpak is repairing VapiCore …",
        "Réparation de VapiCore par Flatpak…",
        "Flatpak está reparando VapiCore…",
    ),
    "installing": (
        "Flatpak richtet VapiCore ein …",
        "Flatpak is installing VapiCore …",
        "Installation de VapiCore par Flatpak…",
        "Flatpak está instalando VapiCore…",
    ),
    "removing": (
        "Flatpak entfernt VapiCore …",
        "Flatpak is uninstalling VapiCore …",
        "Désinstallation de VapiCore par Flatpak…",
        "Flatpak está desinstalando VapiCore…",
    ),
    "unconfirmed": (
        "Die erwartete Version konnte nach der Installation nicht bestätigt werden.",
        "Could not confirm the expected version after installation.",
        "Impossible de confirmer la version attendue après l’installation.",
        "No se pudo confirmar la versión esperada tras la instalación.",
    ),
    "done_install": (
        "VapiCore {version} erfolgreich installiert. Viel Spaß beim Mischen!",
        "VapiCore {version} installed. Happy mixing!",
        "VapiCore {version} est installé. Bons mélanges !",
        "Se instaló VapiCore {version}. ¡Disfruta de tus mezclas!",
    ),
    "done_update": (
        "VapiCore {version} erfolgreich aktualisiert. Viel Spaß beim Mischen!",
        "VapiCore updated to {version}. Happy mixing!",
        "VapiCore a été mis à jour vers la version {version}. Bons mélanges !",
        "VapiCore se actualizó a la versión {version}. ¡Disfruta de tus mezclas!",
    ),
    "done_repair": (
        "VapiCore {version} erfolgreich repariert. Viel Spaß beim Mischen!",
        "VapiCore {version} repaired. Happy mixing!",
        "VapiCore {version} est réparé. Bons mélanges !",
        "Se reparó VapiCore {version}. ¡Disfruta de tus mezclas!",
    ),
    "still_installed": (
        "VapiCore ist weiterhin installiert.",
        "VapiCore is still installed.",
        "VapiCore est toujours installé.",
        "VapiCore sigue instalado.",
    ),
    "done_remove": (
        "VapiCore wurde entfernt. Deine Daten bleiben erhalten.",
        "VapiCore was removed. Your data has been kept.",
        "VapiCore a été désinstallé. Tes données ont été conservées.",
        "Se desinstaló VapiCore. Se han conservado tus datos.",
    ),
    # Errors and command line
    "error": ("Fehler", "Error", "Erreur", "Error"),
    "report": ("Problem melden", "Report a problem", "Signaler un problème", "Informar de un problema"),
    "cancelled": ("Abgebrochen.", "Cancelled.", "Opération annulée.", "Operación cancelada."),
    "timeout": (
        "Das System hat nicht rechtzeitig geantwortet.",
        "The system did not respond in time.",
        "Le système n’a pas répondu à temps.",
        "El sistema no respondió a tiempo.",
    ),
    "system_error": ("Systemfehler", "System error", "Erreur système", "Error del sistema"),
    "failed": (
        "Der Vorgang konnte nicht abgeschlossen werden.",
        "Could not complete the operation.",
        "Impossible de terminer l’opération.",
        "No se pudo completar la operación.",
    ),
    "no_sudo": (
        "Starte den Helper in deinem Benutzerkonto ohne sudo.",
        "Run the helper as your own user without sudo.",
        "Lance le Helper depuis ton compte sans sudo.",
        "Inicia el Helper desde tu cuenta de usuario sin sudo.",
    ),
    "missing_flatpak": (
        "Flatpak fehlt. Installiere es über die Softwareverwaltung deiner Distribution.",
        "Flatpak is missing. Install it using your distribution’s software manager.",
        "Flatpak est absent. Installe-le avec le gestionnaire de logiciels de ta distribution.",
        "Falta Flatpak. Instálalo con el gestor de software de tu distribución.",
    ),
    "check_done": (
        "VapiCore {version} geprüft. Keine Installation ausgeführt.",
        "VapiCore {version} verified. Nothing was installed.",
        "VapiCore {version} vérifié. Aucune installation effectuée.",
        "Se verificó VapiCore {version}. No se instaló nada.",
    ),
    "help": ("Hilfe anzeigen", "Show help", "Afficher l’aide", "Mostrar la ayuda"),
    "help_version": (
        "Version des Helpers anzeigen",
        "Show the helper version",
        "Afficher la version du Helper",
        "Mostrar la versión del Helper",
    ),
    "help_offline": (
        "Ohne Onlineprüfung starten",
        "Skip the online update check",
        "Démarrer sans vérification en ligne",
        "Iniciar sin buscar actualizaciones en línea",
    ),
    "path": ("PFAD", "PATH", "CHEMIN", "RUTA"),
    "help_local": (
        "Menü mit lokaler Datei oder Releaseordner öffnen",
        "Open the menu with a local file or release directory",
        "Ouvrir le menu avec un fichier local ou un dossier de version",
        "Abrir el menú con un archivo local o la carpeta de una versión",
    ),
    "help_check": (
        "Lokales Paket prüfen und beenden",
        "Verify a local bundle and exit",
        "Vérifier le paquet local et quitter",
        "Verificar el paquete local y salir",
    ),
    "help_light": (
        "Farben für helle Terminals",
        "Use colours for light terminals",
        "Utiliser les couleurs pour terminal clair",
        "Usar colores para terminales claros",
    ),
    "help_plain": (
        "Einfaches Textmenü verwenden",
        "Use the plain text menu",
        "Utiliser le menu en texte simple",
        "Usar el menú de texto sencillo",
    ),
}
