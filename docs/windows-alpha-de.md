# LoudspeakerStudio 0.1.0 Alpha 1 für Windows x64

## Start

Die Alpha richtet sich an erfahrene Lautsprecherentwickler mit Windows 10
x64 ab Version 1809 oder Windows 11 x64. Das sind die vorgesehenen
Zielsysteme. Einzelne Windows-Versionen und Grafiktreiber können sich
unterschiedlich verhalten. **Arbeite mit Kopien und sichere deine
Messdateien und Projekte regelmäßig separat.**

1. Vergleiche die SHA-256-Prüfsumme der ZIP-Datei mit der vom Herausgeber.
   In PowerShell im Downloadordner genügt dafür
   `Get-FileHash .\LoudspeakerStudio-0.1.0-alpha.1-Windows-x64.zip`.
2. Entpacke die komplette ZIP-Datei in einen eigenen Ordner. Lass den
   Unterordner `_internal` neben `LoudspeakerStudio.exe`.
3. Starte `LoudspeakerStudio.exe`. Die Alpha ist unsigniert. Falls Windows
   die Ausführung blockiert, melde bitte den Wortlaut der Warnung.
   Lass SmartScreen und Virenschutz eingeschaltet.

Python, Installation, Administratorrechte und Internetzugang sind für
die normale Nutzung nicht vorgesehen. „Portabel“ bezieht sich auf den
Programmordner. Einstellungen, Wiederherstellung und Fehlerprotokolle
bleiben lokal im Windows-Benutzerprofil.

## Eine eigene Weiche entwickeln

- Lege in **Drivers** mit **+** einen Treiber an. Ziehe Messungen auf die
  passende Registerkarte. **Horizontal** und **Vertical** akzeptieren
  FRD, TXT und CSV. **Impedance** nimmt eine ZMA-, TXT- oder CSV-Datei an.
  Prüfe Winkel, Spalten, gemessene Phase, Bezugspegel und gemeinsame
  Zeitreferenz, bevor du den Import bestätigst.
- Wechsle zu **Crossover**. Platziere Bauteile über die Werkzeugleiste
  oder mit R, L, C, G und D. Ein Rechtsklick dreht die Vorschau. Ordne
  jedem Lautsprechersymbol den passenden Treiber zu. Verbinde die
  Anschlüsse mit Leitungen und prüfe offene Enden und Rückleiter.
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
