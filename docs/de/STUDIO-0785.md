# Studio 0.78.5 · Virtuelles Laufwerk vor Windows

**In QEMU mit UEFI und rc7 getestet.** Studio erzeugt ein Startpaket und bietet einen wiederholbaren VM-Test. Diese Version aktiviert Option 6 ausschließlich in der Testumgebung. Die anderen fünf Wege sind in der [Übersicht](STUDIO-0784.md) beschrieben.

## So funktioniert der Start

Die Test-VM hat **eine** virtuelle GPT-Platte. Auf ihr liegen die Windows-Test-EFI, ein NTFS-Volume mit der Datei NVUNLOCK.IMG und ein eigener FAT32-Startbereich. QEMU sieht nur die äußere Platte. Die IMG-Datei wird bei jedem Start im Gast geöffnet.

1. Die virtuelle Firmware startet den eigenen FAT32-Starter. Die Reihenfolge ist in einer privaten OVMF-Datei gespeichert und bleibt für beide Durchläufe erhalten. Es gibt keine BootNext-Vormerkung.
2. Der Starter identifiziert das NTFS-Volume anhand seiner GPT-Partitionskennung. Er nutzt einen vorhandenen Dateisystemdienst oder den mitgelieferten, nur lesenden [EfiFs-NTFS-Treiber](https://github.com/pbatard/EfiFs/tree/v1.13).
3. Er liest die Datei aus dem Stammverzeichnis, kontrolliert Größe und SHA-256 und meldet die geprüfte Kopie über das [UEFI RAM Disk Protocol](https://uefi.org/sites/default/files/resources/UEFI_Spec_2_10_Aug29.pdf#page=620) an. Das Betriebssystem ist zu diesem Zeitpunkt noch nicht gestartet.
4. Aus dem enthaltenen FAT32-Volume startet rc7. Es liest tx.ini und sucht den Windows-Startpfad auf der festgelegten EFI-Partition. Die Übergabe geschieht während desselben Starts.
5. Das originale Windows-System wird in der VM durch ein kleines EFI-Testprogramm am Windows-Pfad ersetzt. Dieses gibt nur ein Erkennungssignal aus. Es belegt die Übergabe. Windows selbst, die GPU-Wirkung und das Anmelden sind damit nicht getestet.

Bei fehlendem oder beschädigtem Abbild kehrt der Starter zur Firmware zurück. Die getrennte Fehlerprobe hatte den Windows-Testeintrag an zweiter Stelle und erreichte ihn in beiden Fällen. Ob eine reale Firmware beim nächsten Eintrag fortsetzt, hängt von ihrer Implementierung ab. Der mitgelieferte Test mit rc7 lässt den separaten Windows-Eintrag in der Startreihenfolge absichtlich weg. Ein Rückfall kann daher nicht als erfolgreiche rc7-Übergabe gezählt werden.

## In Studio wiederholen

**Installation wählen → 6 Virtuelles Laufwerk → VM-Test starten**. VirtualBoot.zip neben der EXE lassen. QEMU x86_64 muss lokal verfügbar sein. Studio zeigt vor der Ausführung die ausgewählte Programmdatei. Der Test verwendet Softwareemulation, keine Netzwerkadapter, keine echten Datenträger und keine GPU-Durchreichung. Er benötigt etwa 400 MiB temporären Speicher und 768 MiB Gast-RAM.

Bei beiden Starts müssen die Prüfsumme des Abbilds, das Einlesen von tx.ini durch rc7, die erwartete EFI-Kennung, die Übergabe und das Signal des Testprogramms stimmen. Studio vergleicht die Partitionstabelle und die SHA-256-Prüfsumme der gesamten Windows-Test-EFI vor und nach jedem Start. Der Bericht liegt unter %LOCALAPPDATA%\NVUNLOCKwVENTOY\Maintenance\VM-Test.json. Die Testplatte wird danach entfernt.

## Startpaket für das gewählte Profil

**Startpaket exportieren** schreibt ausschließlich in einen neuen Ordner unter %LOCALAPPDATA%\NVUNLOCKwVENTOY\Maintenance. Dieser Vorgang ist unabhängig vom VM-Test. Er benötigt die lokale unterstützte GPU, eine eindeutige Windows- und EFI-Partitionskennung und die geprüften rc7-Ressourcen.

| Datei | Inhalt |
| --- | --- |
| NVUNLOCK.IMG | Virtuelle GPT-Platte mit FAT32, rc7, tx.ini und GPU-Dateien. Je nach Profil 66, 130, 258 oder 514 MiB. |
| Startvolume/EFI/NVSTUDIO/BRIDGE.EFI | Separates UEFI-Startprogramm für x86_64. |
| Startvolume/EFI/NVSTUDIO/NTFS.EFI | Nur lesender NTFS-Treiber. |
| Startvolume/EFI/NVSTUDIO/IMAGE.DAT | Partitionskennungen, Größe und SHA-256 des IMG-Abbilds. |
| Package.json | Zielkennungen, Version, Prüfsumme und erkannte Systemeinstellungen. |

Im vorgesehenen Layout liegt das IMG im Stammverzeichnis der Windows-Partition, üblicherweise C:\NVUNLOCK.IMG. Die Startdateien benötigen eine separate, von der Firmware lesbare FAT32-Partition. Der Export verschiebt keine Dateien in den Stammordner der laufenden Windows-Installation und legt keine Partition an. Er verändert weder Windows-EFI noch BCD oder Firmware.

## Grenzen und Wiederherstellung

Der Dauerstart benötigt eine passende UEFI-Startoption für den separaten Starter. Die [UEFI-Startverwaltung](https://uefi.org/specs/UEFI/2.10_A/03_Boot_Manager.html) ist unabhängig vom Dateibestand der Windows-EFI. Eine unveränderte Bootreihenfolge ist deshalb keine Voraussetzung für eine unveränderte Windows-EFI. Die Datei auf NTFS allein genügt nicht.

Die Test-Firmware bietet einen RAM-Disk-Dienst. Die Laptops wurden darauf nicht geprüft. Bei einer vor dem Start gesperrten BitLocker-Partition ist das IMG nicht lesbar. Die Testkomponenten sind nicht für Secure Boot signiert. Studio ändert keine Sicherheitseinstellungen. Keine Aussage über tatsächliche Notebook-Kompatibilität oder das Verhalten nach Firmware- und Windows-Updates.

Schreibzugriffe des Gastloaders auf die RAM-Kopie sind flüchtig. Prüfsummen erkennen Abweichungen, authentifizieren aber keinen Angreifer, der auch den Starter oder die Begleitdatei austauschen kann. Testpakete mit lokalen Kennungen und GPU-Dateien privat halten.

## Entwicklerhinweis

Das VM-Paket ist ein lokales Testartefakt. Lizenzhinweise liegen im ZIP. Vor öffentlicher Weitergabe insbesondere die Pflichten für rc7, EfiFs und die zugehörigen Quelltexte prüfen. Hinweise zum Bau stehen in virtual_boot/README.md.
