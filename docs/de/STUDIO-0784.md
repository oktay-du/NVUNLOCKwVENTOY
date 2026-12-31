# Studio 0.78.4 · Sechs Installationswege

**Experimenteller Stand, bisher nur virtuell erprobt.** Ein bestätigter Auftrag kann einen echten Datenträger verändern. Datenverlust bei Stromausfall, fehlerhaften Sektoren, Abziehen oder Softwarefehlern ist möglich. Vorher eine unabhängige, lesbare Sicherung und einen Rettungsweg bereithalten.

NVUNLOCKwVENTOY.exe und Maintenance.zip im selben Ordner lassen. In Studio unter der Laufwerksauswahl **Installation wählen …** öffnen. Über Alt + U zur Zielauswahl springen. Im Dialog funktionieren 1 bis 6 und Esc. Das Öffnen des Dialogs führt keinen Auftrag aus.

| Wahl | Ziel | Ablauf |
| --- | --- | --- |
| 1 | Neu einrichten | USB-Stick nach gesonderter Bestätigung löschen oder eine leere zweite interne SSD einrichten. |
| 2 | Aktualisieren | USB-Sticks und interne SSDs mit Ventoy und NVUNLOCK gemeinsam anzeigen. Dateien aktualisieren, Partitionen behalten. |
| 3 | Keep Data · USB | Partitionen auf dem USB-Stick verschieben. |
| 4 | Keep Data · SSD | Partitionen auf der zweiten internen SSD verschieben. |
| 5 | Temporary Start | Einmal vor Windows starten. Eigene NVONCE-Partition → rc7 → originaler Windows Boot Manager. Hier auch einen vorgemerkten Linux- oder rc7-Start zurücknehmen. |
| 6 | Virtuelles Laufwerk | Neues GPT-Abbild NVUNLOCK.img mit FAT32 und rc7 unter %LOCALAPPDATA%\NVUNLOCKwVENTOY\Maintenance. Als RAW-Laufwerk in einer UEFI-VM nutzbar. Für die Windows-Übergabe ist die konfigurierte Windows-EFI-Kennung erforderlich. |

Im VM-Test erreichte dasselbe als virtuelle Festplatte eingebundene Abbild bei zwei Starts den EFI-Testloader. Eine Datei auf C ist kein eigenständiges UEFI-Startziel. Für den lokalen Einmalstart braucht Studio eine eigene 512-MiB-FAT32-Partition hinter Windows. Sie kann im **bereits unzugeordneten** Bereich angelegt werden. Freie Bytes innerhalb von C zählen dafür nicht. Studio verkleinert C nicht und ersetzt keine Microsoft-Startdatei. Das Setzen von BootNext erfordert einen erkannten Windows Boot Manager, deaktivierten Secure Boot und einen eindeutig unverschlüsselten Windows-Datenträger. Die Firmware muss den Start von einer FAT32-Datenpartition unterstützen.

## Linux-Wartung für 3 und 4

1. Lokale GPU, „Dieser PC“ und Windows als Startziel auswählen. Der Assistent erwartet ein separates GPT-Datenlaufwerk ab 16 GiB mit logischen 512-Byte-Sektoren, einer gesunden NTFS-Datenpartition mit Laufwerksbuchstaben und optional einer Microsoft-Reserve. exFAT, BitLocker, System- und unbekannte Mehrfachlayouts werden nicht verschoben. MiniTool-Aufträge vorher abschließen und den Laufwerkszustand neu prüfen.
2. Separates NTFS-Sicherungslaufwerk wählen. Der freie Platz muss die **gesamte Kapazität** des Ziels zuzüglich 0,2 Prozent und 256 MiB übersteigen. Auch das Sicherungslaufwerk braucht eine geeignete GPT- und NTFS-Struktur. Die Sicherung enthält private Daten einschließlich ungenutzter Sektoren und ist unverschlüsselt.
3. Für die drei neuen Partitionen zusammen 8 bis 128 GiB wählen. Der Plan nutzt vorhandene Lücken und verkleinert nur, soweit nötig. 3 und 4 öffnen direkt die Verschiebung unter Linux. Die VHD-Probe bleibt separat unter „Lokal“ erreichbar.
4. **Vorschau und Datei …** speichert nach Bestätigung LINUX.EFI und Job.json im örtlichen Wartungsordner. Es wird kein Start gesetzt. **Einmalstart prüfen …** erstellt nach Bestätigung ein frisches, an beide Datenträger gebundenes Abbild und stellt es auf NVONCE bereit. Der Start erfolgt erst beim nächsten manuellen Neustart. Studio ändert die normale UEFI-Reihenfolge nicht.
5. Linux läuft im Arbeitsspeicher. Laufwerkskennungen, GPT, Sektoren, NTFS und die geplante Größe werden geprüft. Erst der angezeigte Bestätigungscode gibt die Sicherung und anschließend die Migration frei. Netzteil anschließen und beide Laufwerke angeschlossen lassen. Der Vorgang kann Stunden dauern. Die Wartungsumgebung startet nach Abschluss oder Fehler automatisch neu. Die ursprüngliche Startreihenfolge gilt wieder. Weitere startfähige USB-Geräte können diese Reihenfolge beeinflussen.
6. Die Wartung liest das vollständige komprimierte Backup zurück. Danach verkleinert sie bei Bedarf NTFS, verschiebt die Blöcke von hinten nach vorne, vergleicht die Prüfsummen und erstellt die GPT. P1 enthält Ventoy-Menü und SSDiag, P2 VTOYEFI und P3 NVUNLOCK mit rc7, Profil und GPU-Dateien. Es folgen gegebenenfalls die Microsoft-Reserve und die erhaltene NTFS-Partition. Dieser Weg erstellt das Kernsystem. ISOs, WinPE, BIOS-Dateien und zusätzliche Programmpakete sind darin nicht enthalten.
7. Auf dem Sicherungslaufwerk die Datei NV-*.img.state kontrollieren. Nur **NV-MIGRATION-OK** kennzeichnet die abgeschlossene Prüfung. Eine von NTFS angeforderte Windows-Dateisystemprüfung durchlaufen lassen. Dateien und Start separat prüfen. Für die neue SSD oder den Stick im UEFI-Startmenü das Gerät auswählen. Die Wirkung der GPU-Einstellungen anschließend in SSDiag kontrollieren.

## Rücknahme und Fehler

**Vor dem Start** über Option 5 den eigenen Einmalstart zurücknehmen. Der temporäre Eintrag kann dort auch nach einem Start bereinigt werden. NVONCE bleibt bestehen. Details zur [Rücknahme und zu möglichen Firmwareproblemen](STUDIO-0783.md).

**Bei einem Abbruch nach Schreibbeginn** den Datenträger nicht initialisieren, formatieren oder erneut bearbeiten. Die Rücknahme von BootNext stellt keine Datenpartition wieder her. NV-*.img.gz enthält den ursprünglichen kompletten Datenträger mit beiden GPT-Kopien. Die gleichnamige .sha256-Datei prüft das komprimierte Archiv. Vor einer Wiederherstellung erst die Prüfsumme kontrollieren und die Sicherung auf einem anderen Datenträger mit ausreichend Platz als neue RAW-Datei entpacken. Das Original getrennt lassen und die Kopie zunächst in einer VM nur lesend prüfen. Original und Kopie haben dieselbe GUID. Keine automatische Rückschreibung auf physische Geräte.

## Herkunft und Grenzen

MiniTool beschreibt [vorgemerkte Operationen](https://www.partitionwizard.com/help/apply-changes.html). Ein [natives Windows-Programm im Session Manager](https://learn.microsoft.com/en-gb/sysinternals/resources/inside-native-applications) läuft bereits nach dem Laden des Windows-Kernels. Studio prüft die Startwarteschlange lesend auf MiniTool-Hinweise. Studio übernimmt keine MiniTool-Dateien.

Das unverschlüsselte, lokal erzeugte [Unified Kernel Image](https://uapi-group.org/specifications/specs/unified_kernel_image/) enthält Linux, die Werkzeuge und den Auftrag. [GParted](https://gparted.org/features.php) unterstützt NTFS über ntfs-3g. Studio benutzt [ntfsresize](https://manpages.debian.org/bookworm/ntfs-3g/ntfsresize.8.en.html) mit Probelauf, eine eigene Blockverschiebung und getrennte Prüfungen. Das Hilfssystem enthält keine GParted-Oberfläche.

Für Entwickler erzeugt maintenance/build.sh unter Ubuntu 24.04 mit einem absoluten temporären Arbeitsverzeichnis und passender Kernelversion das lokale build/Maintenance.zip. Der getestete Build nutzt 6.8.0-163-generic. Der Hash in maintenance_uki.py muss nach einem kontrollierten Neubau und Wiederholung der VM-Prüfungen zum Artefakt passen. Die gepackten Komponenten haben eigene Lizenzen. Vor öffentlicher Weitergabe des Linux-Pakets die passenden Quelltexte, Lizenztexte und Weitergabebedingungen für alle Drittkomponenten bereitstellen bzw. prüfen. Das Paket ist separat vom Studio-Quellcode.
