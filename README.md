# Türpanel 0.14.0

Home-Assistant-Integration und ESPHome-Firmware für ein Türterminal mit Touchdisplay, RFID, Bewegungsmelder und DFPlayer Mini. Das Terminal ist wahlweise über Zigbee2MQTT oder über WLAN angebunden. Das WLAN-Modell erhält Firmware-Updates direkt aus Home Assistant. Benutzer, Namen, Texte, Farben, Animationen und Töne werden in der Verwaltungsseite **Türpanel** in Home Assistant eingestellt. Am Display selbst wird nur der Touchscreen kalibriert.

**[Firmware im Browser installieren](https://manuel833.github.io/tuerpanel/)** · Fertige Firmware und die Integration liegen im [neuesten Release](https://github.com/manuel833/tuerpanel/releases/latest).

![Vorschau](firmware/Vorschau.png)

[Alle Ansichten des Displays ansehen](screenshots/)

## Hardware

- ESP32-H2 SuperMini (Zigbee) oder ESP32, ESP32-S3 bzw. ESP32-C6 mit mindestens 4 MB Flash (WLAN)
- LAFVIN 4,0" SPI-TFT 320×480 (ST7796S) oder 2,8" SPI-TFT 240×320 (ILI9341), jeweils mit Touch (XPT2046) im Hochformat
- RFID-Leser RC522
- Bewegungsmelder AM312
- DFPlayer Mini mit microSD-Karte und passivem Lautsprecher

| Funktion (GPIO) | ESP32-H2 | ESP32 | ESP32-S3 | ESP32-C6 |
| --- | --- | --- | --- | --- |
| SPI SCK / MOSI / MISO | 4 / 5 / 0 | 18 / 23 / 19 | 12 / 11 / 13 | 6 / 7 / 2 |
| Display CS / DC / RESET | 1 / 2 / 3 | 4 / 21 / 22 | 10 / 9 / 8 | 18 / 19 / 20 |
| Touch CS | 10 | 27 | 14 | 21 |
| RC522 CS / RST | 11 / 12 | 26 / 25 | 15 / 16 | 22 / 23 |
| AM312 OUT | 13 | 33 | 17 | 10 |
| DFPlayer RX (über 1 kΩ) | 14 | 32 | 18 | 11 |
| Kalibriertaste (BOOT, 3 s halten) | 9 | 0 | 0 | 9 |

Der ausführliche Plan für den ESP32-H2 liegt in `firmware/Anschlussplan.pdf`. Beide Displays haben dieselbe 14-polige Stiftleiste und werden gleich verkabelt.

Zeigt das 4,0"-Display Bildfehler, senke `RATE` in `tools/build.sh` von `16MHz` auf `8MHz`. Bei vertauschten oder negativen Farben helfen `color_order` und `invert_colors` in `firmware/esphome/common/base.yaml`.

Versorgung und Verdrahtung der Bauteile gelten für die WLAN-Boards genauso, nur die GPIO-Nummern unterscheiden sich. Andere Pins lassen sich am Anfang der jeweiligen `tuerpanel*.yaml` eintragen. Der ESP32-C3 hat für diese Belegung zu wenige freie Pins.

## Installation

### 1. SD-Karte

Die microSD-Karte (bis 32 GB) mit FAT32 formatieren und den Ordner `firmware/sd-karte/mp3` in das Hauptverzeichnis kopieren, sodass z. B. `/mp3/0001.mp3` entsteht. Ab Werk werden `0001.mp3` (Klingel), `0002.mp3` (Zutritt) und `0003.mp3` (Ablehnung) verwendet.

macOS legt versteckte `._`-Dateien an, die den DFPlayer stören können. Vor dem Auswerfen entfernen:

```sh
dot_clean -m /Volumes/KARTE
find /Volumes/KARTE -name '._*' -delete
```

Zum Testen ohne ESP32 den Pin IO_1 des DFPlayers kurz mit GND verbinden. Erklingt ein Ton, sind Karte, Versorgung und Lautsprecher in Ordnung.

### 2. Firmware flashen

Am einfachsten geht es mit dem [Browser-Installer](https://manuel833.github.io/tuerpanel/) in Chrome oder Edge. Du wählst die Displaygröße, den Chip erkennt er selbst. Er schreibt die Firmware per USB und lässt Schlüssel, PINs und Einstellungen erhalten, solange **Erase device** ausgeschaltet bleibt. Alternativ lässt sich der Installer lokal starten: die Datei `Tuerpanel-<Version>-installer.zip` aus dem [neuesten Release](https://github.com/manuel833/tuerpanel/releases/latest) entpacken, im entpackten Ordner den folgenden Befehl ausführen und `http://localhost:8000` öffnen:

```sh
python3 -m http.server 8000 --bind 127.0.0.1
```

Aus dem Projektordner geht es so:

```sh
python3 tools/release.py
python3 -m http.server 8000 --bind 127.0.0.1 --directory dist/site
```

Die Firmware liegt je Board und Displaygröße in einem eigenen Ordner:

```
firmware/
  ESP32-H2/   (ebenso ESP32/, ESP32-S3/, ESP32-C6/)
    2.8-Zoll/
    4.0-Zoll/
      Tuerpanel-ESP32-H2-4.0-Zoll-0.14.0-Neuinstallation.bin
      Tuerpanel-ESP32-H2-4.0-Zoll-0.14.0-Update.bin
```

Alternativ zum Installer die passende Datei `…-Neuinstallation.bin` an Adresse `0x0` flashen, zum Beispiel mit [ESPHome Web](https://web.esphome.io) oder:

```sh
esptool --chip esp32h2 write-flash 0x0 firmware/ESP32-H2/4.0-Zoll/Tuerpanel-ESP32-H2-4.0-Zoll-0.14.0-Neuinstallation.bin
```

Beim ersten Start die vier Punkte auf dem Display antippen, um den Touchscreen zu kalibrieren. Danach zeigt das Display die Schritte der Einrichtung und wartet, bis die Integration in Home Assistant antwortet. Dieser Bildschirm lässt sich nicht überspringen.

Für ein Update einer bestehenden Installation genügt `…-Update.bin`. Sie enthält nur das Programm und wird an Adresse `0x10000` geschrieben:

```sh
esptool --chip esp32h2 write-flash 0x10000 firmware/ESP32-H2/4.0-Zoll/Tuerpanel-ESP32-H2-4.0-Zoll-0.14.0-Update.bin
```

Jede Displaygröße speichert ihre eigene Kalibrierung. Beim ersten Start mit einer anderen Größe fragt das Gerät sie neu ab.

ESPHome Web erwartet immer die Datei für die Neuinstallation. Beim Zigbee-Modell ist ein Update über Funk nicht möglich, weil der ESP32-H2 kein WLAN hat und ESPHome keine Zigbee-Updates anbietet.

#### Updates über WLAN

Das WLAN-Modell wird per WLAN aktualisiert. Die Integration erkennt Board und Displaygröße des Geräts und sucht beim Start und danach alle 6 Stunden im [neuesten Release auf GitHub](https://github.com/manuel833/tuerpanel/releases) nach passender Firmware. **Nach Updates suchen** unter **Gerät → Firmware** startet die Suche sofort. Zusätzlich bringt jede Integration die Firmware ihrer eigenen Version mit.

Ist ein Update verfügbar, erscheint **Update installieren** in der Übersicht und unter **Gerät → Firmware**. Dasselbe Update bietet Home Assistant auch als Firmware-Update-Entität an. Installiert wird erst nach Bestätigung. Die heruntergeladene Datei wird vor der Übertragung mit der SHA-256-Prüfsumme, dem Board und der Displaygröße abgeglichen. Braucht eine neue Firmware eine neuere Integration, weist die Verwaltung darauf hin, zuerst die Integration zu aktualisieren. Mit **Update-Datei hochladen** lässt sich eine `…-Update.bin` von Hand einspielen.

Die Übertragung läuft über die verschlüsselte Verbindung zwischen Home Assistant und dem Gerät. Das Gerät prüft Prüfsumme, Modell und Displaygröße, bevor es umschaltet. Bricht die Übertragung ab oder startet die neue Firmware nicht, bleibt die bisherige aktiv. Schlüssel, PINs und Einstellungen bleiben erhalten. Ein Update beginnt nur, wenn das Gerät gerade nicht benutzt wird. Für ein anderes Display wird die Firmware per USB geflasht.

Unter **Gerät → Firmware** zeigt die Verwaltung das Board, die installierte Version und die Displaygröße. Das Board steht auch in der Übersicht und als Hardware in den Geräteinformationen von Home Assistant. Die Vorschau passt sich dieser Größe an. Die Integration arbeitet weiter mit älterer Firmware, die dasselbe Protokoll spricht. Die Funktionen aus 0.9.1 erscheinen erst, wenn auch das Gerät diese Version hat.

### 3. Verbinden

**Zigbee:** Das Anlernen in Zigbee2MQTT erlauben. Das Gerät meldet sich mit dem Modell `tuerpanel`.

**WLAN:** Die Zugangsdaten direkt nach der Installation im Browser-Installer eingeben. Alternativ das Handy mit dem WLAN `tuerpanel-…` verbinden, dessen Name und Passwort auf dem Display stehen, und dort das eigene WLAN auswählen. Öffnet sich die Seite nicht von selbst, im Browser `http://192.168.4.1` aufrufen. Jedes Gerät erzeugt dieses Passwort selbst. Die Einrichtungsseite gibt es auf Deutsch und Englisch. Sie richtet ausschließlich das WLAN ein, Firmware lässt sich darüber nicht aufspielen.

![Einrichtungsseite des Hotspots](docs/bilder/hotspot-seite.png)

#### Geschützter Hotspot bei WLAN-Ausfall

Ist das gespeicherte WLAN nach etwa einer Minute nicht erreichbar, öffnet das Gerät seinen Hotspot erneut und zeigt den Hinweis eine Minute lang an. Nach der Kopplung ist dieser Hotspot mit einem eigenen **Hotspot-Passwort** geschützt. Das Display zeigt dann nur noch den Namen des Hotspots und die Adresse `http://192.168.4.1`.

![Display bei der Ersteinrichtung, bei WLAN-Ausfall und nach der Freigabe mit der BOOT-Taste](docs/bilder/display-wlan.png)

- Das Passwort wird direkt nach der Kopplung festgelegt. Ohne Passwort lässt sich die Einrichtung nicht abschließen. Es hat 8 bis 63 Zeichen ohne Umlaute.
- Bei bereits gekoppelten Geräten fragt die Verwaltung nach dem Update auf 0.14.0 danach. Bis dahin bleibt der Hotspot ausgeschaltet.
- Ändern lässt sich das Passwort unter **Gerät → Hotspot-Passwort**. Es wird auf dem Gerät gespeichert. Home Assistant behält es nur so lange, bis das Gerät es übernommen hat.
- **Passwort vergessen:** Bei fehlendem WLAN die BOOT-Taste 10 Sekunden gedrückt halten. Das Display zeigt dann für 10 Minuten ein einmaliges Passwort. Das eigene Passwort bleibt gespeichert.
- Wird das Gerät in Home Assistant gelöscht, löscht es auch das Hotspot-Passwort und erzeugt ein neues für die Ersteinrichtung.

![Hotspot-Passwort in Home Assistant festlegen](docs/bilder/hotspot-passwort.png)

![Verwaltung mit Firmware, Board und Hotspot-Passwort](docs/bilder/verwaltung-geraet.png)

### 4. Integration

Den Ordner `custom_components/tuerpanel` nach `/config/custom_components/tuerpanel` kopieren (oder `tuerpanel.zip` aus dem Release dorthin entpacken) und Home Assistant (ab 2026.12) neu starten. Unter **Einstellungen → Geräte & Dienste → Integration hinzufügen** **Türpanel** wählen und anschließend **Türpanel** in der Seitenleiste öffnen. Die Seite ist nur für Administratoren sichtbar.

**WLAN-Modell koppeln:** Die Integration verbindet sich direkt mit dem Gerät. Die ESPHome-Integration wird dafür nicht benötigt. Das Gerät erscheint unter **Einstellungen → Geräte & Dienste** als gefundenes Türpanel. Fehlt es dort, die Integration **Türpanel** hinzufügen und die IP-Adresse eingeben. Beim Hinzufügen zeigt das Display einen sechsstelligen Kopplungscode, der in Home Assistant eingegeben wird. Anschließend wird das Hotspot-Passwort festgelegt. Jeder Versuch erhält einen neuen Code, nach mehreren Fehlversuchen muss man kurz warten.

Bei der Kopplung handeln Gerät und Integration einen gemeinsamen Schlüssel aus. Der Code selbst wird dabei nicht übertragen. Danach ist die gesamte Verbindung verschlüsselt (TCP-Port 47810), und das Gerät nimmt nur noch Befehle dieser Integration an.

- Wird das Gerät in Home Assistant gelöscht, während es erreichbar ist, hebt die Integration die Kopplung auf, das Hotspot-Passwort wird gelöscht und das Display zeigt wieder die Einrichtung.
- Um ein bereits gekoppeltes Gerät neu zu koppeln, bei bestehender WLAN-Verbindung die BOOT-Taste 10 Sekunden gedrückt halten, bis **Bereit zum Koppeln** erscheint. Die bisherige Kopplung gilt weiter, bis die neue abgeschlossen ist. Schlüssel und PINs bleiben erhalten.
- Ein WLAN-Gerät mit Firmware 0.11.0 einmal per USB auf 0.12.0 oder neuer aktualisieren und in Home Assistant über die Aufforderung zum erneuten Koppeln verbinden. Die Einstellungen in Home Assistant bleiben erhalten. Das alte ESPHome-Gerät kann danach gelöscht werden.

## Funktionen

### Benutzer

Bis zu 20 Plätze für **Home-Assistant-Konten**, **Personen** oder **Gäste**. Wird ein Konto deaktiviert oder gelöscht, ist auch der Zugang am Terminal gesperrt. Pro Benutzer einstellbar:

- Anzeigename, persönliche Begrüßung und eigener Begrüßungston
- Freigabe sowie getrennt erlaubte Anmeldung per RFID und PIN
- Zutrittsrecht und erlaubte Kanäle im Steuerungsmenü
- Wochentage, Zeitfenster (auch über Mitternacht), Ablaufdatum und eine Bedingung
- Eigene Aktionen und Benachrichtigungen bei Zutritt
- Befristete Freigabe für eine Anzahl an Zutritten und/oder eine Dauer. Danach wird der Benutzer automatisch gesperrt, auch über einen Neustart hinweg.
- **Schlüssel und PIN verlangen:** Nach dem Vorhalten des Schlüssels fragt das Gerät die PIN desselben Benutzers ab. Eine PIN allein reicht dann nicht. Die Anmeldung am Steuerungsmenü bleibt davon unberührt.

Insgesamt 50 RFID-Schlüssel lassen sich frei auf die Benutzer verteilen. Unter **Schlüssel** werden sie aufgelistet, benannt, einzeln gesperrt und gelöscht. Mit **Schlüssel identifizieren** zeigt die Verwaltung nach dem Vorhalten Name und Besitzer an, ohne Zutritt zu gewähren. Das Protokoll nennt den benutzten Schlüssel. Die Namen der Schlüssel liegen in Home Assistant, auf dem Terminal nur ein Prüfwert der Karte.

Die PIN hat 4 oder 6 Ziffern. Bei 4 Ziffern erscheint eine Warnung, weil sie leichter zu erraten ist. Sie kann direkt in der Verwaltung oder am Terminal eingegeben werden. Nur das Terminal speichert einen Prüfwert, die Integration speichert die PIN nicht. Am sichersten ist die Eingabe am Terminal.

> Beim WLAN-Modell geht die PIN direkt über die verschlüsselte Verbindung an das Gerät. Beim Zigbee-Modell wird sie über die Entität „Terminalantwort“ und MQTT übertragen. Sie kann dadurch im Verlauf von Home Assistant und in Zigbee2MQTT-Protokollen auftauchen. Schließe diese Entität vom Recorder aus oder gib die PIN am Terminal ein:
>
> ```yaml
> recorder:
>   exclude:
>     entities:
>       - number.tuerpanel_terminalantwort
> ```

Unter **Gerät → Sicherheit** ordnet **Tastenfeld mischen** die Ziffern bei jeder Eingabe neu an. **Längere Sperre bei Wiederholung** verdoppelt die Dauer jeder weiteren PIN-Sperre bis höchstens 24 Stunden. Ein erfolgreicher Zutritt per PIN, das Aufheben der Sperre in der Verwaltung oder 24 Stunden ohne weitere Sperre setzen sie zurück.

### Steuerung

Drei Kanäle schalten Lichter, Schalter, Helfer, Ventilatoren, Rollläden, Schlösser und Mediaplayer oder lösen Szenen, Skripte, Tasten und Automationen aus. Sind alle Kanäle oder die Licht-Taste ausgeblendet, füllt die PIN-Taste die ganze Breite. Optional öffnet sich das Menü erst nach Anmeldung und zeigt nur die freigegebenen Kanäle.

### Töne

Der DFPlayer Mini nimmt über seine serielle Schnittstelle nur Steuerbefehle an und kann keine Audiodateien empfangen. Deshalb liegt eine Bibliothek mit 112 Tönen einmalig auf der SD-Karte. In Home Assistant wählst du für jedes Ereignis einen Ton, hörst ihn im Browser oder am Terminal vor und stellst Lautstärke (allgemein oder je Funktion), Klangprofil ein. Für die Klingel wählst du, ob der Ton dauerhaft läuft, solange es klingelt, oder nur einmal beim Drücken erklingt. Für beide Arten lässt sich ein eigener Ton festlegen, die Lautstärke gilt gemeinsam. Die Schalter **Klingel stumm** und **Alle Töne stumm** schalten das Gerät stumm, ohne die eingestellten Lautstärken zu verändern.

Die Töne sind in der Auswahl und in der durchsuchbaren Liste nach Kategorien geordnet:

| Kategorie | Dateien | Anzahl |
| --- | --- | --- |
| Grundausstattung | 0001–0013 | 13 |
| Klingeln und Telefone | 0101–0110 | 10 |
| Tiergeräusche | 0121–0133 | 13 |
| Lustige Geräusche | 0141–0158 | 18 |
| Melodien und Erfolge | 0161–0177 | 17 |
| Signaltöne | 0181–0191 | 11 |
| Digital und Science-Fiction | 0201–0212 | 12 |
| Geräusche | 0221–0228 | 8 |
| Ansagen (Englisch) | 0241–0250 | 10 |

Ab `0101` stammen die Aufnahmen von Freesound, Kenney und OpenGameArt und stehen unter CC0 1.0. Herkunft und Urheber jeder Datei stehen in `firmware/sd-karte/QUELLEN.txt`. Bei einer bestehenden Installation die neuen Dateien in den Ordner `/mp3` auf der SD-Karte kopieren. Die Firmware muss dafür nicht aktualisiert werden.

Eigene Dateien kommen als `/mp3/0014.mp3` bis `0100.mp3` oder ab `0300.mp3` (bis 0999) auf die Karte und werden unter **Töne** benannt. Soll ein beliebiger Ton ohne SD-Karte erklingen, kann beim Klingeln zusätzlich eine Audiodatei auf Lautsprechern in Home Assistant abgespielt werden.

### Bewegungsmelder

Unter **Gerät** siehst du den Zustand des Melders und stellst ein, ob er aktiv ist, das Display weckt und welche Nachlaufzeit und Verzögerung gelten. Unter **Automationen** lassen sich Aktionen bei Bewegung hinterlegen.

### Anzeige

Alle Texte (bis 48 Zeichen), einschließlich eigener Meldungen außerhalb der Zugangszeiten, bei abgelaufenem oder gesperrtem Zugang und bei nicht erfüllter Bedingung, acht Farben, sichtbare Tasten, Zeiten, Abdunkelung und Sperrregeln sind anpassbar. Animationen begleiten den Start bis die Verbindung steht, Entsperren, Ablehnung, Prüfung, Klingeln und Anlernen. Für das Entsperren stehen drei Varianten zur Wahl. Beim Klingeln, bei der Prüfung und beim Anlernen zeigt ein Countdown die verbleibende Zeit. Lange Texte werden verkleinert oder umbrochen. Muss ein Text trotzdem gekürzt werden, weist die Vorschau darauf hin. Beim Wechsel der Ansicht werden nur geänderte Bildbereiche übertragen. Die Vorschau in Home Assistant verwendet denselben Renderer wie die Firmware und lässt sich bedienen. Dort gilt jede PIN mit 4 oder 6 Ziffern, das Ergebnis der Prüfung ist wählbar.

Unter **Übersicht** oder **Gerät** wählst du die **Ansicht der Startseite**. Neben der klassischen Ansicht gibt es eine große runde Klingel in der Mitte mit den Tasten für PIN und Licht darunter. Der Untertitel steht in beiden Ansichten unter dem Titel. Am unteren Rand zeigen animierte Pfeile mit dem **NFC-Hinweis** auf das Lesegerät unter dem Display. Unter **NFC-Pfeile** lassen sich die Pfeile anhalten oder ausblenden. Beides stellst du unter **Übersicht** oder **Gerät** ein und setzt Firmware 0.10.1 voraus. Ist **Zutritt per RFID-Schlüssel erlauben** aus, entfällt der Hinweis.

Optional zeigt die Startseite die Uhrzeit und das Wetter einer Wetter-Entität. Home Assistant überträgt beides alle 15 Minuten. Kommt drei Stunden lang kein neues Wetter an, blendet das Gerät es aus.

In der **Übersicht** lässt sich eine Nachricht mit Titel, Art (Hinweis, Erfolg, Warnung), Dauer bis zu einer Stunde und optionalem Ton auf das Display schicken. Wird das Gerät gerade bedient, erscheint sie danach. Ein Tippen schließt sie.

### Eigene Antworten auf das Klingeln

Unter **Automationen** lassen sich bis zu drei eigene Antworten mit Titel und Beschreibung anlegen, wahlweise als Zusage oder Absage. Sie erscheinen in der Übersicht, als Tasten-Entitäten und in der Benachrichtigung von `tuerpanel.notify_bell`. Android zeigt in einer Benachrichtigung höchstens drei Tasten.

### Sprache

Die Verwaltung, die Meldungen der Integration und die Vorlagen folgen der Sprache von Home Assistant. Außer Deutsch wird Englisch verwendet. Die Sprache des Displays stellst du unter **Gerät → Display** ein. Neue Einrichtungen übernehmen sie aus Home Assistant. Selbst geänderte Texte bleiben erhalten.

### Protokoll

Die letzten 500 Ereignisse lassen sich durchsuchen, nach Ereignis, Benutzer und Zeitraum filtern und als CSV exportieren.

Die Einstellungen bleiben auf dem Terminal gespeichert. Gehen bei der Übertragung über Zigbee Daten verloren, wird jeder Teil einzeln vom Gerät bestätigt.

### Verbindung

Die Kopfzeile der Verwaltung zeigt, ob das Gerät verbunden ist. Als verbunden gilt es erst, wenn es antwortet. Ohne Verbindung sendet die Integration keine Befehle und keine Einstellungen. Das Gerät sendet alle zwei Minuten ein Lebenszeichen. Meldet es sich wieder, werden gespeicherte Einstellungen automatisch übertragen. Firmware vor 0.7.0 sendet kein Lebenszeichen und wird deshalb alle fünf Minuten einmal angefragt.

### Automationen

- Ereignis-Entitäten **Zutritt** (`granted`, `denied`, `login`) und **Klingel**
- Sensor **Letzter Zutritt** und Verbindungssensor **Verbindung**
- Nur WLAN-Modell: Firmware-Update, Sensoren **Bewegung**, **Zutritt freigegeben** und **Klingeln aktiv** sowie Schalter **Kanal 1–3**
- Schalter **Freigabe Platz 1–6** und für jeden weiteren belegten Platz (Einschalten nur für Administratoren oder Automationen)
- Tasten zum Anlernen für die Plätze 1–6; alle Plätze sind über die Verwaltungsseite erreichbar
- Bus-Ereignis `tuerpanel_event`
- Regler **Lautstärke Klingel** und **Allgemeine Lautstärke**, Schalter **Klingel stumm** und **Alle Töne stumm**
- Auswahl **Ansicht der Startseite**
- Auswahl **Farbschema**. Eigene Farben bleiben als Auswahl erhalten, wenn eine Automation das Schema wechselt.
- Aktion `tuerpanel.play_sound` mit `track` (0 stoppt die Wiedergabe)
- Aktion `tuerpanel.answer_bell` mit `answer` (`coming`, `decline` oder `reply1` bis `reply3`)
- Aktion `tuerpanel.show_message` mit `message`, `title`, `duration`, `style` (`info`, `success`, `warning`) und `sound`. `tuerpanel.hide_message` schließt die Nachricht.
- Aktion `tuerpanel.notify_bell`: Benachrichtigung mit Tasten zum Antworten und optionalem Kamerabild. Die Tasten erscheinen nur in der Home-Assistant-App. `custom: false` lässt die eigenen Antworten weg.
- Aktion `tuerpanel.grant_limited_access` auf einem Schalter **Freigabe Platz …** mit `uses` und `duration`
- Verweigerte Zutritte enthalten im Attribut `denials_10min` die Zahl der Ablehnungen in den letzten 10 Minuten.

Zehn fertige Vorlagen legt die Integration unter `/config/blueprints/automation/tuerpanel/` ab. Sie erscheinen unter **Einstellungen → Automationen & Szenen → Vorlagen** mit dem Präfix „Türpanel“. Selbst geänderte oder gelöschte Vorlagen werden nicht überschrieben oder wiederhergestellt.

## Selbst anpassen

- `tools/catalog.py`: gemeinsame Quelle für Texte, Einstellungen und Tonnamen. Erzeugt `panel_config.h` und `catalog.json`. Die englischen Texte stehen in `tools/catalog_en.py`.
- `custom_components/tuerpanel/frontend/en.json` und `messages_en.json`: englische Übersetzung der Oberfläche und der Meldungen.
- `installer/`: Browser-Installer mit [ESP Web Tools](https://github.com/esphome/esp-web-tools) (Apache-2.0).
- `tools/grafik.py`: Hintergrund, Symbole und Schriften. `--small` erzeugt sie für das 2,8"-Display.
- `tools/sounds.py`: erzeugt die Töne 0001–0013 (numpy, ffmpeg).
- `tools/sound_sources.json`: Namen, Kategorien, Quellen und Lizenzen der Aufnahmen ab 0101. `tools/import_sounds.py ORDNER` bereitet sie aus den Originalen neu auf (numpy, ffmpeg).
- `firmware/esphome/tuerpanel.yaml` (Zigbee) und `tuerpanel-esp32*.yaml` (WLAN): Version und Pins je Modell.
- `firmware/esphome/common/`: gemeinsame Hardware- und Verbindungskonfiguration.
- `firmware/esphome/components/captive_portal/`: Einrichtungsseite des Hotspots.
- `custom_components/tuerpanel/releases.py`: Suche und Download von Firmware aus GitHub-Releases. `tools/release.py` erzeugt dafür die Datei `updates.json`.
- `firmware/esphome/link_zigbee.h`, `link_wifi.h`, `components/panel_link/` und `components/panel_ota/`: Übertragung, Kopplung und Updates über WLAN.
- `custom_components/tuerpanel/link.py`, `config_flow.py` und `update.py`: WLAN-Verbindung, Kopplung und Update-Entität in Home Assistant.
- `firmware/esphome/panel.h`: Ablauf, Animationen und DFPlayer-Ansteuerung.
- `custom_components/tuerpanel/`: Integration mit der Oberfläche `frontend/panel.js`.

Bauen mit ESPHome 2026.12.3 oder neuer:

```sh
sh tools/build.sh
```

Ohne Angabe entstehen alle Modelle für beide Displaygrößen. Einzelne lassen sich mit `sh tools/build.sh esp32s3 2.8` bauen (Modelle `h2`, `esp32`, `esp32s3`, `esp32c6`, Displays `4.0`, `2.8`). Die Update-Dateien der WLAN-Modelle legt das Skript zusätzlich in `custom_components/tuerpanel/firmware/` ab.

Nach Änderungen an der Darstellung die Vorschau neu bauen (`pip install ziglang`):

```sh
WASM_CXX="python3 -m ziglang c++" sh tools/build_preview.sh
```

Zur Fehlersuche protokolliert das Gerät über USB die empfangenen und gesendeten Werte unter `panel.link`.

Nur testen: `python3 tests/test_firmware.py` (beide Displaygrößen) und `python3 tests/test_model.py`.

Die Schriften Rubik und Caladea stehen unter der SIL Open Font License, siehe `tools/fonts`. Die aufgenommenen Töne stehen unter CC0 1.0, siehe `firmware/sd-karte/QUELLEN.txt`.

## Automatische Releases

Liegt das Projekt auf GitHub, testet und baut `.github/workflows/release.yml` bei jedem Pull Request und jedem Push auf `main` oder `master`. Gibt es für die eingetragene Version noch kein Release, wird `v<Version>` mit Firmware, Integration (`tuerpanel.zip`), Installer, SD-Karten-Inhalt, Anschlussplan und Prüfsummen veröffentlicht. Liegen alle Firmware-Dateien dieser Version bereits im Repository, wird nur getestet und verpackt. Für ein neues Release genügt es, die Version in allen `firmware/esphome/tuerpanel*.yaml` und `custom_components/tuerpanel/manifest.json` zu erhöhen.

Ist in den Repository-Einstellungen unter **Pages** als Quelle **GitHub Actions** gewählt, wird der Installer zusätzlich dort veröffentlicht. Hier ist das [der Webinstaller](https://manuel833.github.io/tuerpanel/).

## Hinweis

Dieses Projekt ist ein Bastelprojekt. UID-basierte Kartenprüfung und der numerische Antwortkanal ersetzen keine sichere Türsteuerung.
