# NVUNLOCKwVENTOY Studio 0.78.2

Diese experimentelle Version richtet den Windows-Start mit einem einzigen NVUNLOCK-Durchlauf ein. Der bestehende Windows Boot Manager bleibt der Rückweg. Die Anwendung fordert keinen automatischen Neustart an.

## Der erste Start

1. Im Windows-Paket **NVUNLOCKwVENTOY.exe → Portabel starten** wählen. Die Installation ins Benutzerkonto ist freiwillig. Python ist in den Windows-EXE-Dateien enthalten.
2. Im ersten Schritt den Ziel-PC und die GPU prüfen. Bei einem anderen PC die konkrete PCI-Gerätekennung und, soweit bekannt, die Board-ID verwenden.
3. In der Kopfzeile **Diagnose** öffnen. Bei fehlender lokaler Datei kann **SSDiag laden** die geprüfte Version 0.9.14 herunterladen. SSDiag benötigt für die GPU-Messung Administratorrechte und lädt kurzzeitig einen Treiber. Studio startet die vorhandene geprüfte Datei beim nächsten Programmstart automatisch. Die Routine setzt keine GPU-Registerwerte. Bei einem Fehler bleiben die verfügbaren Inventardaten erhalten.
4. Im ersten Schritt das Ziel und den Schreibmodus auswählen. Für bestehende NVUNLOCK-Sticks ist **Dateien aktualisieren** vorgesehen. Bei der Zielauswahl werden noch keine Bootdateien geschrieben.
5. In **Mods → Reihenfolge und Mod-Dateien** die Einzelwerte, Programme und Konflikte prüfen. Die Vorschau im letzten Schritt zeigt die geplanten Aktionen.

## Startkette

| Ziel | Ablauf |
| --- | --- |
| Windows mit Mods | UEFI → Ventoy auf P2 → NVUNLOCK auf P3 → Windows Boot Manager |
| Windows ohne Mods | UEFI → Ventoy → Windows Boot Manager |
| ISO oder VHD | Ventoy-Menü ohne NVUNLOCK |
| Direktstart auf geeigneter interner FAT32-Datenpartition | UEFI → NVUNLOCK → Windows Boot Manager |

Der direkte Windows-Eintrag überspringt den EFI-Loader. Bereits installierte Registry-Werte, Dienste und Treiber bleiben wirksam. Bei mehreren installierten Betriebssystemen muss der tatsächlich gestartete Windows Boot Manager geprüft werden.

P1 enthält das Profil, die Pakete und das Ventoy-Menü. Für Windows mit Mods adressiert der Menüeintrag **($vtoydev,3)/EFI/NVUNLOCK/BOOTX64.EFI** auf demselben Datenträger. Die aktive tx.ini liegt im Stamm von P3. Sie verweist auf **\EFI\Microsoft\Boot\bootmgfw.efi**. Die Variable vtoydev stammt aus dem [Ventoy-Menüplugin](https://www.ventoy.net/en/plugin_grubmenu.html).

Bei der Umstellung eines bekannten alten Layouts sichert Studio geänderte Dateien in **Backup/Profile-…** auf P1. Die alte Startdatei unter EFI/BOOT auf P3 wird erst nach dem Übertragen des neuen Loaders aus dem frühen Startpfad entfernt. Ältere Dateien auf P1 können als inaktive Kopien zurückbleiben. Ein alter Firmware-Eintrag, der direkt den frühen Loader auf P3 auswählt, kann anschließend ins Leere zeigen. Zum Testen im einmaligen UEFI-Menü die **Ventoy-Startpartition** wählen. Ein direktes Windows-Startziel verfügbar halten.

## Datenträger und Datenerhalt

| Auswahl | Wirkung | Grenze |
| --- | --- | --- |
| Dateien aktualisieren | Prüft vorhandene P1, P2 und P3. Ersetzt verwaltete Dateien mit Rücklesekontrolle. | Keine Partitionierung. Änderungen an Startdateien sind möglich. |
| Daten behalten (langsam) | Prüft eine einfache GPT-Datenpartition. Wenn nötig verkleinert Windows NTFS am Ende. Ventoy verwendet den freien Bereich für P2. Anschließend entsteht P3. | Experimentell. Keine automatische Umschaltung auf Löschen. |
| Alle Partitionen löschen | Erstellt das USB-Layout neu, optional mit einer vierten NTFS-Partition DATA. | Alle bisherigen Partitionen gehen verloren. Bei gekoppelter Vollkontrolle ist der USB-Löschbefehl ohne erneute GUI-Rückfrage möglich. |
| Lokal → separate SSD | Das vollständige Layout setzt eine leere separate SSD oder eine für den Erhaltungsversuch geeignete P1 voraus. Vorhandene komplette Layouts können aktualisiert werden. | Keine Freigabe zum Löschen vorhandener interner Partitionen. Die lokale Auswahl trennt die gekoppelte USB-Steuerung. |
| Lokal → Windows-SSD | Zeigt Partitionen, zusammenhängende freie Bereiche und die Windows-Grenze für eine mögliche Verkleinerung. | Ausschließlich Planung. Die Entscheidung über die Windows-SSD bleibt offen. |

**Vor jedem Partitionierungsvorgang ein vollständiges, geprüftes Backup auf einem anderen Datenträger anlegen.** Eigene Dateisicherungen auf dem Ziel helfen bei einem Defekt oder einer unterbrochenen Partitionierung nicht. Ein SHA-256-Vergleich erkennt veränderte Daten, kann verlorene Dateien aber nicht wiederherstellen.

Der Datenerhalt unterstützt gesunde GPT-Datenträger ab 16 GiB mit logischen 512-Byte-Sektoren und genau einer einfachen Datenpartition ab 1 MiB. Windows kann [NTFS am Ende verkleinern](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/shrink). Für exFAT muss bereits ausreichend unzugeordneter Platz folgen. Es werden 546 MiB für VTOYEFI, NVUNLOCK und Ausrichtung eingeplant. Ein Anfangsversatz ist unnötig.

Der [experimentelle Ventoy-Modus](https://www.ventoy.net/en/doc_non_destructive.html) verändert den Bootbereich und die Partitionstabelle. Studio prüft den Datenträger und die Partition vor dem Eingriff erneut. Gewöhnliche Dateien werden vor und nach der Einrichtung mit SHA-256 verglichen. System Volume Information und Papierkorb sind ausgenommen. Eigene Links, reservierte Projektpfade, nicht unterstützte Layouts oder unzureichender Platz stoppen den Versuch. Anwendungen schließen, andere Schreibzugriffe vermeiden und den Vorgang bis zum Ende laufen lassen. Bei einem Fehler **nicht blind wiederholen**. Zuerst Layout und Dateien prüfen.

**Paragon** kann ausschließlich bei der Partitionierung auf ausdrücklichen Wunsch pausiert werden. Vorher alle Arbeiten an Linux-Laufwerken beenden. Die Option betrifft die erkannte App in der laufenden Sitzung und ParagonLinuxFSMounter. Studio versucht, den ursprünglichen Zustand auch bei einem abgefangenen Fehler wiederherzustellen. Bei Stromverlust, Prozessabbruch oder einem weiterhin aktiven Dateisystemtreiber ist das nicht garantiert. Die Option ändert keine Startart.

## Welche lokale Variante passt?

| Variante | Vorteil | Voraussetzungen und Risiken |
| --- | --- | --- |
| Eine eigene zweite SSD mit Ventoy | Entspricht dem Stick mit Menü, ISO-Auswahl und optionaler Rettung | Die SSD muss separat bootbar sein. Für eine Ersteinrichtung muss sie leer oder für den Erhaltungsversuch geeignet sein. |
| FAT32-Direktstart | Kleiner Platzbedarf, nur der GPU-Loader vor Windows | Separate GPT-SSD mit leerer FAT32-Datenpartition oder einem freien Bereich am Ende. Dort kann Studio 512 MiB neu anlegen. Einige Firmware-Versionen zeigen Datenpartitionen nicht an. |
| Freie Lücke auf der Windows-SSD | Vorhandenen Platz könnte ein eigenes Layout nutzen | [Ventoy benötigt P1 und P2](https://www.ventoy.net/en/doc_disk_layout_gpt.html). Eine Lücke hinter Windows gibt diese Nummern nicht frei. Weitere Planung erforderlich. |
| C: um 32 GiB verkleinern | Könnte Platz für Daten und einen separaten Direktstarter schaffen | Windows kann die verfügbare Größe begrenzen. Die EFI-Partition würde an ihrer Position bleiben. Bootfähigkeit, Wiederherstellung und Verschlüsselung müssten zusätzlich geprüft werden. Hier ausschließlich eine Berechnung. |
| Eigenes UEFI-Menü und Datenpartition | Könnte Windows mit und ohne Loader anbieten | Erfordert einen separat getesteten Bootmanager und eine eigene Lösung für ISOs. Diese Variante ist offen. |
| Image auf C: wie bei Android-Installern | Wenige Änderungen am Partitionslayout | Der [rc7-Loader](https://github.com/physicsdolphin/nv-uefi-unlocker/releases/tag/v2.3.0-rc7) erwartet seine Dateien im Wurzelverzeichnis eines lesbaren Volumes. Eine Image-Datei auf NTFS allein genügt nicht. |
| Vorhandene Windows-EFI oder BCD verändern | Könnte einen dauerhaften Menüpunkt bereitstellen | Die Start- und Wiederherstellungskette wäre unmittelbar betroffen. Studio lässt Windows-EFI, BCD und NVRAM unverändert. |

## Mod-Reihenfolge und Programme

**Nur ergänzen** übernimmt pro Ziel den ersten ausgewählten Wert. Spätere Mods dürfen fehlende Dateien und Werte ergänzen. **Nacheinander anwenden** erhält auch überlappende Registry-Schritte. Bei identischen Konfigurationspfaden bestimmt die letzte ausgewählte Datei den Inhalt. Sie kann die Wirkung einer vorherigen Datei aufheben. Die Vorschau nennt die Konflikte. Inkompatible Hardware wird weiterhin ausgeschlossen.

Die Einzelwahl für Windows bezieht sich auf konkrete Registry-Werte. Die Performance-Einträge decken die gemeinsam genutzten Schritte ab. Importierte Textdateien werden als ganze Dateien zusammengeführt und unter **GPU-Tools/ModConfig** zur manuellen Übernahme abgelegt. Der Profil-Export enthält diese Texte. Keine Schlüssel, Zugangsdaten oder privaten Konfigurationen importieren. Ausführbare Mods werden nicht automatisch kombiniert.

**Target-PC.txt** enthält die konkreten Befehle. Die Paketoptionen unterscheiden Dateien auf dem Stick, überprüfte lokale Kopien und ein erkanntes Windows-Setup mit zusätzlicher Bestätigung. Windows-Registry und Skripte werden durch die USB-Erstellung nicht lokal angewendet. **Werkzeuge → Dieser PC · Registry** öffnet die gesonderte lokale Auswahl. Bei einem fremden Ziel werden dessen Werte nicht als lokale Voreinstellung verwendet.

## Messungen, PC-Wechsel und KI

**Diagnose und Verlauf** unterscheidet eine Beobachtung, eine vorbereitete Konfiguration und einen bestätigten Start. Der Prüfstatus stammt aus dem SSDiag-Verdikt. Die Loader-Version stammt aus einem Datei-Hash oder dem vergangenen Startprotokoll. Eine Datei auf einem eingesteckten Stick beweist keinen Start mit diesem Stick.

Nach einem späteren Neustart die Messung wiederholen und nur die tatsächlich benutzte Konfiguration bestätigen. Die Auswertung zählt Windows-Starts, keine wiederholten App-Aufrufe. Sie trennt Gerätekennung, Subsystem, PCI-Adresse, Treiber, VBIOS, PC und Konfigurationshash. Der direkte Vergleich setzt eine eindeutig zuordenbare NVIDIA-GPU voraus. Ein UNLOCKED-Ergebnis belegt keine Leistungsmessung.

Das lokale Archiv liegt unter **%LOCALAPPDATA%\NVUNLOCKwVENTOY\Private\diagnostics.sqlite3**. Es speichert bis zu 2.000 Messungen mit pseudonymer PC-ID, Geräteangaben, Windows-Startkennung, ausgewählten tx.ini-Werten und Konfigurationshash. Ein Export enthält bis zu 500 eigene Messungen. Auf einem anderen PC die JSON-Datei importieren. Die Angaben bleiben als importiert gekennzeichnet und werden nicht automatisch ausgeführt. Vor der Weitergabe den Inhalt prüfen.

Über CLI und MCP stehen **diagnostic-history** und **diagnostic-compare** beziehungsweise **diagnostic_history** und **diagnostic_compare** zur Verfügung. Ein MCP-Client mit Zugriff kann diese Daten lesen. Die Diagnose sendet selbst keine Messungen an ein Sprachmodell.

## Was getestet wurde

- Kopien von zwei vorhandenen rc7-Konfigurationen mit RTX 4060 Laptop und RTX 2080 Max-Q. Menü, Windows-Ziel, Sicherung, Leseprüfung und wiederholte Anwendung wurden kontrolliert. Das Rettungsabbild wurde im Test durch eine inaktive Platzhalterdatei ersetzt.
- Ventoy 1.1.19 in einer QEMU-UEFI-Maschine. Ein EFI-Testprogramm auf P3 meldete den erfolgreichen Aufruf. Die optionalen PCI- und Grafiklisten verwenden die Textkonsole ohne Seitenpause, weil das grafische Terminal im Test hängen blieb. Die echte GPU, das Windows-Ziel und eine WinPE-Wiederherstellung waren kein Bestandteil dieses Tests.
- Online-Verkleinerung einer temporären virtuellen NTFS-Platte unter Windows. Startoffset, Partitions-ID und SHA-256 der Testdatei blieben erhalten. Keine reale Partitionierung oder Paragon-Unterbrechung.
- Gefährliche Aktionen wie BIOS-Flash, Registry-Import und die Änderung der Windows-Startumgebung wurden auf den Laptops nicht ausgeführt.
