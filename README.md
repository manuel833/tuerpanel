# Türpanel 0.19.1

**Deine smarte Türklingel mit Touchscreen zum Selberbauen.** Klingeln, mit PIN oder Schlüsselanhänger öffnen und das Licht schalten, alles an einem Display. Eingerichtet und verwaltet wird das Türpanel bequem in Home Assistant.

[![HACS: Eigenes Repository hinzufügen](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=manuel833&repository=tuerpanel&category=integration)

👉 **[Jetzt installieren](https://manuel833.github.io/tuerpanel/)** · [Downloads](https://github.com/manuel833/tuerpanel/releases/latest) · [Alle Funktionen](#alle-funktionen) · [Hilfe](#hilfe-und-support) · [☕ Unterstützen](https://buymeacoffee.com/manuel833)

![So sieht das Türpanel aus](firmware/Vorschau.png)

[Alle Ansichten des Displays ansehen](screenshots/)

## Inhalt

1. [Was du brauchst](#was-du-brauchst)
2. [Einrichtung Schritt für Schritt](#einrichtung-schritt-für-schritt)
3. [Updates](#updates)
4. [Wenn etwas nicht klappt](#wenn-etwas-nicht-klappt)
5. [Alle Funktionen](#alle-funktionen)
6. [Hilfe und Support](#hilfe-und-support)
7. [Zeig dein Türpanel](#zeig-dein-türpanel)
8. [Mit KI entwickelt](#mit-ki-entwickelt)

## Was du brauchst

- **Home Assistant** ab Version 2026.12
- Einen **Computer** mit Chrome oder Edge und ein **USB-Kabel**, das Daten übertragen kann
- Ein **USB-Netzteil** mit Kabel für den Betrieb an der Tür, mit mindestens 1 A, mit DFPlayer besser 2 A

**Die Bauteile:**

| Bauteil | Wofür | Worauf du achten solltest |
| --- | --- | --- |
| ESP32-Board | Das Gehirn des Türpanels | Siehe Auswahl unten |
| Touchdisplay | Anzeige und Bedienung | 4,0 Zoll (LAFVIN, ST7796S) oder 2,8 Zoll (ILI9341), jeweils mit Touch (XPT2046) |
| RFID-Leser RC522 | Liest Karten und Schlüsselanhänger | Meist sind Karte und Anhänger schon dabei |
| Bewegungsmelder AM312 | Weckt das Display, wenn jemand kommt | |
| DFPlayer Mini | Spielt Klingel- und Hinweistöne | Dazu ein Widerstand mit 1 kΩ |
| microSD-Karte | Speichert die Töne | Höchstens 32 GB |
| Kleiner Lautsprecher | Gibt die Töne aus | Passiv, zum Beispiel 8 Ω / 2 W |
| Kabel oder Steckbrett | Verbindet alles | |

Unbedingt nötig sind nur Board und Display. RFID-Leser, Bewegungsmelder und DFPlayer kannst du weglassen und später in Home Assistant unter **Hardware** abschalten.

**Welches Board passt zu dir?**

- **WLAN (empfohlen für den Einstieg):** ESP32, ESP32-S3 oder ESP32-C6 mit mindestens 4 MB Speicher. Du brauchst nichts zusätzlich und bekommst spätere Updates bequem über WLAN.
- **Zigbee:** ESP32-H2 SuperMini. Dafür brauchst du ein eingerichtetes Zigbee2MQTT. Updates spielst du per USB-Kabel ein.

Der ESP32-C3 wird nicht unterstützt.

## Einrichtung Schritt für Schritt

### 1. Bauteile verbinden

Du verbindest jedes Bauteil mit Kabeln mit dem Board. Wo welches Kabel hinkommt, steht in den Tabellen weiter unten. Such dir einfach die Spalte mit deinem Board heraus.

**Bevor du anfängst:**

- Zieh das USB-Kabel ab, solange du Kabel steckst oder umsteckst.
- Die Zahlen in den Tabellen sind die **GPIO-Nummern**. Sie stehen auf deinem Board, manchmal mit einem „G“ oder „IO“ davor. Aus „4“ wird also Pin 4, G4 oder IO4.
- Schau bei jedem Bauteil auf die Beschriftung neben den Anschlüssen. Je nach Hersteller können die Anschlüsse in einer anderen Reihenfolge sitzen.
- Manche Anschlüsse heißen je nach Hersteller etwas anders. Die Tabellen nennen beide Namen.

#### Schritt 1: Das Display anschließen

Das Display und der Touchscreen sitzen auf derselben Platine. Deshalb hat sie Anschlüsse für beides.

| Am Display steht | ESP32 | ESP32-S3 | ESP32-C6 | ESP32-H2 |
| --- | --- | --- | --- | --- |
| VCC | siehe Schritt 5 | siehe Schritt 5 | siehe Schritt 5 | siehe Schritt 5 |
| GND | GND | GND | GND | GND |
| CS | 4 | 10 | 18 | 1 |
| RESET (auch RST) | 22 | 8 | 20 | 3 |
| DC (auch RS) | 21 | 9 | 19 | 2 |
| SDI (auch MOSI) | 23 | 11 | 7 | 5 |
| SCK | 18 | 12 | 6 | 4 |
| LED (auch BL) | 3,3 V | 3,3 V | 3,3 V | 3,3 V |
| T_CLK | 18 | 12 | 6 | 4 |
| T_CS | 27 | 14 | 21 | 10 |
| T_DIN (auch T_DI) | 23 | 11 | 7 | 5 |
| T_DO | 19 | 13 | 2 | 0 |

**Nicht anschließen:** SDO (auch MISO) und T_IRQ.

SCK und T_CLK kommen beide an denselben Pin, ebenso SDI und T_DIN. Das ist richtig so.

#### Schritt 2: Den RFID-Leser anschließen

Ohne RFID-Leser überspringst du diesen Schritt.

| Am Leser steht | ESP32 | ESP32-S3 | ESP32-C6 | ESP32-H2 |
| --- | --- | --- | --- | --- |
| 3.3V (auch VCC) | 3,3 V | 3,3 V | 3,3 V | 3,3 V |
| GND | GND | GND | GND | GND |
| SDA (auch SS) | 26 | 15 | 22 | 11 |
| RST | 25 | 16 | 23 | 12 |
| SCK | 18 | 12 | 6 | 4 |
| MOSI | 23 | 11 | 7 | 5 |
| MISO | 19 | 13 | 2 | 0 |

**Nicht anschließen:** IRQ.

SCK, MOSI und MISO des Lesers kommen an dieselben Pins wie SCK, SDI und T_DO des Displays. Das ist richtig so, denn beide Bauteile teilen sich diese Leitungen.

#### Schritt 3: Den Bewegungsmelder anschließen

Ohne Bewegungsmelder überspringst du diesen Schritt.

| Am Melder steht | ESP32 | ESP32-S3 | ESP32-C6 | ESP32-H2 |
| --- | --- | --- | --- | --- |
| VCC (auch VIN) | 3,3 V | 3,3 V | 3,3 V | 3,3 V |
| OUT | 33 | 17 | 10 | 13 |
| GND | GND | GND | GND | GND |

#### Schritt 4: Den DFPlayer und den Lautsprecher anschließen

Ohne DFPlayer überspringst du diesen Schritt.

| Am DFPlayer steht | Wohin |
| --- | --- |
| VCC | 5 V (siehe Schritt 5) |
| GND | GND |
| RX | über den 1-kΩ-Widerstand an das Board: ESP32 an 32, ESP32-S3 an 18, ESP32-C6 an 11, ESP32-H2 an 14 |
| SPK_1 und SPK_2 | direkt an die beiden Anschlüsse des Lautsprechers |

**Nicht anschließen:** TX.

#### Schritt 5: Den Strom anschließen

Ein einziges USB-Netzteil reicht für das ganze Türpanel. Nimm eines mit mindestens 1 A, mit DFPlayer besser 2 A. Das Board steckt über sein USB-Kabel am Netzteil. Die anderen Bauteile bekommen ihren Strom vom Board.

| Bauteil | Strom vom Board | Wichtig |
| --- | --- | --- |
| Display VCC | 3,3 V oder 5 V (Pin 5V, auch VIN oder VBUS) | Das hängt von deinem Display ab. Schau in die Angaben des Herstellers. |
| Display LED | 3,3 V | |
| RFID-Leser | 3,3 V | Niemals an 5 V. |
| Bewegungsmelder | 3,3 V | Niemals an 5 V. |
| DFPlayer | 5 V (Pin 5V, auch VIN oder VBUS) | |

Verbinde **GND** von allen Bauteilen miteinander. Ohne diese gemeinsame Masse funktioniert nichts.

Wird der Ton laut und verzerrt oder startet das Board dabei neu, ist das Netzteil zu schwach. Nimm dann ein stärkeres.

> ⚠️ Im Zweifel lieber nichts anschließen und nachfragen. Ein falscher Stromanschluss kann ein Bauteil zerstören.

Das ist die Standardbelegung. RFID-Leser, Bewegungsmelder und DFPlayer kannst du später in Home Assistant unter **Hardware** auch an andere Pins legen.

Im [bebilderten Anschlussplan](firmware/Anschlussplan.pdf) siehst du den Aufbau am Beispiel des ESP32-H2. Für die anderen Boards gilt er genauso, nur mit den Nummern aus deiner Spalte.

### 2. Töne auf die SD-Karte kopieren

Ohne DFPlayer kannst du diesen Schritt überspringen.

1. Formatiere die microSD-Karte mit **FAT32**.
2. Lade `sd-karte.zip` aus den [Downloads](https://github.com/manuel833/tuerpanel/releases/latest) herunter und entpacke die Datei.
3. Kopiere den Ordner `mp3` direkt auf die Karte. Danach liegt dort zum Beispiel `mp3/0001.mp3`.
4. Stecke die Karte in den DFPlayer.

### 3. Software auf das Board spielen

1. Verbinde das Board per USB-Kabel mit deinem Computer.
2. Öffne den [Installer](https://manuel833.github.io/tuerpanel/) in Chrome oder Edge.
3. Wähle deine Displaygröße und klicke auf **Installieren**.
4. Wähle den Anschluss deines Boards aus. Welches Board du hast, erkennt der Installer selbst.
5. **Nur bei WLAN:** Gib deine WLAN-Zugangsdaten ein, wenn der Installer danach fragt.

### 4. Touchscreen einrichten

Auf dem Display erscheinen nacheinander vier Punkte. Tippe jeden genau an, am besten mit einem Stift. Danach zeigt das Display, wie es weitergeht.

### 5. Mit dem Netzwerk verbinden

**WLAN:** Hast du deine Zugangsdaten in Schritt 3 schon eingegeben, ist dieser Schritt erledigt. Sonst verbindest du dein Handy mit dem WLAN `tuerpanel-…`. Name und Passwort stehen auf dem Display. Wähle dann dein eigenes WLAN aus.

**Zigbee:** Erlaube in Zigbee2MQTT das Anlernen neuer Geräte. Das Türpanel erscheint dort nach kurzer Zeit.

### 6. Türpanel in Home Assistant installieren

**Mit HACS:** Dafür muss HACS in Home Assistant schon eingerichtet sein.

1. Klicke oben auf dieser Seite auf **HACS: Eigenes Repository hinzufügen**.
2. Bestätige in Home Assistant, dass das Repository hinzugefügt wird. Als Typ muss **Integration** gewählt sein.
3. Öffne HACS, suche nach **Türpanel** und lade es herunter.
4. Starte Home Assistant neu.

**Ohne HACS:**

1. Lade `tuerpanel.zip` aus den [Downloads](https://github.com/manuel833/tuerpanel/releases/latest) herunter.
2. Lege in Home Assistant den Ordner `config/custom_components/tuerpanel` an. Das geht zum Beispiel mit dem Add-on **File editor** oder **Studio Code Server**.
3. Entpacke den Inhalt der ZIP-Datei in diesen Ordner. Die Datei `manifest.json` muss direkt darin liegen.
4. Starte Home Assistant neu.

### 7. Türpanel hinzufügen

Öffne in Home Assistant **Einstellungen → Geräte & Dienste**.

**WLAN:** Das Türpanel erscheint meist von selbst als gefundenes Gerät. Füge es hinzu und gib den sechsstelligen Code ein, der auf dem Display steht. Wird es nicht gefunden, klicke auf **Integration hinzufügen**, suche nach **Türpanel** und gib die IP-Adresse des Geräts ein. Du findest sie in deinem Router.

Lege danach ein **Hotspot-Passwort** mit mindestens 8 Zeichen ohne Umlaute fest. Du brauchst es nur, wenn du später das WLAN am Türpanel ändern möchtest. Merk es dir gut, denn das Display zeigt es aus Sicherheitsgründen nicht an.

**Zigbee:** Klicke auf **Integration hinzufügen**, suche nach **Türpanel** und wähle dein Gerät aus.

🎉 **Geschafft!** In der Seitenleiste von Home Assistant findest du jetzt den Eintrag **Türpanel**.

### 8. Die ersten Einstellungen

Öffne **Türpanel** in der Seitenleiste und probiere diese drei Dinge aus:

1. **Klingeln:** Wähle unter **Automationen → Wenn es klingelt** bei **Benachrichtigung senden an** dein Handy aus.
2. **Benutzer anlegen:** Klicke unter **Benutzer** auf **+ Benutzer anlegen**. Vergib eine PIN oder lerne einen Schlüsselanhänger an.
3. **Festlegen, was beim Öffnen passiert:** Öffne **Übersicht** und klicke auf **Was passieren soll einstellen**. Füge eine Aktion hinzu, zum Beispiel dein Türschloss oder zum Testen erst einmal eine Lampe.

Klicke nach Änderungen unten auf **Speichern**. Sie werden dann automatisch an das Türpanel übertragen.

## Updates

Beim WLAN-Modell sucht Home Assistant selbst nach neuer Software für das Gerät. Erscheint in der Übersicht **Update installieren**, genügt oft ein Klick darauf. Für neue Funktionen in Home Assistant oder wenn du dazu aufgefordert wirst, gehst du so vor:

1. **Mit HACS:** Öffne HACS, aktualisiere **Türpanel** und starte Home Assistant neu.
   **Ohne HACS:** Ersetze den Ordner `custom_components/tuerpanel` in Home Assistant durch den Inhalt der neuen `tuerpanel.zip` und starte Home Assistant neu.
2. **WLAN:** Klicke in der Übersicht des Türpanels auf **Update installieren**.
   **Zigbee:** Schließe das Board per USB an und nutze wieder den [Installer](https://manuel833.github.io/tuerpanel/). Lass **Erase device** ausgeschaltet.

Deine Schlüssel, PINs und Einstellungen bleiben erhalten. Fragt Home Assistant nach dem Update nach einem Hotspot-Passwort, legst du einmalig eines fest.

## Wenn etwas nicht klappt

| Problem | Das hilft meistens |
| --- | --- |
| Der Installer findet das Board nicht | Nimm ein anderes USB-Kabel. Halte die BOOT-Taste am Board gedrückt, während du das Kabel einsteckst. |
| Das Display bleibt weiß oder schwarz | Prüfe die Verkabelung und ob du im Installer die richtige Displaygröße gewählt hast. |
| Der Touchscreen reagiert ungenau | Halte die BOOT-Taste 3 Sekunden gedrückt und tippe die vier Punkte erneut an. |
| Die Seite zur WLAN-Einrichtung öffnet sich nicht | Rufe am Handy `http://192.168.4.1` auf. |
| Es kommt kein Ton | Prüfe, ob der Ordner `mp3` direkt auf der Karte liegt und die Karte mit FAT32 formatiert ist. |
| Kein Ton, und die Karte wurde am Mac bespielt | Der Mac legt störende versteckte Dateien an. Führe im Terminal `dot_clean -m /Volumes/KARTE` aus und ersetze `KARTE` durch den Namen deiner Karte. |
| „Türpanel“ fehlt in der Seitenleiste | Melde dich als Administrator an und prüfe, ob die Dateien im richtigen Ordner liegen. |
| Das WLAN hat sich geändert oder das Hotspot-Passwort ist vergessen | Schalte das bisherige WLAN aus und halte die BOOT-Taste 10 Sekunden gedrückt. Das Display zeigt dann für 10 Minuten ein einmaliges Passwort. |
| Ein schon gekoppeltes WLAN-Gerät soll neu mit Home Assistant verbunden werden | Halte bei bestehender WLAN-Verbindung die BOOT-Taste 10 Sekunden gedrückt, bis „Bereit zum Koppeln“ erscheint. |

## Alle Funktionen

### 🔔 Klingeln

- Benachrichtigung aufs Handy, wenn es klingelt
- Direkt in der Benachrichtigung der Home-Assistant-App zusagen oder absagen
- Kamerabild in der Benachrichtigung
- Bis zu drei eigene Antworten, etwa „Bitte das Paket vor die Tür stellen“
- Aktionen beim Klingeln, zum Beispiel das Flurlicht einschalten
- Zusätzlich auf Lautsprechern in Home Assistant klingeln
- Klingelton einmal oder durchgehend abspielen, solange es klingelt
- Im Protokoll nachsehen, welche Klingelrufe beantwortet oder verpasst wurden

### 👥 Benutzer

- Bis zu 20 Benutzer: Home-Assistant-Konten, Personen oder Gäste
- Persönliche Begrüßung und eigener Begrüßungston
- Persönliche Nachricht nach dem Öffnen, einmalig oder jedes Mal
- Zugang jederzeit sperren und wieder freigeben
- Festlegen, ob jemand mit Schlüssel, PIN oder beidem öffnen darf
- Eigene Aktionen und Benachrichtigungen für jeden Benutzer
- Wird ein Home-Assistant-Konto deaktiviert, ist auch sein Zugang gesperrt

### 🔑 Schlüssel und PINs

- Bis zu 50 RFID-Karten oder Schlüsselanhänger, frei auf die Benutzer verteilt
- Schlüssel benennen, einzeln sperren und an andere Benutzer weitergeben
- Herausfinden, wem ein unbekannter Schlüssel gehört
- Eigene Berechtigungen für einzelne Schlüssel
- PINs mit 4 oder 6 Ziffern, in Home Assistant oder direkt am Gerät vergeben
- Bis zu 20 zusätzliche Codes mit eigener Funktion, etwa einer nur für das Gartentor
- Codes für eine begrenzte Zahl an Öffnungen, zum Beispiel für Handwerker

### 🚪 Mehrere Türen mit einer PIN

- Eine Ziffer vor der PIN wählt das Ziel: `1` + PIN öffnet die Haustür, `2` + PIN das Gartentor
- Bis zu zehn solcher Ziele, jeweils mit eigenen Aktionen, Berechtigten und eigenem Ton
- Auf Wunsch zeigt das Display nach der Anmeldung eine Auswahl zum Antippen
- Einzelne Ziele vorübergehend sperren

### 🕒 Zugangsregeln

- Wochentage und bis zu neun Zeitfenster, auch über Mitternacht
- Start- und Enddatum
- Besucherzutritt für eine bestimmte Dauer oder Anzahl an Öffnungen
- Bis zu neun Bedingungen, etwa „nur wenn niemand zu Hause ist“
- Zugang abhängig von Kalenderterminen, auf Wunsch gefiltert nach Titel
- Zutritt erst, wenn jemand am Handy zustimmt

### 🛡️ Sicherheit

- Schlüssel und PIN zusammen verlangen, für einzelne oder alle Benutzer
- Zu einfache PINs wie `1234` werden abgelehnt
- Sperre nach mehreren falschen Eingaben, auf Wunsch jedes Mal länger
- Gemischtes Tastenfeld gegen Mitlesen
- Stiller Alarmcode: öffnet wie gewohnt und warnt unbemerkt andere
- Benachrichtigung und Aktionen bei verweigertem Zutritt
- PINs werden nur geschützt auf dem Gerät gespeichert
- Verschlüsselte Verbindung beim WLAN-Modell
- Eigenes Passwort schützt die WLAN-Einrichtung, sobald das Gerät verbunden ist

### ⚡ Aktionen

- Schlösser, Lichter, Schalter, Rollläden, Szenen, Skripte und mehr steuern
- Kurz einschalten und automatisch wieder ausschalten, ideal für Türöffner
- Wartezeit zwischen mehreren Aktionen
- Alarmanlage scharf und unscharf schalten
- Fehlermeldung auf dem Display, wenn eine Aktion scheitert. Scheitert schon die erste, wird ein begrenzter Zugang nicht verbraucht.

### 💡 Steuerungsmenü am Display

- Bis zu neun Geräte direkt am Display bedienen
- Eigene Namen und Symbole
- Anzeige, ob ein Gerät gerade eingeschaltet ist
- Taste „Alles aus“
- Auf Wunsch nur nach Anmeldung und mit passenden Geräten für jeden Benutzer

### 🧩 Eigene Startseite

- Unter **Startseite** die Ansicht **Eigenes Raster** wählen und aus Kacheln zusammenstellen
- Kacheln mit der Maus oder dem Finger verschieben und ihre Größe wählen
- Einzelne Kacheln rund schalten: ein Feld wird zum Kreis, breite Tasten zur Kapselform
- Geräte direkt schalten, Szenen und Skripte auslösen
- Werte anzeigen, zum Beispiel die Temperatur oder ob ein Fenster offen ist
- PIN, Klingel, Steuerungsmenü, Titel, Uhrzeit und Wetter frei platzieren
- Eine Info-Kachel aus Uhrzeit, Datum und Wetter zusammensetzen, mit Wettersymbol
- Uhrzeit, Wetter und Info winzig machen: eine schmale Leiste, so klein wie auf der klassischen Startseite
- Einzelne Kacheln mit PIN oder Schlüssel schützen, bei Schlössern und Toren automatisch vorgeschlagen
- Alles vorab in der Vorschau ausprobieren

### 🎵 Töne

- 112 Töne von klassischer Klingel über Tiergeräusche bis Science-Fiction
- Eigener Ton für jedes Ereignis
- Vorhören im Browser und am Gerät
- Lautstärke insgesamt oder je Funktion, dazu ein Klangprofil
- Klingel oder alle Töne stummschalten
- Eigene Töne auf der SD-Karte ergänzen

### 🎨 Aussehen

- Klassische Startseite, große runde Klingel oder ein eigenes Raster
- Fertige Farbschemata oder acht frei wählbare Farben
- Alle Texte auf dem Display änderbar
- Animationen, darunter drei Varianten fürs Öffnen
- Uhrzeit und Wetter auf der Startseite
- Tasten ein- und ausblenden, Hinweis auf den Kartenleser
- Abdunkeln, Anzeigedauer und Drehung um 180° einstellbar
- Nachrichten von Home Assistant auf das Display schicken
- Bedienbare Vorschau in Home Assistant, in der du alles vorher ausprobieren kannst

### 🚶 Bewegungsmelder

- Display weckt sich, wenn jemand kommt
- Aktionen bei Bewegung, etwa das Außenlicht einschalten
- Verzögerung und Nachlaufzeit einstellbar

### 🔧 Hardware erweitern

- Bild deines Boards mit allen Anschlüssen in Home Assistant
- RFID-Leser, Bewegungsmelder und Tonausgabe abschalten oder an andere Pins legen
- Bis zu sechs zusätzliche Bauteile: Taster (auch als Klingeltaste), Tür- und Fensterkontakte, Relais, dimmbare Ausgänge, LED-Streifen sowie Sensoren für Temperatur, Luftfeuchte, Luftdruck und Helligkeit
- Analoge Sensoren, außer auf dem ESP32-H2
- Vorschlag für einen passenden Pin und Schutz vor unzulässigen Kombinationen
- Neue Bauteile bleiben aus, bis du die fertige Verkabelung bestätigst
- Jedes Bauteil erscheint in Home Assistant, Ausgänge lassen sich auch im Steuerungsmenü schalten
- Standardbelegung jederzeit wiederherstellen

Wie du die zusätzlichen Bauteile anschließt, steht in der [technischen Dokumentation](TECHNIK.md#eigene-bauteile-und-pin-belegung).

### 🤖 Automationen

- Zehn fertige Vorlagen, zum Beispiel „Bei Abwesenheit automatisch absagen“ oder „Klingel am Gerät nachts leiser stellen“
- Ereignisse für Zutritt, Ablehnung und Klingeln in eigenen Automationen nutzen
- Zugänge, Lautstärke, Farben und Ansicht per Automation steuern
- Besucherzutritt freigeben und persönliche Nachrichten hinterlassen

### 🧰 Verwaltung

- Protokoll der letzten 500 Ereignisse mit Suche, Filter und Export
- Verbindungsstatus auf einen Blick
- Einstellungen sichern und wiederherstellen
- Mehrere Türpanels in einem Home Assistant
- Deutsch und Englisch
- Anzeige des erkannten Boards
- Automatische Suche nach Updates
- Updates über WLAN mit Rückfall auf die alte Version, falls etwas schiefgeht

Alle Einzelheiten, die Liste der Automations-Aktionen und Hinweise zum Selberbauen der Software findest du in der [technischen Dokumentation](TECHNIK.md).

## Hilfe und Support

Du kommst nicht weiter, hast einen Fehler gefunden oder eine Idee? Dann eröffne ein [Issue auf GitHub](https://github.com/manuel833/tuerpanel/issues/new). Das ist eine öffentliche Anfrage, für die du ein kostenloses GitHub-Konto brauchst. Schau vorher gern in die [bestehenden Issues](https://github.com/manuel833/tuerpanel/issues), vielleicht gibt es dort schon eine Lösung.

Hilfreich sind dabei:

- die Version des Türpanels (steht unter **Gerät → Firmware**)
- dein Board (z. B. ESP32-S3) und die Displaygröße
- was du gemacht hast, was du erwartet hast und was stattdessen passiert ist
- Fehlermeldungen oder ein Foto

Issues sind öffentlich. Entferne deshalb vorher PINs, Passwörter, WLAN-Zugangsdaten und persönliche Namen.

## Zeig dein Türpanel

Du hast das Türpanel nachgebaut? Dann zeig, wie du es umgesetzt hast! Ob eigenes Gehäuse, 3D-Druck, Montage an der Haustür oder kreative Erweiterungen: Eröffne ein [Issue auf GitHub](https://github.com/manuel833/tuerpanel/issues/new), hänge ein paar Fotos an und erzähl kurz, wie du vorgegangen bist. So können sich andere inspirieren lassen und von deinen Erfahrungen lernen.

Achte auf den Fotos darauf, dass keine Hausnummern, Namensschilder oder andere persönlichen Angaben zu sehen sind.

## Mit KI entwickelt

Ein großer Teil dieses Projekts ist mit Unterstützung von KI entstanden. Die Ideen, die Richtung und die Entscheidungen kommen von mir, beim Programmieren, Testen und Dokumentieren haben KI-Werkzeuge kräftig mitgeholfen. Probier dein Türpanel deshalb in Ruhe aus, bevor du dich im Alltag darauf verlässt. Wenn dir etwas auffällt, freue ich mich über ein [Issue](https://github.com/manuel833/tuerpanel/issues/new).

## Projekt unterstützen

Dir gefällt das Türpanel? Dann freue ich mich über einen [☕ Kaffee auf Buy Me a Coffee](https://buymeacoffee.com/manuel833) oder einen ⭐ oben auf dieser Seite.

## Gut zu wissen

Das Türpanel ist ein Bastelprojekt und ersetzt keine geprüfte Schließanlage. Einfache RFID-Karten lassen sich kopieren. Für wichtige Türen empfiehlt es sich, Schlüssel und PIN zusammen zu verlangen. Das Türpanel braucht außerdem eine Verbindung zu Home Assistant, um Zutritt zu gewähren. Behalte deshalb immer einen anderen Weg ins Haus.

Die Schriften Rubik und Caladea stehen unter der SIL Open Font License (`tools/fonts`), die aufgenommenen Töne unter CC0 1.0 (`firmware/sd-karte/QUELLEN.txt`).
