# Studio 0.78.3 · Einmalstart und SSD-Probe

Experimentelle Windows-Vorschau. Vor Eingriffen in Partitionen oder Firmware eine vollständige Sicherung außerhalb des PCs, einen geprüften Windows-Rettungsweg und gegebenenfalls den BitLocker-Wiederherstellungsschlüssel bereithalten.

## Welches Programm startet wann?

| Auswahl | Reihenfolge |
| --- | --- |
| Ventoy → Windows mit Mods | Ventoy → NVUNLOCK → Windows Boot Manager → Windows |
| Lokal → Einmalstart | UEFI BootNext → NVUNLOCK → Windows Boot Manager → Windows |
| Windows direkt | Windows Boot Manager → Windows |

Der Einmalstart übergibt im selben Startvorgang an **\EFI\Microsoft\Boot\bootmgfw.efi** auf der erkannten Windows-EFI. Studio trägt Pfad und GPT-Partitionskennung in die tx.ini der neuen Partition ein. Die vorhandene BCD bestimmt das zu ladende Windows. Bei einem gewöhnlichen Windows-Start lädt der Bootmanager anschließend winload.efi. Studio kopiert keine Windows-Dateien, ersetzt keinen Bootmanager und steuert winload.efi nicht selbst an. [Microsoft beschreibt die UEFI-Ziele](https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/bcd-system-store-settings-for-uefi?view=windows-11) und die [Windows-Startphasen](https://learn.microsoft.com/en-us/windows/client-management/advanced-troubleshooting-boot-problems).

**Ein einmaliger Startversuch ist keine Garantie für die GPU-Wirkung.** Die Übergabe löst keinen geplanten zweiten PC-Neustart aus. Die Hardware kann dennoch zurückgesetzt oder stromlos geschaltet werden. Für eine Auswertung Startprotokoll und Windows-Messung vergleichen. Ein einzelnes UNLOCKED bestätigt nicht sämtliche Mod-Optionen, die gewählte Konfiguration oder den Startweg. [Hinweise des rc7-Projekts zur Messung](https://github.com/physicsdolphin/nv-uefi-unlocker/releases/tag/v2.3.0-rc7).

## Einen Start vormerken

1. Studio als Administrator öffnen. Im ersten Schritt diesen PC, die lokale NVIDIA-GPU, Windows und **Lokal → Einmalstart · NVUNLOCK → Windows · ohne USB** wählen.
2. Die Einstellungen des rc7-Profils prüfen. Über **Einmalstart …** oder im letzten Schritt **Einmalstart prüfen …** die Vorschau öffnen. Bei fehlender Voraussetzung stoppt Studio. Ein USB-Profil, WinPE und lokale Mod-Skripte werden über diese Funktion nicht installiert.
3. Die Zielnummer kontrollieren. Erst nach der Texteingabe **EINMAL** gefolgt von Leerzeichen und Datenträgernummer darf Studio die neue Partition anlegen oder seine vorhandene NVONCE-Installation aktualisieren und den Auftrag vormerken. Keine automatische Freigabe über MCP.
4. Beim nächsten manuell ausgelösten Neustart versucht die Firmware einmal den zusätzlichen Loader. Studio löst keinen Neustart aus. Bei späteren Starts gilt die bisherige Bootreihenfolge. Ein weiterer eingesteckter Stick kann dabei vor Windows stehen.
5. Nach der Anmeldung **Lokal → Einmalstart** erneut auswählen und unter **Diagnose** neu messen. Nur bei sicherer Zuordnung den Start bestätigen. Bei fehlendem SSDiag die geprüfte Version über den Diagnosedialog laden.

### Voraussetzungen und Grenzen

Eine geeignete lokale GPT-System-SSD mit lesbarer Windows-EFI und mindestens 512 MiB zusammenhängendem, bereits unzugeordnetem Platz hinter dem Windows-Volume oder einer vorhandenen verwalteten NVONCE-Partition. Die Vorschau erwartet Secure Boot und Laufwerksverschlüsselung als inaktiv und ändert beides nicht. Bei unbekanntem Zustand bleibt der Start gesperrt. Firmwareänderungen können [BitLocker-Wiederherstellung](https://learn.microsoft.com/en-us/windows/security/operating-system-security/data-protection/bitlocker/recovery-overview) auslösen.

Die neue Partition ist eine 512-MiB-FAT32-Datenpartition mit eigenem Laufwerksbuchstaben. Sie erhält **EFI/NVUNLOCK/BOOTX64.EFI**, die tx.ini und GPU-Dateien. Sie wird weder zur Windows-ESP noch zum allgemeinen EFI-Fallback. Nicht jede Firmware akzeptiert einen solchen Startpfad. Die Verkleinerung von C ist ausgeschlossen. Eine neue Partition ändert die GPT. Ein Fehler nach deren Erstellung kann eine unvollständige Partition hinterlassen. Studio löscht vorhandene Partitionen nicht automatisch.

### Rücknahme und Updates

Über **Lokal → Einmalstart → Rücknahme prüfen** kann Studio den unveränderten eigenen Auftrag vor dem Neustart zurücknehmen. Danach kann der temporäre Firmware-Eintrag dort bereinigt werden. Studio speichert einen lokalen Beleg in **%LOCALAPPDATA%\NVUNLOCKwVENTOY\Private\next-start.json**. Der Beleg wird für die Rücknahme benötigt. Wenn die Firmware einen anderen Eintrag vorgemerkt hat, bleibt er geschützt. Die NVONCE-Partition und Dateien bleiben für weitere Versuche bestehen. Ein verbrauchter Auftrag beweist keinen erfolgreichen Start.

Bei Problemen über das einmalige Firmware-Menü direkt **Windows Boot Manager** wählen. Falls Windows nicht startet, die [Windows-Wiederherstellungsumgebung](https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/windows-re-troubleshooting-features?view=windows-11) mit Starthilfe verwenden. Eine hängende Firmware kann einen manuellen Neustart erforderlich machen.

[BootNext](https://uefi.org/specs/UEFI/2.11/03_Boot_Manager.html) ist eine einmalige Auswahl. Studio ändert BootOrder nicht. Die Firmware kann Aufträge verwerfen. Windows-Upgrades können die Reihenfolge ändern. [BCDBoot /p](https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/bcdboot-command-line-options-techref-di?view=windows-11) wirkt beim jeweiligen Werkzeugaufruf. Es gibt keine dauerhafte Update-Garantie. **Windows-SSD · Optionen vergleichen** zeigt Firmware-Einträge und erlaubt eine lokale Textreferenz. Sie ist keine EFI-Sicherung.

## Zweite SSD · Platz am Anfang

**Lokal → Vorne einrichten** zeigt einen Plan für eine separate, geeignete GPT-SSD mit genau einer NTFS-Datenpartition und optionaler Microsoft-Reserve. Die gewünschte Gesamtgröße beträgt 8 bis 128 GiB, voreingestellt sind 32 GiB. Die Reihenfolge ist P1 Ventoy, P2 VTOYEFI, P3 NVUNLOCK, gegebenenfalls Microsoft-Reserve und danach die vorhandene NTFS-Partition. Freie Sektoren am Ende reduzieren die nötige Verkleinerung.

**Diese Verschiebung ist nur für eine Arbeitskopie im festen VHD-Format verfügbar.** Studio benötigt ein bereits vorhandenes, vollständiges, ausgehängtes Abbild mit passenden GPT-Kennungen. Für die zweite Datei wird Platz in Größe des gesamten Datenträgers plus Reserve benötigt. Dynamische VHDs, VHDX, gesperrte Volumes und exFAT-Verkleinerung sind ausgeschlossen. Das Ergebnis enthält wieder die ursprünglichen GPT-Kennungen. Die fertige Kopie nicht parallel zum Original einbinden. Sie ist kein geprüfter Ersatz für eine unabhängige Sicherung. Es wird kein physisches Laufwerk mit dem Abbild überschrieben.

Der bisherige Modus **P1 mitbenutzen · hinten ergänzen** hat eine andere Wirkung und kann nach Bestätigung eine echte SSD verändern. Er verschiebt keine Partition nach hinten. Windows [verkleinert am Ende](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/shrink). [Ventoy reserviert die ersten beiden Partitionen](https://www.ventoy.net/en/doc_disk_layout_gpt.html). Eine Wartungsumgebung wie bei [MiniTool](https://www.partitionwizard.com/help/apply-changes.html) müsste die eigentliche Verschiebung vor Windows ausführen. Der einmalige NVUNLOCK-Start führt keine Partitionsarbeiten aus.

## Testgrenzen

Eine virtuelle UEFI-Maschine mit zwei EFI-Testdateien erreichte beim ersten Start das Einmalprogramm und im selben Start das Windows-Testziel. Beim zweiten Start lief ausschließlich das Windows-Testziel. Der Test prüft die BootNext-Auswahl, den Pfad und die Übergabe. Es lief weder echtes NVUNLOCK noch ein echtes Windows in dieser Maschine.

Bei einer 16,25-GiB-Windows-Test-VHD wurde die Datenpartition in einer Kopie um 8 GiB verkleinert und nach hinten verschoben. GPT-Kennungen und SHA-256 der Testdatei blieben nach dem erneuten schreibgeschützten Einbinden erhalten. Die Probe verwendete einen EFI-Platzhalter. Eine reale Firmware-Vormerkung, eine Partitionierung echter SSDs und die Auswirkung auf die GPU stehen als Hardwaretests aus.
