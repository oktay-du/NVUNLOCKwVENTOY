# USB-Konfiguration und GPU-Rettung

## Was beim Schreiben passiert

„Aktualisieren“ belässt die Partitionen auf dem Stick. „Alle Partitionen löschen“ löscht **alle Partitionen einschließlich DATA**. Vorher ein vollständiges Backup auf einem anderen Datenträger anlegen. Die automatische Teilsicherung umfasst nur bekannte BIOS-, Konfigurations- und EFI-Dateien auf P1 und bei vorhandenem System die tx.ini auf P3. Andere Dateien und P4 werden nicht gesichert.

1. Studio prüft Zielidentität, Größen, Pakete und die für die Erstellung nötigen Dateien. Bei aktivierter Rettung erstellt es vor dem Formatieren ein persönliches WinPE-Abbild. Dafür sind Windows-Administratorrechte und ADK mit WinPE erforderlich. Das Buildskript kann fehlende Microsoft-Komponenten herunterladen und installieren.
2. Ventoy legt P1 und P2 an. Das Programm prüft [das Ventoy-Ergebnis](https://www.ventoy.net/en/doc_windows_cli.html), Partitionsfolge, Buchstaben und Bezeichnungen vor dem nächsten Schritt. Danach entstehen P3 und gegebenenfalls P4. Kein automatischer erneuter Formatierungsversuch.
3. Das Programm liest den Loader auf P2 und die GPT-Kennung aus. Ventoy startet zuerst. Nur der Menüeintrag für Windows mit Mods lädt den EFI-Loader auf P3. Die aktive tx.ini auf P3 verweist auf Windows. Die beim lokalen Vorbereiten erzeugte Beispielkonfiguration wird verworfen.
4. Studio überträgt Pakete, Skripte, BIOS-Dateien und das Projekt. Das F6-Menü übernimmt die Startzeit und die Rettungstaste. Die Konfigurationsdateien werden ersetzt und erneut gelesen. Beim Schreibfehler versucht Studio, die vorige Konfiguration zurückzuschreiben, sofern derselbe Datenträger erreichbar bleibt. Die Formatierung und separat kopierte Dateien lassen sich dadurch nicht zurücknehmen.
5. Test-USB.ps1 liest den tatsächlichen Stick. Erst ein Hardwarestart mit aktuellem Protokoll zeigt, ob der gewünschte Bootpfad funktioniert.

„Windows-EFI + BCD sichern“ ist freiwillig. Die Funktion liest den Windows-Bootmanager, verfügbare zusätzliche Startdateien und einen BCD-Export. Sie legt eine Kopie im lokalen Backup und unter Backup/Windows-EFI auf dem Stick ab. Das ist eine Teilsicherung. Sie ersetzt weder einen Wiederherstellungsschlüssel noch ein komplettes Systemabbild. BCD-Daten vertraulich behandeln. Die interne EFI-Partition wird dabei nicht beschrieben.

## Standardwerkzeuge und eigene EXE

Die Standardwerkzeuge stammen von [TechPowerUp NVFlash](https://www.techpowerup.com/download/nvidia-nvflash/) und [TechPowerUp AMDVBFlash](https://www.techpowerup.com/download/ati-atiflash/). Die erwarteten ZIP-Dateien heißen nvflash_5.867.zip und amdvbflash_win_5.0.905.zip. Auf einem neuen Rechner die Originalarchive unter %LOCALAPPDATA%\NVUNLOCKwVENTOY\Private\FlashTools ablegen. Das Programm verifiziert Archiv und EXE mit SHA-256. Die Archive und ausführbaren Dateien sind vom Quellpaket ausgeschlossen.

Im BIOS-Fenster Hersteller und Hardware wählen. „Standard“ verwendet das geprüfte Werkzeug. „Eigene EXE“ öffnet den Windows-Dateidialog. Die benutzerdefinierte EXE läuft mit den Rechten von Studio. Herkunft und Kompatibilität vorab prüfen. „BIOS flashen“ und „Original wiederherstellen“ zeigen die ROM-Auswahl, den Pfad der EXE und die vorbereiteten Argumente. „Standard“ setzt die Argumente zurück. „Weiter“ übernimmt die Eingabe und öffnet die letzte Bestätigung. Erst danach startet die EXE. Kein automatischer Neuversuch.

## Taste 9 vorbereiten

„Taste 9 vorbereiten“ registriert ein eigenes Original-ROM zusammen mit Hersteller, DEV und SUBSYS. Prüfe die Kennung, Boardrevision, Speicherbestückung und Herkunft des ROMs. Die Anwendung vergleicht Hersteller und Gerät mit dem PCIR-Header. Die Subsystemkennung wird vom Benutzer bestätigt. Ein passender Header beweist keine Originalität.

Beim nächsten Aktualisieren mit aktivierter Rettung landen die verfügbaren Standardwerkzeuge unter BIOS/Tools und registrierte Originale unter BIOS/Original. Der WinPE-Build enthält die zugehörigen Prüfsummen. Die normale Bibliothek BIOS-Tools enthält auch modifizierte Dateien und ist vom Tastaturpfad getrennt. Die Rettung setzt einen erkannten, eindeutig zugeordneten AMD- oder NVIDIA-Adapter und genau einen Rettungsstick voraus. Entfernte oder nicht mehr erkennbare Karten sind darüber unter Umständen nicht erreichbar.

Die Taste 9 im F6-Menü öffnet WinPE. Das Menü signalisiert seine Bereitschaft mit einem Ton, sofern die Hardware dies unterstützt. Dort wählt 9 mit Enter die Wiederherstellung. Zwei Töne signalisieren, dass die Prüfschritte bestanden sind. Enter bricht ab. M öffnet die manuelle Befehlsbearbeitung, C dort die EXE-Auswahl bei vorhandenen Windows Forms. Ein erneutes 9 mit Enter startet das Standardwerkzeug. Drei Töne melden den erfolgreichen Prozessabschluss, fünf einen Fehler. Das Herstellerprogramm kann zusätzlich Eingaben verlangen. Kein akustisches Signal ist ein Beleg für erfolgreiches Flashen.

**Die WinPE-, Ton-, Treiber- und Flash-Funktion wurde nicht auf echter GPU-Hardware validiert.** Zuerst mit sichtbarer Anzeige prüfen und vor der Startbestätigung abbrechen. Bei fehlendem Bild oder unklarem Status nicht auf Verdacht bestätigen. Firmware für Notebooks kann Teil des System-BIOS sein. Dann das Wiederherstellungsverfahren des Herstellers verwenden.
