# NVUNLOCKwVENTOY

[![Latest release](https://img.shields.io/github/v/release/oktay-du/NVUNLOCKwVENTOY)](https://github.com/oktay-du/NVUNLOCKwVENTOY/releases/latest) [![Downloads](https://img.shields.io/github/downloads/oktay-du/NVUNLOCKwVENTOY/total)](https://github.com/oktay-du/NVUNLOCKwVENTOY/releases) [![Quality](https://github.com/oktay-du/NVUNLOCKwVENTOY/actions/workflows/quality.yml/badge.svg?branch=main)](https://github.com/oktay-du/NVUNLOCKwVENTOY/actions/workflows/quality.yml) [![Security](https://github.com/oktay-du/NVUNLOCKwVENTOY/actions/workflows/security.yml/badge.svg?branch=main)](https://github.com/oktay-du/NVUNLOCKwVENTOY/actions/workflows/security.yml)

[Windows-ZIP herunterladen](https://github.com/oktay-du/NVUNLOCKwVENTOY/releases/download/v0.79.0/NVUNLOCKwVENTOY-0.79.0-Windows-x64.zip) · [Alle Downloads](https://github.com/oktay-du/NVUNLOCKwVENTOY/releases/tag/v0.79.0) · [Projektseite](https://oktay-du.github.io/NVUNLOCKwVENTOY/) · [English](README.md)

**Vom USB-Stick starten, eine zweite SSD einrichten oder NVUNLOCK einmal ohne USB vor Windows laden.** Öffne in Studio **Device & USB → Choose installation**. Die Auswahl zeigt dir zuerst den geplanten Vorgang.

| Dein Ziel | Auswahl in Studio | Was passiert? |
| --- | --- | --- |
| **USB-Stick einrichten** | **1 · New installation** | Ventoy bietet Windows mit oder ohne NVUNLOCK und deine ISOs an. Die Neueinrichtung löscht alle Partitionen auf dem Stick. |
| **Intern installieren** | **1 · New installation → Internal SSD** | Wähle eine leere zweite SSD. Das Windows-Systemlaufwerk ist für diese Installation ausgeschlossen. |
| **Einmal ohne USB starten** | **5 · Temporary Start** | NVUNLOCK läuft beim nächsten Start vor Windows. Danach gilt wieder die normale UEFI-Startreihenfolge. Du kannst den vorgemerkten Start abbrechen. |

Für den [Einmalstart](docs/STUDIO-0783.md) braucht die Windows-SSD eine geeignete NVONCE-Partition oder 512 MiB zusammenhängenden, nicht zugeordneten Speicher hinter Windows. Nach Bestätigung kann Studio dort eine Partition anlegen.

**Schon eingerichtet?** Mit **2 · Update** aktualisierst du kompatible USB-Sticks und SSDs ohne Neuformatierung. [Alle sechs Optionen und Voraussetzungen](docs/STUDIO-0784.md) · [Dauerstart als Export](docs/STUDIO-0786.md)

**0.79.0 ist experimentell.** Sichere deine Daten vor Änderungen. Der Start auf echter Hardware ist noch nicht bestätigt. Ventoy und nv-uefi-unlocker werden separat heruntergeladen.

[![NVUNLOCKwVENTOY · USB-Installer für NVUNLOCK und Ventoy](docs/images/cover.png)](https://oktay-du.github.io/NVUNLOCKwVENTOY/)

**Start** mit NVUNLOCKwVENTOY.exe und „Portabel starten“. Die Windows-EXE enthält Python. Studio fragt nach Administratorrechten und startet die lokal geprüfte GPU-Diagnose, sofern vorhanden. SSDiag verwendet kurzzeitig einen Treiber.

## Studio bedienen

Mit **Alt + 1 bis 5** wechselst du den Schritt. **Alt + U** springt zum USB-Stick. **Strg + F** öffnet die Paketsuche. **Enter** wählt den ersten Treffer, **Leertaste** schaltet ihn um. Mit **Esc** leerst du das Suchfeld. **F1** öffnet die Hilfe zum aktuellen Schritt. Unter „Ordner und Bootstruktur“ findest du die sieben Themen rund um den Stick.

**USB prüfen** liest unter Windows das Bootziel eines eingerichteten Sticks und prüft vier Konfigurationsdateien auf exklusive Lesbarkeit. Bei einer belegten Datei kann Windows beteiligte Prozesse und ihre PID melden. Eine solche Meldung ist ein Hinweis auf einen offenen Zugriff. Sie beweist weder eine Schreibsperre noch die Ursache einer früheren Blockade. Die Prüfung beendet keine Dienste. Bei der Partitionierung ist eine separate Paragon-Pause wählbar.

## Stick prüfen

Öffne PowerShell 7 im entpackten Ordner. Die Prüfung liest die Partitionen und das gespeicherte Bootprotokoll. Sie startet keine EXE vom Stick, schreibt keine Dateien und verbindet sich mit keinem anderen Rechner.

~~~powershell
pwsh -NoProfile -File .\Test-USB.ps1
~~~

Bei mehreren Sticks erscheint ein Abschnitt pro physischem Datenträger. Für einen einzelnen Stick kannst du die angezeigte Nummer mit -DiskNumber angeben. Die Nummer kann sich nach dem Umstecken ändern.

Im UEFI Ventoy wählen. „Windows mit Mods“ lädt NVUNLOCK einmal von P3, anschließend den Windows Boot Manager. „Windows ohne Mods“ und ISO-Starts überspringen diesen EFI-Loader. Bereits installierte Windows-Einstellungen bleiben aktiv. Beim Aktualisieren eines alten Layouts wird der verifizierte frühe Loader gesichert und aus dem Fallback-Pfad entfernt. Kopiere keine tx.ini von einem anderen Stick.

**Einen echten Start separat prüfen.** Nach dem Booten das neue Protokoll und SSDiag prüfen. Erst danach die tatsächlich gestartete Konfiguration im Verlauf bestätigen.

## Programm starten

Beim Start aus dem Quellcode werden Python ab 3.11 mit Tk und PowerShell 7 benötigt. Studio fordert Administratorrechte an. Für die reine Stickprüfung genügt der Befehl oben.

~~~powershell
pwsh -NoProfile -File .\Start.ps1
~~~

**„Alle Partitionen löschen“ löscht den gesamten Datenträger einschließlich DATA.** Sichere alle Dateien separat. Die Erstellung kann externe Programme laden und ausführen, Laufwerke aushängen und den USB-Stick neu partitionieren. „Dateien aktualisieren“ ändert Dateien inklusive Startkonfiguration und setzt einen vollständigen Stick voraus. Die erweiterte Systemdiagnose ist mit -LocalOnly -NoReport lokal und ohne Berichtsdatei nutzbar. Für ssdiag ist zusätzlich -RunSsdiag und eine geprüfte lokale Datei erforderlich.

Der alte Installer und einige Hilfsbefehle verwenden C:\AI\NVUNLOCKwVENTOY als Ziel. Für die Prüfung ist keine Installation nötig. Die frühere Dokumentation in docs/de/history ist ein Archiv.

## Weitere Funktionen

<details>
<summary><strong>GPU-BIOS-Rettung, Taste 9 und Sprachführung</strong></summary>

**Kein Bild nach einem fehlerhaften GPU-BIOS-Update?** Im Ventoy-Menü F6 öffnet **9** auf einem vorbereiteten Stick die BIOS-Rettung. Sie kann das gesicherte Original-BIOS einer noch erkennbaren AMD- oder NVIDIA-Grafikkarte zurückspielen. Die Taste allein löst keinen Flash aus. Der Ablauf wurde noch nicht auf echter Hardware bestätigt.

Version 0.79.0 ergänzt [GPU-App-Profile](docs/GPU-MODS.md) und eine [Sprachführung](docs/RECOVERY.md#spoken-guidance). Bei der Bildfrage bleibt die Sprache mit einer zweiten **9** eingeschaltet. Jede andere Taste schaltet sie ohne Enter aus. Dafür benötigt WinPE eine funktionierende Audioausgabe. Die Vorversion 0.78.8 hat nur Signaltöne.

Für die BIOS-Rettung bei älteren Medien bitte WinPE neu erstellen und bestehende Rettungsmedien aktualisieren. Die Auswahl stoppt bei mehrdeutigen oder unvollständigen PCI-Kennungen.

- [Erste Konfiguration, BIOS-Sicherungen, Flasher und Taste 9](docs/RECOVERY.md)

</details>

<details>
<summary><strong>Jarvis, 30 MCP-Werkzeuge und Sprachen</strong></summary>

- [Jarvis, MCP, CLI und der Schalter „Volle Kontrolle“](docs/JARVIS.md)

Studio startet auf Englisch. Unter **Tools → Language** kannst du Deutsch, Türkisch oder Arabisch auswählen. Öffne Studio anschließend erneut. Fehlende Übersetzungen erscheinen auf Englisch. CLI, MCP und technische Werte sind englisch. Die optionale Datenpartition heißt jetzt DATA.

Für Windows stehen Studio, nvunlock-cli.exe und nvunlock.ps1 zur Verfügung. Die EXE-Dateien enthalten ihre eigene Python-Laufzeit. Unter Linux dienen ./nvunlock und das DEB der Vorschau und MCP-Steuerung. Sie benötigen Python ab 3.11. Das Formatieren und die WinPE-Erstellung erfordern Windows.

</details>

<details>
<summary><strong>GPU-Werkzeuge, Windows-Einstellungen und ältere Versionen</strong></summary>

Der Downloader führt Programme für NVIDIA, AMD und Intel auf. Manche Pakete musst du direkt beim Anbieter beziehen. Studio zeigt Dienste und Registry-Änderungen an. Skripte kannst du auf dem Stick mitnehmen.

Die öffentlichen Pakete enthalten keine Linux-Wartungs- und VM-Testabbilder. Die zugehörigen Funktionen benötigen einen lokalen Entwickler-Build. Beachte die [Lizenzen](THIRD-PARTY.md). Ein Download über Studio gewährt keine zusätzlichen Nutzungsrechte.

[Archiv zu 0.78.2](docs/STUDIO-0782.md)

</details>

Für den eigenen Projektcode gilt [PolyForm Noncommercial 1.0.0](LICENSE). Python und Fremdkomponenten behalten ihre Lizenzen. ROMs, Flasher, WinPE-Abbilder und private Sicherungen gehören nicht ins Repository.
