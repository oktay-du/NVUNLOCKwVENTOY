# NVUNLOCKwVENTOY

[![Latest release](https://img.shields.io/github/v/release/oktay-du/NVUNLOCKwVENTOY)](https://github.com/oktay-du/NVUNLOCKwVENTOY/releases/latest) [![Downloads](https://img.shields.io/github/downloads/oktay-du/NVUNLOCKwVENTOY/total)](https://github.com/oktay-du/NVUNLOCKwVENTOY/releases) [![Quality](https://github.com/oktay-du/NVUNLOCKwVENTOY/actions/workflows/quality.yml/badge.svg?branch=main)](https://github.com/oktay-du/NVUNLOCKwVENTOY/actions/workflows/quality.yml) [![Security](https://github.com/oktay-du/NVUNLOCKwVENTOY/actions/workflows/security.yml/badge.svg?branch=main)](https://github.com/oktay-du/NVUNLOCKwVENTOY/actions/workflows/security.yml)

**NVUNLOCK per USB oder direkt von der SSD starten**

Wähle in Studio einen USB-Stick, eine leere zweite SSD oder den einmaligen Start vor Windows. Für einen vorhandenen Stick reicht meist ein Update.

[Windows x64 · EXE](https://github.com/oktay-du/NVUNLOCKwVENTOY/releases/download/v0.80.0/NVUNLOCKwVENTOY-0.80.0-x64.exe) · [USB per PowerShell · PS1](https://github.com/oktay-du/NVUNLOCKwVENTOY/releases/download/v0.80.0/NVUNLOCK-USB.ps1) · [Debian · DEB](https://github.com/oktay-du/NVUNLOCKwVENTOY/releases/download/v0.80.0/NVUNLOCKwVENTOY-0.80.0.deb)

[Projektseite](https://oktay-du.github.io/NVUNLOCKwVENTOY/) · [Release v0.80.0](https://github.com/oktay-du/NVUNLOCKwVENTOY/releases/tag/v0.80.0) · [SHA-256](https://github.com/oktay-du/NVUNLOCKwVENTOY/releases/download/v0.80.0/SHA256SUMS.txt) · [English](README.md)

Windows speichert Registry-Sicherungen, Einstellungen und Diagnoseberichte in %LOCALAPPDATA%\NVUNLOCKwVENTOY\Backups. Pro Kategorie bleiben die fünf jüngsten abgeschlossenen Stände erhalten. Bestehende Desktop-Sicherungen bleiben unangetastet. Für die Wiederherstellung einer alten Registry-Sicherung gehören ihr Ordner und die passende Verweisdatei in den Unterordner Registry. Den Pfad in der Verweisdatei anpassen.

[![NVUNLOCKwVENTOY · Windows](docs/images/studio-0.png)](https://oktay-du.github.io/NVUNLOCKwVENTOY/#tour)

## Funktionen

<details>
<summary>USB-Stick, interne SSD oder einmaliger Start</summary>

Richte einen neuen Ventoy-Stick oder eine leere zweite SSD ein. Beide Wege löschen den gewählten Datenträger. Für einen einzelnen Start vor Windows verwendet Studio eine geeignete NVONCE-Partition oder 512 MiB nicht zugeordneten Platz direkt hinter Windows. Ein echter Start auf der Zielhardware steht als Test noch aus.

</details>

<details>
<summary>Bootmenü und Profile auf vorhandenen Sticks aktualisieren</summary>

Prüfe zuerst den Aufbau des Sticks. Auf kompatiblen Medien kannst du nur die Startdateien erneuern oder auch Profile und Pakete aktualisieren. Die PowerShell-Option `update` ersetzt NVUNLOCK und SSDiag und behält Ventoy, die Partitionen und deine Profile bei.

</details>

<details>
<summary>GPU-Profile für Spiele und andere Programme erstellen</summary>

Wähle Grafikkarte, Generation und Zielsystem. Du kannst Einstellungen für einen anderen PC vorbereiten. Die Reihenfolge bestimmt, welche Option bei einem Konflikt gilt. Die Vorschau zeigt, welche Einstellungen Studio übernimmt oder überspringt.

</details>

<details>
<summary>Werkzeuge mitnehmen und Startversuche vergleichen</summary>

Der Katalog enthält Werkzeuge für NVIDIA, AMD und Intel. Einige beziehst du direkt beim Hersteller. Prüfe unter Windows den Dienststatus und vorgesehene Registry-Änderungen oder nimm Skripte auf dem Stick mit. Die Diagnose vergleicht protokollierte Starts nach PC, GPU, Treiber und Profil.

</details>

<details>
<summary>CLI, MCP und zentrale KI-Steuerung im Heimnetz</summary>

Die Kommandozeile zeigt mit `nvunlock-cli.exe commands` die Befehle. Mit `nvunlock-cli.exe mcp` startet ein KI-Client den eigenen MCP-Server über die Standardein- und -ausgabe. Damit kann er beispielsweise Diagnosen lesen und einen USB-Vorgang planen.

Die Apps der Suite sind für den gemeinsamen Betrieb mit zentraler KI-Steuerung ausgelegt. Über [SharedSetup](https://github.com/oktay-du/SharedSetup) kann die KI unterstützte Apps auf gekoppelten PCs im Heimnetz ansprechen. NVUNLOCK nutzt eine eigene lokale Studio-Kopplung auf dem PC mit dem Laufwerk. Eine Heimnetzkopplung allein gibt keinen Schreibzugriff auf den Stick. Für reine Planung bleibt die Vollsteuerung aus.

</details>

## Windows

Öffne die EXE und bestätige in SharedSetup den Zielordner und die Lizenzen. Für ein Update schließt du die App und öffnest die neue EXE. Desktop, CLI und MCP sind im selben Paket enthalten.

Öffne „Device & USB → Choose installation“. Prüfe Modell, Größe und Datenträgernummer vor der Freigabe. Ein physischer Start und die BIOS-Rettung sind noch nicht auf echter Hardware bestätigt.

### PowerShell für USB

Öffne PowerShell im Downloadordner als Administrator. Der Starter prüft die neueste stabile Version und bietet bei Bedarf das Setup an. Wähle genau einen Befehl.

- `.\NVUNLOCK-USB.ps1 update` aktualisiert NVUNLOCK und SSDiag. Partitionen, Profile und Ventoy bleiben erhalten.
- `.\NVUNLOCK-USB.ps1 new` **löscht den gesamten ausgewählten USB-Stick**. Sichere deine Dateien.

Installierte CLI · `.\nvunlock-cli.exe usb update` / `.\nvunlock-cli.exe usb new`. MCP verwendet `studio_usb` mit lokaler Bestätigung in einer gekoppelten Sitzung.

Starte die Befehle einzeln in PowerShell im Installationsordner. Die zweite Zeile startet den MCP-Server.

```powershell
& ".\nvunlock-cli.exe" commands
& ".\nvunlock-cli.exe" mcp
```

## Debian

Die Debian-Version enthält CLI und MCP. Sie installiert weder Windows Studio noch einen neuen Ventoy-Stick.

```sh
sudo apt install ./NVUNLOCKwVENTOY-0.80.0.deb
nvunlock commands
nvunlock mcp
```

Mit `nvunlock usb update /media/name/NVUNLOCK` aktualisierst du nach Bestätigung nur den EFI-Lader eines kompatiblen Sticks. Passe den Pfad an. Die [Anleitung](https://oktay-du.github.io/NVUNLOCKwVENTOY/#start) erklärt die Voraussetzungen.

<details>
<summary>Mit CLI oder MCP installieren und aktualisieren</summary>

Prüfe im Downloadordner den Plan für einen leeren Zielordner.

```powershell
$setup = ".\NVUNLOCKwVENTOY-0.80.0-x64.exe"
$ziel = "$env:LOCALAPPDATA\Programs\NVUNLOCKwVENTOY"
$env:SHAREDSETUP_REPORT = "$env:TEMP\nv-plan.txt"
Start-Process $setup -Wait -ArgumentList "--plan install `"$ziel`" --no-network"
Get-Content $env:SHAREDSETUP_REPORT
```

Erst nach Prüfung und Zustimmung zu den Lizenzen im Assistenten ausführen.

```powershell
Start-Process $setup -Wait -PassThru -ArgumentList "--apply install `"$ziel`" --confirm --accept --no-network"
```

Für ein Update verwende den registrierten Ordner und ersetze in beiden Befehlen `install` durch `update`. Starte für MCP die Setup-EXE mit `--setup-mcp`. `setup_plan` zeigt die Aktion an. `setup_install` / `setup_update` führen sie nach lokaler Bestätigung aus.

</details>

<details>
<summary>GPU BIOS Rescue</summary>

Taste 9 im Ventoy-F6-Menü öffnet die Rettung auf vorbereiteten Medien. WinPE muss starten, die Karte erkennen und das Original-BIOS finden. Die Taste allein startet keinen Flash. Ein echter Rettungstest steht aus.

[Recovery](docs/RECOVERY.md) · [GPU app settings](docs/GPU-MODS.md)

</details>

<details>
<summary>Quellcode und Paketbau</summary>

Alle Windows-Releases verwenden SharedSetup. Für den Paketbau gelten die versionierten Vorgaben im [SharedSetup catalog](https://github.com/oktay-du/SharedSetup/tree/fa5fb37b516e22ccc8295265cbfc7be0e0c46109/catalog). Der Debian-Build liest seine Abhängigkeiten mit `SHAREDSETUP_COMMIT=999e13a481d722950974016c8a4f821509e9cefe`.

[Download Start.ps1 · 0.80.0](Start.ps1) · Source checkout only

SHA-256 `CC89974E3E2D47EA43A4F65B50445230D3A2B928A76FA456384DDB36758E7512`

</details>

[License](LICENSE) · [Issues](https://github.com/oktay-du/NVUNLOCKwVENTOY/issues) · [Security](https://github.com/oktay-du/NVUNLOCKwVENTOY/security/policy)
