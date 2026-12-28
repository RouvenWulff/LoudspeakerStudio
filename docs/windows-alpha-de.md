# LoudspeakerStudio 0.1.0 Alpha 11 für Windows x64

## Start

Die Alpha richtet sich an erfahrene Lautsprecherentwickler mit Windows 10
x64 ab Version 1809 oder Windows 11 x64. Das sind die vorgesehenen
Zielsysteme. Die native Prüfung unter Windows 10 steht noch aus.
Einzelne Windows-Versionen und Grafiktreiber können sich
unterschiedlich verhalten. **Arbeite mit Kopien und sichere deine
Messdateien und Projekte regelmäßig separat.**

**Voraussetzung** ist die aktuelle [Microsoft Visual C++ v14 Runtime
für x64](https://aka.ms/vc14/vc_redist.x64.exe). Verwende mindestens
14.44.35211 für das überarbeitete Setup und die zugehörige ZIP. Die
veröffentlichte Alpha 4 benötigt weiterhin mindestens 14.51.36247. Bei fehlender
Runtime oder Meldungen zu MSVCP140 oder VCRUNTIME140 nutze ausschließlich
das offizielle Microsoft-Paket. Die einmalige Installation oder Reparatur
kann Administratorrechte erfordern. Lade keine einzelnen DLLs herunter.
Bei einer weiterhin angezeigten Fehlermeldung notiere bitte ihren Wortlaut.

### Installation oder portable ZIP

**Empfohlen ist der Windows x64 Installer.** Alternativ kannst du die
portable ZIP-Datei verwenden. Beim Wechsel von Alpha 4 darf der alte
Ordner zunächst bleiben. Kompatible Einstellungen im selben Windows-Konto
bleiben erhalten. Deine Projekte liegen weiter am bisherigen Speicherort.
Prüfe zuerst die neue Installation. Sichere persönliche Dateien aus dem
alten Ordner, bevor du ihn bei Bedarf selbst entfernst.

**Vor dem Upgrade** bitte die Projekte sichern und die Treiberbibliothek
mit **Export Library…** separat speichern. Beim Bearbeiten verknüpfter
Bibliothekstreiber konnten frühere Versionen individuelle Werte im
geöffneten Projekt überschreiben. Alpha 11 überträgt nur die geänderten
Felder. Bereits verlorene Werte lassen sich nicht automatisch rekonstruieren.
Prüfe ältere Projektkopien und Sicherungen, bevor du Werte ersetzt.

Alpha 11 öffnet Projekte aus Alpha 10 und früheren Versionen. Arbeite mit
**Save As…** an einer Kopie. Gehäusekonstruktionen und neue Simulationen
können die Formate 10 bis 17 erfordern. Alpha 9 kann diese nicht öffnen.
Neue T-Verstrebungen und erweiterte Fensterteilungen benötigen Format 17.
Automatische Spulenparameter und die Bassergänzung können die Formate
8 und 9 erfordern, die ältere Versionen nicht lesen können.
Die Passivmembransimulation ist mathematisch validiert. Die physikalische
Validierung anhand realer Gehäusemessungen steht noch aus.

Eindeutige Messdateien werden direkt übernommen. Eine einzelne Messung
ohne Winkelangabe erhält 0°. Gib abweichende Winkel im Dateinamen an,
etwa `Bass_15.frd`. Vor dem Ersetzen vorhandener Daten fragt das Programm nach.

Gespeicherte Gehäuseentwürfe
erfordern mindestens Projektformat 7. Alpha 6 und ältere Versionen können diese
Dateien nicht öffnen. Nutze **Save As…** für eine separate Kopie.

Gespeicherte Schaltungen
behalten ihre elektrischen Verbindungen. Prüfe ältere Leitungen, die über
offene Anschlüsse laufen. Zeichne sie bei Bedarf neu, um die Anschlüsse
elektrisch zu verbinden.

Beim Öffnen bleibt das Original unverändert. Erweiterte Treiberdaten
oder Fotos können das Projektformat 6 erfordern. Alpha 4 kann dieses
Format nicht lesen. Bewahre das Original mit **Save As…** auf.

Speichere deine Arbeit, sichere Projekte und Bibliothek und schließe alle
Instanzen. Vergleiche in PowerShell mit `Get-FileHash` die Prüfsumme des
gewählten Downloads mit der zugehörigen Datei `.sha256`. Die Pakete sind
unsigniert. Lass SmartScreen und Virenschutz eingeschaltet.

**Setup** installiert für dein Benutzerkonto. Der Eintrag im Startmenü
startet das Programm. Eine Desktopverknüpfung ist optional. Bei einem
Upgrade kannst du direkt das neue vollständige Setup starten. Eine passende
Runtime reicht auch offline. Setup prüft sie vor der Installation. Falls
nötig, lädt es nach deiner Zustimmung das Microsoft-Paket herunter,
installiert es und setzt anschließend die Einrichtung fort. Nur diese Komponente kann eine Administratorbestätigung
anfordern. Bei einer Neustartmeldung starte Windows selbst neu und öffne
Setup erneut. Bei einem Downloadfehler kannst du die Runtime über den
obigen Microsoft-Link separat installieren oder reparieren. Scheitert der
Starttest, bleibt die bisherige Installation erhalten.
Über die Windows-Einstellungen unter **Apps** kannst du das Programm
entfernen. Projekte, persönliche Bibliothek, Sicherungen und Einstellungen
bleiben erhalten. Die portable Ausgabe nutzt dasselbe Benutzerprofil.
Ältere Ausgaben können neuere Datenformate möglicherweise nicht öffnen.

Für **Öffnen mit** kannst du LoudspeakerStudio auswählen. Vorhandene
Standardprogramme bleiben erhalten. Eine `.lss` öffnet ein Projekt in
einem eigenen Fenster. Bei `.lssd` bestätigst du den Treiberimport.
Bei `.lssl` fügt **Merge** die Einträge hinzu. **Replace** ersetzt nach
Rückfrage und geprüfter Sicherung die gesamte persönliche Bibliothek.
Vermeide paralleles Speichern desselben Projekts in mehreren Fenstern.

**Portable ZIP**

1. Vergleiche die SHA-256-Prüfsumme der ZIP-Datei mit der vom Herausgeber.
   In PowerShell im Downloadordner genügt dafür
   `Get-FileHash .\LoudspeakerStudio-0.1.0-alpha.11-Windows-x64.zip`.
2. Entpacke die komplette ZIP-Datei in einen eigenen Ordner. Lass den
   Unterordner `app` samt `_internal` neben `LoudspeakerStudio.exe` unverändert.
3. Starte `LoudspeakerStudio.exe`. Die Alpha ist unsigniert. Falls Windows
   die Ausführung blockiert, melde bitte den Wortlaut der Warnung.
   Lass SmartScreen und Virenschutz eingeschaltet.

Starte immer die äußere `LoudspeakerStudio.exe`. Sie prüft vor dem
Programmstart die x64-Runtime. **Required**, **Update Required** und
**Repair Required** weisen auf eine fehlende, zu alte oder unvollständige
Installation hin. **Download Update** öffnet den offiziellen Microsoft-Link
erst nach deinem Klick. **Close** beendet den Start. Nach der Installation
oder Reparatur erneut starten. Bei einem anderen Fehler notiere den
angezeigten Code. Sehr frühe Abbrüche können ohne Fehlerprotokoll bleiben.

Das Programm selbst benötigt nach Einrichtung der Runtime weder eine
separate Python-Installation noch Administratorrechte oder Internetzugang.
Mit **Help → Check for Updates…** kannst du online nach neuen Versionen
einschließlich Alpha-Versionen suchen. Die Prüfung startet nur auf Wunsch.
Du entscheidest, ob du die GitHub-Seite im Browser öffnest.

„Portabel“ bezieht sich auf den Programmordner. Einstellungen, Wiederherstellung und Fehlerprotokolle
bleiben lokal im Windows-Benutzerprofil.

LoudspeakerStudio steht unter der GNU GPLv3 und verwendet Qt, PySide6 und
Shiboken unter der GNU LGPLv3. Siehe LICENSE.txt, THIRD-PARTY.md und
SOURCE-CODE.txt. Das zugehörige Quellarchiv mit ergänzenden Lizenzhinweisen
ist zusammen mit dem Programm erhältlich.

## Eine eigene Weiche entwickeln

- Lege in **Drivers** mit **+** einen Treiber an. Ziehe Messungen auf die
  passende Registerkarte. **Horizontal** und **Vertical** akzeptieren
  FRD, TXT und CSV. **Impedance** nimmt eine ZMA-, TXT- oder CSV-Datei an.
  Prüfe Winkel, Spalten, gemessene Phase, Bezugspegel und gemeinsame
  Zeitreferenz. Bei unklaren Formaten kannst du die Zuordnung anpassen.
- **Mirror Horizontal Measurements** steht bei neuen Treibern auf **Automatic**.
  Sind nur positive Seitenwinkel vorhanden, weist **ⓘ Negative angles are
  mirrored.** auf die Spiegelung hin. Die Erklärung steht im Tooltip und
  ist für Bildschirmleser verfügbar. Ein echter negativer Winkel beendet
  sie. **Enabled** ergänzt fehlende Gegenrichtungen. **Disabled** schaltet
  die Spiegelung dieses Treibers aus. Vertikale Messungen bleiben unabhängig.
  Die Dateiliste zeigt nur Originale. Bei asymmetrischem Aufbau die
  Annahme prüfen. 0° bis 90° liefern keine Rückwärtsmessungen.
- Alte Projekte behalten den bisherigen Rechenweg. Die frühere horizontale
  Systemoption gilt nur bei ausschließlich alten Treiberzuordnungen.
  Speichere Änderungen unter einem neuen Namen. Ältere Programme können
  das neue Projektformat mit individuellen Einstellungen nicht lesen.
- In **Enclosure** kannst du geschlossene Gehäuse und Bassreflexsysteme
  mit und ohne Serienkondensator simulieren. **Cabinet Designer** hilft
  bei der Dimensionierung. Prüfe bei neuen Entwürfen den Vorwiderstand
  von 0,5 Ω und die tatsächliche Einbautiefe. Für Passivmembranen kannst
  du die Zusatzmasse einstellen und Pegel und Auslenkung prüfen.
- Wechsle zu **Crossover**. Platziere Bauteile über die Werkzeugleiste
  oder mit R, L, C, G und D. Ein Rechtsklick dreht die Vorschau. Ordne
  jedem Lautsprechersymbol den passenden Treiber zu. Verbinde die
  Anschlüsse mit Leitungen und prüfe offene Enden und Rückleiter.
- Wähle bei Spulen Kern und Drahtdurchmesser. Der angezeigte
  Gleichstromwiderstand ist ein empirischer Schätzwert. Einen gemessenen
  Widerstand kannst du manuell eintragen.
- **Extend bass response** ergänzt den Frequenzgang auf Achse um den
  simulierten Bass eines passenden Gehäuses. Wähle einen verlässlichen
  gemeinsamen Frequenzbereich mit gemessener Phase. Verschiebe die
  Markierungen im SPL-Diagramm. Orange zeigt die Summe mit der
  Originalmessung, Grün die Summe mit der angepassten Simulation.
  Die gemessene Impedanz bleibt maßgeblich. Verknüpfe eine gemeinsame
  Kammer nur einmal. Die physikalische Überprüfung ist noch begrenzt.
- **Disconnect on move** ist ab Alpha 2 voreingestellt. Beim Verschieben
  bleiben externe Leitungen am Trennpunkt zurück. Mit **Keep connections**
  passen sich die Leitungen an. Eine gespeicherte Auswahl bleibt erhalten.
  **Alt** kehrt den Modus nur während des Verschiebens um.
- Wähle ein Bauteil. Ändere Werte in **Component Properties** mit dem
  Mausrad oder den Pfeiltasten. Bestätige eine Eingabe mit Enter.
  **Edit → Undo** und **Redo** machen Änderungen rückgängig oder stellen
  sie wieder her. Prüfe bei fehlenden Kurven zuerst die Anschlüsse und
  die Hinweise zur Messabdeckung.
- Dupliziere eine Version für eine dauerhafte Alternative. **Compare**
  zeigt bis zu zwei weitere Versionen zur aktiven Weiche. **Set Reference**
  merkt den aktuellen Zustand vorübergehend. **Restore** übernimmt ihn
  wieder, **Clear** behält deine Änderungen und entfernt die Referenz.
- Mit **Layout** teilst du die Zeichenfläche ein. Klicke einen Diagrammtitel
  an, um den Diagrammtyp zu ändern. Per Rechtsklick erreichst du unter
  anderem Kurven und Legenden.
- Speichere mit **File → Save Project**. **Save Project As…** legt eine
  neue Arbeitsdatei an. **Open Project…** öffnet eine vorhandene
  `.lss`-Datei. Sie enthält auch die importierten Messdaten und deren
  Originalinhalt. Beachte beim Weitergeben Nutzungsrechte, Dateinamen,
  Kommentare und persönliche Angaben. Vergleiche auch die lokalen
  Einstellungen zur räumlichen Auswertung.
- **File → Export Graphics…** erzeugt Schaltplan, Diagramm oder Layout
  als PNG oder PDF. **Export Bill of Materials…** erstellt die Stückliste
  als CSV oder PDF. Prüfe Stückzahl und Behandlung inaktiver Bauteile.

## Grenzen und Rückmeldung

Die umfassende Gegenprüfung mit VituixCAD steht aus. Prüfe wichtige
Ergebnisse unabhängig. Unvollständige Winkelmessungen begrenzen die
Aussagekraft räumlicher Kennwerte. Hohe Sonogrammauflösungen kosten
Speicher. Das Langzeitverhalten wird weiter untersucht. Ältere Programme
können Projekte mit überbrückten oder geöffneten Bauteilen eventuell
nicht öffnen. Lokale Wiederherstellung ersetzt keine Sicherung.

Entwickle möglichst eine echte Weiche oder baue eine bekannte nach.
Melde unerwartete Ergebnisse, Bedienprobleme und fehlende Funktionen
über den vereinbarten Testkontakt. Hilfreich sind die Schritte, das
erwartete und das tatsächliche Ergebnis sowie **Help → Copy System
Information**. Unter **Help → Open Diagnostics Folder** findest du nach
einem protokollierten Fehler die Datei `errors.log`. Prüfe vor dem
Teilen die Zwischenablage und das Protokoll. Sende private Projekt- und
Messdateien nur nach Absprache. Das Programm überträgt nichts automatisch.
