# Studio 0.78.6 · Dauerstart vor Windows

Unter **Installation wählen → 6 Dauerstart** stehen zwei Varianten zur Auswahl. Für ein einzelnes Profil empfiehlt Studio **Direkt von FAT32**. Option 5 bleibt für den einmaligen Start reserviert.

| | Direkt von FAT32 | Virtuelles Laufwerk auf C |
| --- | --- | --- |
| Eigene FAT32-Partition | rc7 unter EFI/NVUNLOCK/BOOTX64.EFI, tx.ini und GPU-Dateien im Stammverzeichnis | Kleiner Starter, NTFS-Lesetreiber und IMAGE.DAT unter EFI/NVSTUDIO |
| Datei auf C | Keine erforderlich | C:\NVUNLOCK.IMG enthält das Profil mit rc7, tx.ini und GPU-Dateien |
| Ablauf | UEFI → rc7 → Windows-Startpfad | UEFI → Starter → geprüftes Abbild im RAM → rc7 → Windows-Startpfad |
| Vorteile | Weniger Abhängigkeiten, kein Abbild im RAM | Das Profil liegt gebündelt auf C und braucht wenig Platz auf der Startpartition |
| Grenzen | Alle Profildateien müssen auf FAT32 passen | NTFS muss vor Windows lesbar sein. Ein neues Abbild benötigt die dazugehörige IMAGE.DAT. Änderungen im RAM gehen beim Ausschalten verloren. |

Beide Varianten verwenden in der VM einen eigenen Eintrag in der dauerhaften UEFI-Startreihenfolge. rc7 liest tx.ini und startet im selben Bootvorgang den Loader auf der dort festgelegten Windows-EFI. Die Windows-EFI bleibt getrennt. Die IMG-Datei allein stellt keinen UEFI-Starteintrag bereit.

## VM-Test starten

VirtualBoot.zip gehört neben die Studio-EXE. Unter **VM-Test starten** die lokale QEMU-x86_64-Datei bestätigen. Beide Varianten verwenden 768 MiB Gast-RAM. Für den direkten Weg sind 200 MiB temporärer Speicher vorgesehen, für das Abbild 400 MiB.

Studio startet zweimal mit demselben virtuellen UEFI-Speicher. Nur der NVUNLOCK-Eintrag ist für den Test in der Bootreihenfolge hinterlegt. Ein unabhängiger Windows-Start würde das Ergebnis verfälschen. Studio prüft den gewählten Weg, rc7, tx.ini, die Zielpartition, die Übergabe und das Signal eines EFI-Testprogramms am Windows-Pfad. Es vergleicht nach jedem Start die GPT und die Prüfsumme der gesamten Windows-Test-EFI. Die Ergebnisse stehen unter %LOCALAPPDATA%\NVUNLOCKwVENTOY\Maintenance in VM-Test-FAT32.json und VM-Test.json.

Die VM verwendet ein festes Testprofil ohne GPU-Durchreichung. Der Test belegt die Übergabe an das EFI-Testprogramm. Er prüft weder ein installiertes Windows noch die GPU-Wirkung eines eigenen Profils.

## Startpaket exportieren

Der Export erstellt einen neuen lokalen Ordner mit Startvolume und Package.json. Beim direkten Weg enthält Package.json die SHA-256-Werte der einzelnen Dateien. Beim virtuellen Laufwerk kommt NVUNLOCK.IMG dazu. Details zum [Abbild und dessen Prüfung](STUDIO-0785.md) gelten weiterhin.

Option 6 partitioniert den PC nicht und schreibt weder in dessen Firmware noch in die Windows-EFI. Es gibt daher auf dem PC keine Aktivierung zurückzunehmen. Die Eignung der realen Firmware, Secure Boot und Datenträgerverschlüsselung bleiben für einen späteren Hardwaretest zu prüfen. Insbesondere setzt die Abbildvariante voraus, dass der Starter die IMG-Datei bereits vor dem Start von Windows lesen kann.
