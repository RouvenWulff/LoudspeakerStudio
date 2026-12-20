# LoudspeakerStudio 0.1.0 Alpha 1 · Native Abnahme

Nur mit Projektkopien arbeiten. Für beide Windows-Prüfungen dasselbe
vollständig entpackte Paket und die äußere `LoudspeakerStudio.exe` verwenden.

## A · Windows 11 x64 mit altem Snapshot

- [ ] Mit 14.34.31931 erscheint **Microsoft Visual C++ Runtime Update
  Required** mit der installierten Version und mindestens 14.51.36247.
  **Close** beendet den Start ohne Absturz und ohne automatische Installation.
- [ ] Erneut starten. Erst **Download Update** öffnet den
  [Microsoft-Download für x64](https://aka.ms/vc14/vc_redist.x64.exe).
  Den alten Snapshot für Gegenproben aufbewahren.

## B · Windows 11 x64 mit aktueller Runtime

- [ ] Direkter Start ohne Zusatzdialog oder Konsole, auch aus einem Ordner
  mit Leerzeichen und Umlaut. Zwischen Drivers und Crossover wechseln.
- [ ] Projekt öffnen, Bauteil ändern, Kurvenaktualisierung prüfen, als
  Kopie speichern, schließen und erneut öffnen.

## C · Horizontale Symmetrie

- [ ] In Drivers 0° bis +90° importieren. **Automatic** und den Hinweis
  prüfen. In Horizontal Directivity **Both** wählen. Gegenwinkel und
  Sonogramm prüfen. Dateizahl, vertikale Kurven und Rückraum bleiben unverändert.
- [ ] Reale −15° ergänzen. Hinweis und übrige Spiegelungen verschwinden.
  −15° entfernen und Rückkehr prüfen. Undo und Redo ausprobieren.
- [ ] **Enabled** ergänzt nur Lücken, **Disabled** spiegelt nichts.
  Mit zweitem Treiber, Referenz, Grafikexport und nach erneutem Öffnen prüfen.
  Ein altes Projekt mit gleichen lokalen Optionen mit der vorherigen Version vergleichen.

## D · Impedanz

- [ ] Mit frischem Profil ist **Show Min/Max** in Drivers und Crossover
  aktiv. Ω und Hz bei kleiner und maximierter Ansicht, ohne Legende und
  in Light und Dark prüfen. Einen Schalter deaktivieren und neu starten.
  Alte Auswahl bleibt erhalten. **Reset View** aktiviert beide Marker.
- [ ] PNG und PDF mit beiden standardmäßig aktiven Exportoptionen prüfen.
  Einzeln abwählen, neu öffnen und zurücksetzen.

## E · Schaltplan

- [ ] Bei ungeradem Zoom und verschobener Ansicht die Version mehrfach
  wechseln und das Projekt erneut öffnen. Ausschnitt und Bauteilpositionen
  bleiben stabil. Reset hält die linke obere Ecke bei 100 % fest.
  Zoom to Fit zentriert nicht automatisch.

## F · Anwendungssymbol

Erst mit einem neuen Windows-Build mit Variante 03 „Frequenzweiche“ prüfen.
Das bisherige Paket zu `d2e5cfd` enthält noch das alte Symbol.

- [ ] Im Explorer die Symbole von `LoudspeakerStudio.exe` und
  `app/LoudspeakerStudio.exe` in kleinen und großen Ansichten vergleichen.
  Das LS-Monogramm und die sich kreuzenden Kurven bleiben erkennbar.
- [ ] Eine neue Desktopverknüpfung zur äußeren EXE erstellen und darüber
  starten. Symbol der Verknüpfung, der laufenden Anwendung, in der
  Taskleiste, in der Titelleiste und bei Alt+Tab prüfen.
- [ ] Diese Prüfungen bei 100 %, 125 %, 150 % und 200 % Windows-Skalierung
  wiederholen. Auf scharfe kleine Symbole und transparente Ecken achten.
- [ ] Unveränderte Wortmarke im Kopfbereich und im About-Dialog prüfen.
  Mit aktiviertem Branding PNG, PDF und die PDF-Stückliste vergleichen.
