# Türpanel 0.19.0: Technische Dokumentation

Hier stehen alle Einzelheiten zu Hardware, Funktionen und Automationen. Die einfache Anleitung für den Einstieg findest du in der [README](README.md).

[Alle Ansichten des Displays ansehen](screenshots/)

## Hardware

- ESP32-H2 SuperMini (Zigbee) oder ESP32, ESP32-S3 bzw. ESP32-C6 mit mindestens 4 MB Flash (WLAN)
- LAFVIN 4,0" SPI-TFT 320×480 (ST7796S) oder 2,8" SPI-TFT 240×320 (ILI9341), jeweils mit Touch (XPT2046) im Hochformat
- RFID-Leser RC522 (optional)
- Bewegungsmelder AM312 (optional)
- DFPlayer Mini mit microSD-Karte und passivem Lautsprecher (optional)
- bis zu sechs [eigene Bauteile](#eigene-bauteile-und-pin-belegung)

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

Versorgung und Verdrahtung der Bauteile gelten für die WLAN-Boards genauso, nur die GPIO-Nummern unterscheiden sich. Die Tabelle zeigt die Standardbelegung. Die Pins von RC522, AM312 und DFPlayer lassen sich in Home Assistant unter **Hardware** ändern. Der ESP32-C3 hat für diese Belegung zu wenige freie Pins.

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
      Tuerpanel-ESP32-H2-4.0-Zoll-0.19.0-Neuinstallation.bin
      Tuerpanel-ESP32-H2-4.0-Zoll-0.19.0-Update.bin
```

Alternativ zum Installer die passende Datei `…-Neuinstallation.bin` an Adresse `0x0` flashen, zum Beispiel mit [ESPHome Web](https://web.esphome.io) oder:

```sh
esptool --chip esp32h2 write-flash 0x0 firmware/ESP32-H2/4.0-Zoll/Tuerpanel-ESP32-H2-4.0-Zoll-0.19.0-Neuinstallation.bin
```

Beim ersten Start die vier Punkte auf dem Display antippen, um den Touchscreen zu kalibrieren. Danach zeigt das Display die Schritte der Einrichtung und wartet, bis die Integration in Home Assistant antwortet. Dieser Bildschirm lässt sich nicht überspringen.

Für ein Update einer bestehenden Installation genügt `…-Update.bin`. Sie enthält nur das Programm und wird an Adresse `0x10000` geschrieben:

```sh
esptool --chip esp32h2 write-flash 0x10000 firmware/ESP32-H2/4.0-Zoll/Tuerpanel-ESP32-H2-4.0-Zoll-0.19.0-Update.bin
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

Mit HACS das Repository `manuel833/tuerpanel` als Integration hinzufügen, **Türpanel** herunterladen und Home Assistant (ab 2026.12) neu starten. Ohne HACS den Ordner `custom_components/tuerpanel` nach `/config/custom_components/tuerpanel` kopieren oder `tuerpanel.zip` aus dem Release dorthin entpacken. Unter **Einstellungen → Geräte & Dienste → Integration hinzufügen** **Türpanel** wählen und anschließend **Türpanel** in der Seitenleiste öffnen. Die Seite ist nur für Administratoren sichtbar.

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
- Wochentage und bis zu neun Zeitfenster (auch über Mitternacht). Der Zutritt ist in jedem davon erlaubt.
- Start- und Ablaufdatum
- Bis zu neun Bedingungen, die alle oder von denen mindestens eine erfüllt sein müssen. Jede Bedingung lässt sich umkehren, etwa „ist ausgeschaltet“. Möglich sind auch Schlösser, Personen und Alarmanlagen. Bei Kalendern zählen auf Wunsch nur Termine, deren Titel einen bestimmten Text enthält. Ist der Zustand einer Entität unbekannt, gilt die Bedingung als nicht erfüllt.
- **Persönliche Nachricht:** erscheint nach der Begrüßung 20 Sekunden lang auf dem Display, wahlweise nur einmal oder bei jedem Zutritt
- Eigene Aktionen und Benachrichtigungen bei Zutritt
- Befristete Freigabe für eine Anzahl an Zutritten und/oder eine Dauer. Danach wird der Benutzer automatisch gesperrt, auch über einen Neustart hinweg.
- **Schlüssel und PIN verlangen:** Nach dem Vorhalten des Schlüssels fragt das Gerät die PIN desselben Benutzers ab. Eine PIN allein reicht dann nicht. Auf Wunsch gilt das ab Firmware 0.15.0 auch für das Steuerungsmenü. **Schlüssel und PIN für alle verlangen** in der Benutzerliste schaltet es für den Zutritt aller Benutzer ein, zum Beispiel nachts per Automation.

Insgesamt 50 RFID-Schlüssel lassen sich frei auf die Benutzer verteilen. Unter **Schlüssel** werden sie aufgelistet, benannt, einzeln gesperrt und gelöscht. Mit **Schlüssel identifizieren** zeigt die Verwaltung nach dem Vorhalten Name und Besitzer an, ohne Zutritt zu gewähren. Ab Firmware 0.14.1 meldet das Gerät, ob es bereit ist. Läuft dort gerade ein anderer Vorgang, etwa das Anlernen eines Schlüssels, zeigt die Verwaltung den Grund an und gibt die betroffenen Tasten wieder frei, sobald das Gerät zur Startseite zurückkehrt. Kurze Meldungen wie die Bestätigung nach dem Anlernen wartet die Integration selbst ab. Das Protokoll nennt den benutzten Schlüssel. Die Namen der Schlüssel liegen in Home Assistant, auf dem Terminal nur ein Prüfwert der Karte.

Ab Firmware 0.15.0 hat jeder Schlüssel den Bereich **Zugang und Besitzer**. Dort bekommt er einen eigenen Zugang mit Ziel, Aktionen, erlaubten Vorwahlen und Benachrichtigungen, genau wie ein weiterer Code. Außerdem lässt er sich ohne erneutes Anlernen an einen anderen Benutzer übertragen.

Die PIN hat 4 oder 6 Ziffern. Bei 4 Ziffern erscheint eine Warnung, weil sie leichter zu erraten ist. Sie kann direkt in der Verwaltung oder am Terminal eingegeben werden. Nur das Terminal speichert einen Prüfwert, die Integration speichert die PIN nicht. Am sichersten ist die Eingabe am Terminal.

**Einfache PINs ablehnen** unter **Gerät → Sicherheit** ist voreingestellt und verhindert neue PINs aus gleichen Ziffern, auf- oder absteigenden Folgen und Wiederholungen wie `1212` oder `123123`. Bereits gespeicherte PINs bleiben gültig.

> Beim WLAN-Modell geht die PIN direkt über die verschlüsselte Verbindung an das Gerät. Beim Zigbee-Modell wird sie über die Entität „Terminalantwort“ und MQTT übertragen. Sie kann dadurch im Verlauf von Home Assistant und in Zigbee2MQTT-Protokollen auftauchen. Schließe diese Entität vom Recorder aus oder gib die PIN am Terminal ein:
>
> ```yaml
> recorder:
>   exclude:
>     entities:
>       - number.tuerpanel_terminalantwort
> ```

Unter **Gerät → Sicherheit** ordnet **Tastenfeld mischen** die Ziffern bei jeder Eingabe neu an. **Längere Sperre bei Wiederholung** verdoppelt die Dauer jeder weiteren PIN-Sperre bis höchstens 24 Stunden. Ein erfolgreicher Zutritt per PIN, das Aufheben der Sperre in der Verwaltung oder 24 Stunden ohne weitere Sperre setzen sie zurück.

### Weitere Codes

Ab Firmware 0.14.0 kann jeder Benutzer neben seiner persönlichen PIN weitere Codes bekommen. Insgesamt stehen 20 Plätze zur Verfügung, frei auf alle Benutzer verteilt. Du legst sie beim jeweiligen Benutzer unter **Weitere Codes** an. Jeder Code hat einen Namen, eine eigene PIN mit 4 oder 6 Ziffern und bestimmt, was er auslöst:

- **Gewöhnlicher Zutritt:** die Aktionen unter **Automationen → Bei jedem gewährten Zutritt** und das Freigabesignal des Geräts
- eine **Vorwahl** mit deren Aktionen
- **Nur eigene Aktionen**

Zusätzlich lassen sich je Code eigene Aktionen, erlaubte Vorwahlen, ein Zeitfenster, ein Start- und Ablaufdatum, eine Anzahl verbleibender Zutritte, Benachrichtigungen und die Anmeldung am Steuerungsmenü festlegen. Nach dem letzten erlaubten Zutritt wird der Code gesperrt. Einzelne Codes lassen sich auch von Hand oder per Automation sperren. Die persönlichen Aktionen des Benutzers führt ein weiterer Code nicht aus.

Freigabe, Zugangszeiten, Bedingung, Benachrichtigungen und eine befristete Freigabe des Benutzers gelten auch für seine weiteren Codes. Solange für den Benutzer **Schlüssel und PIN verlangen** eingeschaltet ist, funktionieren sie nicht. Die PIN wird wie gewohnt nur als Prüfwert auf dem Gerät gespeichert. Die Sicherung enthält die Einstellungen der Codes, aber keine PINs.

Ein **stiller Alarmcode** verhält sich am Gerät genau wie die persönliche PIN des Benutzers. Im Hintergrund sendet er eine Warnung und führt seine stillen Aktionen aus, auch wenn der Zutritt verweigert wird. Im Protokoll und im Ereignis (`duress: true`) ist er erkennbar.

### Vorwahlen

Ab Firmware 0.14.0 wählt eine Ziffer vor der PIN aus, was geöffnet wird. Ist die 1 die Haustür und die 2 das Gartentor, tippst du zum Beispiel `2` und direkt danach deine PIN. Unter **Vorwahlen** lassen sich die Ziffern 0 bis 9 belegen, jeweils mit Name, Aktionen, berechtigten Benutzern, einer Bedingung und einem Ton. Eine neue Vorwahl ist zunächst für niemanden freigegeben.

Das Gerät erkennt die Vorwahl an der Länge der Eingabe (5 oder 7 Ziffern). Die PIN ohne Vorwahl öffnet weiterhin den gewöhnlichen Zutritt. Soll jemand nur Vorwahlen nutzen, schalte beim Benutzer **Gewöhnlicher Zutritt** aus. Das betrifft dann auch seine RFID-Schlüssel. Vorwahlen funktionieren auch mit **Schlüssel und PIN verlangen**.

Eine Vorwahl führt nur ihre eigenen Aktionen aus. Die allgemeinen und persönlichen Zutrittsaktionen sowie das Freigabesignal des Geräts bleiben aus. Nach der Freigabe zeigt das Display den Namen der Vorwahl. Optional listet **Vorwahlen bei der PIN-Eingabe anzeigen** die Vorwahlen vor der ersten Ziffer auf. Während der Eingabe bleibt auch die Vorwahl verdeckt. Wird eine Vorwahl entfernt, werden weitere Codes gesperrt, die sie auslösen.

Eine Vorwahl lässt sich vorübergehend sperren, ohne sie zu löschen.

**Auswahl nach der Anmeldung anzeigen** (ab Firmware 0.15.0) zeigt nach der PIN oder dem Schlüssel Tasten für alle erlaubten Zugänge. So lassen sich Vorwahlen auch mit einem Schlüssel nutzen. Die Auswahl gibt es je Benutzer, Code und Schlüssel. Wer trotzdem eine Vorwahl vor der PIN eingibt, überspringt sie.

### Freigabe per Bestätigung

Ab Firmware 0.15.0 wartet der Zutritt mit **Zutritt nur nach Bestätigung** bei einem Benutzer oder Code, bis jemand zustimmt. Unter **Automationen → Freigabe per Bestätigung** legst du die Empfänger und die Wartezeit (15 bis 120 Sekunden) fest. Die Tasten **Freigeben** und **Ablehnen** erscheinen in der Home-Assistant-App und in der Verwaltung. Am Gerät kann die wartende Person abbrechen. Nach der Zustimmung werden alle Regeln erneut geprüft.

### Aktionen

- **Impuls** schaltet ein Gerät für 1 bis 3600 Sekunden ein und danach wieder aus. Wird Home Assistant währenddessen neu gestartet, endet der Impuls beim Herunterfahren oder spätestens nach dem Neustart.
- **Verzögerung davor** wartet vor dieser und allen folgenden Aktionen.
- Alarmanlagen lassen sich unscharf oder in einem Modus scharf schalten. Ein dafür nötiger Code wird in Home Assistant gespeichert und ist in der Sicherung enthalten.
- **Vor der Freigabe auf die Aktionen warten** ist voreingestellt. Die Integration wartet bis zu 6 Sekunden auf die Aktionen. Schlägt die erste fehl oder ist ihr Gerät nicht erreichbar, meldet das Display einen Fehler und ein begrenzter Zugang wird nicht verbraucht. Spätere Fehler stehen im Protokoll und erscheinen ebenfalls auf dem Display. Die Empfänger für verweigerte Zutritte werden benachrichtigt.

### Steuerung

Bis zu neun Kanäle (vor Firmware 0.15.0 drei) schalten Lichter, Schalter, Helfer, Ventilatoren, Rollläden, Schlösser, Mediaplayer und Alarmanlagen oder lösen Szenen, Skripte, Tasten und Automationen aus. Das Menü zeigt drei Kanäle pro Seite. Bei einer Alarmanlage schaltet Einschalten scharf und Ausschalten unscharf. **Alles aus** lässt sie unverändert. Schütze das Menü in diesem Fall mit einer Anmeldung. Sind alle Kanäle oder die Licht-Taste ausgeblendet, füllt die PIN-Taste die ganze Breite. Optional öffnet sich das Menü erst nach Anmeldung und zeigt nur die freigegebenen Kanäle.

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

### Eigene Bauteile und Pin-Belegung

Ab Firmware 0.15.1 zeigt der Reiter **Hardware** ein Bild des Boards mit allen Pins. Dort lassen sich RFID-Leser, Bewegungsmelder und DFPlayer abschalten oder auf andere Pins legen. Die zugehörigen Einstellungen verschwinden dann aus der Oberfläche. Die Pins für Display und Touch bleiben fest.

Zusätzlich sind bis zu sechs eigene Bauteile möglich:

| Bauteil | Anschluss |
| --- | --- |
| Taster, auf Wunsch als Klingeltaste | zwischen Pin und GND |
| Tür- oder Fensterkontakt | Reedkontakt zwischen Pin und GND |
| Relais oder Schaltausgang, auch als Impuls bis 60 s | Relaismodul für 3,3 V am Eingang |
| Dimmbarer Ausgang (PWM) | einzelne LED mit Vorwiderstand, größere Lasten über ein MOSFET-Modul |
| Analoger Sensor (nicht auf dem ESP32-H2) | 0 bis 3,3 V, Anzeige in Prozent oder Volt |
| Temperatursensor DS18B20 | 3,3 V und 4,7 kΩ zwischen DATA und 3,3 V, ein Sensor je Pin |
| BME280, SHT3x, BH1750 | gemeinsamer I²C-Bus mit 3,3 V, je Typ bis zu zwei Sensoren |
| LED-Streifen WS2812 | bis zu zwei Streifen mit je 255 LEDs, Versorgung mit 5 V |

Die Oberfläche schlägt einen passenden Pin vor und lässt nur zulässige Kombinationen zu. Vor dem Übertragen stehen bisherige und neue Belegung nebeneinander. Das Gerät prüft die Belegung mit denselben Regeln und startet neu. Neu angeschlossene eigene Bauteile bleiben aus, bis die fertige Verkabelung bestätigt ist.

Jedes Bauteil wird zu einer Entität in Home Assistant. Ausgänge lassen sich mit einem der ersten drei Kanäle im Steuerungsmenü koppeln. Nach einem Neustart sind sie zunächst aus. Ein gekoppelter Ausgang übernimmt danach den Zustand seines Kanals. Die Belegung liegt auf dem Gerät, die Namen der Bauteile in Home Assistant. **Standardbelegung wiederherstellen** setzt alles zurück.

Auf dem ESP32-H2 SuperMini sind anfangs nur GPIO 23 und 24 frei. Weitere Pins werden frei, wenn Teile der Grundausstattung abgeschaltet sind.

### Anzeige

Alle Texte (bis 48 Zeichen), einschließlich eigener Meldungen außerhalb der Zugangszeiten, bei abgelaufenem oder gesperrtem Zugang und bei nicht erfüllter Bedingung, acht Farben, sichtbare Tasten, Zeiten, Abdunkelung und Sperrregeln sind anpassbar. Animationen begleiten den Start bis die Verbindung steht, Entsperren, Ablehnung, Prüfung, Klingeln und Anlernen. Für das Entsperren stehen drei Varianten zur Wahl. Beim Klingeln, bei der Prüfung und beim Anlernen zeigt ein Countdown die verbleibende Zeit. Lange Texte werden verkleinert oder umbrochen. Muss ein Text trotzdem gekürzt werden, weist die Vorschau darauf hin. Beim Wechsel der Ansicht werden nur geänderte Bildbereiche übertragen. Die Vorschau in Home Assistant verwendet denselben Renderer wie die Firmware und lässt sich bedienen. Dort gilt jede PIN mit 4 oder 6 Ziffern, das Ergebnis der Prüfung ist wählbar.

Unter **Übersicht** oder **Gerät** wählst du die **Ansicht der Startseite**. Neben der klassischen Ansicht gibt es eine große runde Klingel in der Mitte mit den Tasten für PIN und Licht darunter sowie ein [eigenes Raster](#eigenes-raster). Der Untertitel steht in beiden festen Ansichten unter dem Titel. Am unteren Rand zeigen animierte Pfeile mit dem **NFC-Hinweis** auf das Lesegerät unter dem Display. Unter **NFC-Pfeile** lassen sich die Pfeile anhalten oder ausblenden. Beides stellst du unter **Übersicht** oder **Gerät** ein und setzt Firmware 0.10.1 voraus. Ist **Zutritt per RFID-Schlüssel erlauben** aus, entfällt der Hinweis.

Optional zeigt die Startseite die Uhrzeit und das Wetter einer Wetter-Entität. Home Assistant überträgt beides alle 15 Minuten. Kommt drei Stunden lang kein neues Wetter an, blendet das Gerät es aus.

In der **Übersicht** lässt sich eine Nachricht mit Titel, Art (Hinweis, Erfolg, Warnung), Dauer bis zu einer Stunde und optionalem Ton auf das Display schicken. Wird das Gerät gerade bedient, erscheint sie danach. Ein Tippen schließt sie.

### Eigenes Raster

Ab Firmware 0.16.0 stellst du die Startseite unter **Startseite** selbst aus Kacheln zusammen. Wähle dafür **Eigenes Raster verwenden** oder **Eigenes Raster** als Ansicht der Startseite. Geräte mit älterer Firmware behalten die beiden festen Ansichten.

- **Anordnen:** Ziehe Kacheln mit der Maus oder dem Finger an ihren Platz. Mit der Tastatur verschieben die Pfeiltasten. Ein Tippen auf eine Kachel öffnet ihre Einstellungen, darunter die Größe (ein Feld, breit, hoch oder vier Felder), die runde Form und die Hervorhebung in der Akzentfarbe. Ein Tippen auf ein freies Feld legt fest, wo die nächste Kachel landet.
- **Rund:** Ab Firmware 0.18.0 lässt sich jede Kachel rund schalten. Ein Feld wird zum Kreis, breite und hohe Kacheln zu einer Kapselform. Geräte mit älterer Firmware zeigen die Kacheln weiter mit den bisherigen Ecken.
- **Winzig:** Ab Firmware 0.19.0 lassen sich Uhrzeit, Wetter und die Info-Kachel winzig schalten, schmal oder über beide Spalten. Die Angabe steht dann in einer schmalen Leiste, so klein wie Uhrzeit und Wetter auf der klassischen Startseite. Liegt in einer Zeile nur eine winzige Kachel, wird die Zeile flach und die übrigen Kacheln bekommen den Platz. Geräte mit älterer Firmware zeigen die Kachel in der normalen Größe.
- **Raster:** zwei Spalten und vier Zeilen, auf dem 4.0-Zoll-Display wahlweise fünf. Die Anordnung wird auf dem Gerät gespeichert. Unter den Kacheln bleibt Platz für den NFC-Hinweis.
- **Gerät schalten und Aktion auslösen:** Jede dieser Kacheln belegt einen Kanal aus der **Steuerung**. Ist das Gerät dort schon eingerichtet, nutzt die Kachel denselben Kanal. Name, Symbol und die Anzeige im Steuerungsmenü lassen sich an der Kachel einstellen. Kanäle, die mit einem Ausgang am Board gekoppelt sind, stehen unter **Gekoppelter Ausgang** zur Wahl.
- **Wert anzeigen:** zeigt den Zustand eines Sensors oder einer anderen Entität, zum Beispiel Temperatur, Türkontakt oder Anwesenheit. Über Zigbee wird ein Messwert höchstens einmal pro Minute übertragen, Zustände wie offen oder zu nach wenigen Sekunden. Über WLAN dauert es etwa zwei Sekunden.
- **Funktionen des Türpanels:** PIN-Taste, Steuerungsmenü, Klingel, Titel, Uhrzeit und Wetter.
- **Info:** Ab Firmware 0.17.0 lässt sich eine Kachel aus Uhrzeit, Datum und Wetter zusammensetzen. Mindestens ein Teil bleibt eingeschaltet. Das Wetter zeigt Symbol und Temperatur, das Datum Wochentag und Tag. Mehrere Info-Kacheln sind möglich. Home Assistant überträgt das Datum zusammen mit der Uhrzeit. Geräte mit älterer Firmware lassen die Kachel weg.
- Höchstens acht Kacheln schalten Geräte, lösen Aktionen aus oder zeigen Werte an.
- **PIN oder Schlüssel verlangen:** Die Kachel fragt vor dem Schalten nach einer Anmeldung. Bedienen darf nur, wer den Kanal in seinen Berechtigungen freigegeben hat. Das gilt auch im Steuerungsmenü, und ohne Anmeldung lässt **Alles aus** geschützte Kanäle unverändert. Bei weiteren Codes muss dafür **Anmeldung am Steuerungsmenü erlauben** eingeschaltet sein. Für Schlösser, Alarmanlagen, Sirenen sowie Garagen, Tore und Türen ist der Schutz voreingestellt, ebenso wenn das Steuerungsmenü eine Anmeldung verlangt.
- **Ausprobieren:** testet die Anordnung in der Vorschau, ohne etwas zu schalten.

### Klingeln

Die Benachrichtigung unter **Automationen → Wenn es klingelt** enthält in der Home-Assistant-App Tasten zum Antworten und auf Wunsch ein Kamerabild. Nach jedem Klingeln hält das Protokoll fest, ob und wie geantwortet wurde.

Unter **Automationen** lassen sich bis zu drei eigene Antworten mit Titel und Beschreibung anlegen, wahlweise als Zusage oder Absage. Sie erscheinen in der Übersicht, als Tasten-Entitäten und in der Benachrichtigung. Android zeigt in einer Benachrichtigung höchstens drei Tasten.

### Sprache

Die Verwaltung, die Meldungen der Integration und die Vorlagen folgen der Sprache von Home Assistant. Außer Deutsch wird Englisch verwendet. Die Sprache des Displays und die Drehung um 180° stellst du unter **Gerät → Display** ein. Die Drehung gilt für Bild und Touchscreen, ab Firmware 0.19.0. Neue Einrichtungen übernehmen sie aus Home Assistant. Selbst geänderte Texte bleiben erhalten.

### Protokoll

Die letzten 500 Ereignisse lassen sich durchsuchen, nach Ereignis, Benutzer und Zeitraum filtern und als CSV exportieren.

Die Einstellungen bleiben auf dem Terminal gespeichert. Gehen bei der Übertragung über Zigbee Daten verloren, wird jeder Teil einzeln vom Gerät bestätigt.

### Verbindung

Die Kopfzeile der Verwaltung zeigt, ob das Gerät verbunden ist. Als verbunden gilt es erst, wenn es antwortet. Ohne Verbindung sendet die Integration keine Befehle und keine Einstellungen. Das Gerät sendet alle zwei Minuten ein Lebenszeichen. Meldet es sich wieder, werden gespeicherte Einstellungen automatisch übertragen. Firmware vor 0.7.0 sendet kein Lebenszeichen und wird deshalb alle fünf Minuten einmal angefragt.

### Automationen

- Ereignis-Entitäten **Zutritt** (`granted`, `denied`, `login`, `requested`, `failed`) und **Klingel**
- Ereignis-Entität **Ergebnis des Klingelns** (`answered`, `missed`) mit `answer`, `answer_text`, `negative` und `waited` (Sekunden)
- Sensor **Letzter Zutritt** und Verbindungssensor **Verbindung**
- Nur WLAN-Modell: Firmware-Update, Sensoren **Bewegung**, **Zutritt freigegeben** und **Klingeln aktiv** sowie Schalter **Kanal 1–3**
- Schalter **Freigabe Platz 1–6** und für jeden weiteren belegten Platz (Einschalten nur für Administratoren oder Automationen)
- Schalter **Freigabe Code …** und **Freigabe Vorwahl …** für jeden eingerichteten Code und jede Vorwahl
- Schalter **Schlüssel und PIN für alle** (Ausschalten nur für Administratoren oder Automationen)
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
- Aktion `tuerpanel.set_two_factor` auf einem Schalter **Freigabe Platz …** mit `required`
- Aktion `tuerpanel.set_personal_message` auf einem Schalter **Freigabe Platz …** mit `message` und `once`. Eine leere Nachricht löscht sie.
- Weitere Attribute: `duress` (stiller Alarm), `approved` (bestätigt) sowie `entity` und `error` bei fehlgeschlagenen Aktionen
- Die Attribute `code_id` und `code` nennen den benutzten weiteren Code, `prefix` und `access` die Ziffer und den Namen der Vorwahl. Der Sensor **Letzter Zutritt** zeigt `code` und `access`. Automationen, die bei jedem `granted` die Tür öffnen, reagieren auch auf Vorwahlen und weitere Codes. Prüfe dort diese Attribute.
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
- `tools/hardware.py`: Pin-Tabellen der Boards. Sie müssen zu den Vorgaben in `tuerpanel*.yaml` passen. Regeln und Treiber stehen in `firmware/esphome/panel_hw.h`, `panel_io.h` und `custom_components/tuerpanel/hardware.py`.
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
