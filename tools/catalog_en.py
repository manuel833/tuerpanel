"""Englische Texte und Beschriftungen für tools/catalog.py."""

# key: (Beschriftung, Vorgabe) oder (Beschriftung, Titel, Beschreibung)
TEXTS = {
    "brand": ("Title", "Welcome"),
    "brand_sub": ("Subtitle", "Nice to have you here"),
    "nfc_hint": ("NFC hint", "Hold up your key"),
    "first_sub": ("Subtitle before setup", "Set up in Home Assistant"),
    "btn_pin": ("Label of the PIN button", "PIN"),
    "btn_light": ("Label of the light button", "Light"),
    "btn_bell": ("Label of the bell button", "Ring"),
    "next": ("Hint for closing a message", "Continue"),
    "welcome": ("Greeting after access is granted", "Welcome!"),
    "welcome_sub": ("Subtitle of the greeting", "Access granted"),
    "checking": ("Checking permission", "Checking", "Your permission is being checked."),
    "denied": ("Unknown key", "Unknown key", "This key is not registered."),
    "noaccess": ("Access denied", "No access", "You do not have permission right now."),
    "noha": ("Home Assistant does not respond", "No connection", "Home Assistant is not responding."),
    "badpin": ("Wrong PIN", "Wrong PIN", "Please try again."),
    "locked": ("PIN entry locked", "PIN locked", "Please wait a moment or use your key."),
    "wait": ("PIN is being processed", "One moment", "Your PIN is being processed."),
    "ring": ("Doorbell ringing", "Ringing …", "Please wait for an answer."),
    "coming": ("Accepted", "Be right there!", "Please wait a moment."),
    "decline": ("Declined", "Sorry, not now", "Please try again later."),
    "missed": ("No answer", "No answer", "Please try again later."),
    "lights": ("Title of the control menu", "Light"),
    "alloff": ("Label of the “All off” button", "All off"),
    "nolights": ("Hint for an empty menu", "No devices available"),
    "triggered": ("Feedback after triggering", "Triggered"),
    "login_hint": ("Title of the menu login", "PIN or NFC"),
    "h_enter": ("Title of the PIN entry", "Enter PIN"),
    "h_pinset": ("Title when setting a PIN", "New PIN"),
    "h_pinrepeat": ("Title when repeating the PIN", "Repeat PIN"),
    "mismatch": ("PINs do not match", "PINs differ", "Please set the PIN again."),
    "pinsaved": ("PIN saved", "PIN saved", "You can now sign in with this PIN."),
    "pintaken": ("PIN already taken", "PIN taken", "Please choose another PIN."),
    "h_enroll": ("Title when adding a key", "Key"),
    "scan": ("Add key", "Add key", "Hold the key to the reader."),
    "stored": ("Key saved", "Key {n}", "The key has been saved."),
    "same": ("Key already known", "Already known", "This key is already registered."),
    "offline": ("Reader fault", "Reader fault", "Please check the wiring of the reader."),
    "slot": ("Fallback name for unnamed users", "Slot {n}"),
    "notset": ("Not set up yet", "Not set up", "Please set up access in Home Assistant."),
    "fault": ("Critical error", "Device error", "Please restart the device."),
    "calibrate": ("Calibrate touchscreen", "Calibrate touch", "Tap each point with the stylus."),
    "calerror": ("Calibration failed", "Once more", "Please hit the points as precisely as you can."),
    "timeout": ("Timeout", "Timed out", "That took too long. Please try again."),
    "outtime": ("Outside access hours", "Outside hours", "Outside your access hours!"),
    "expired": ("Access expired", "Access expired", "Your access is no longer valid."),
    "disabled": ("User blocked", "Access blocked", "Your access is currently blocked."),
    "condition": ("Condition not met", "No access now", "Access is not possible at the moment."),
    "ident": ("Identify key", "Check key", "Hold the key to the reader."),
    "identok": ("Key identified", "Key recognized", "This key belongs to:"),
    "tagfull": ("Key storage full", "Storage full", "Please delete another key first."),
    "login_sub": ("Hint for the menu login", "Enter PIN or hold up NFC"),
    "boot": ("Startup animation", "Starting", "Connecting to Zigbee …"),
    "boot_ok": ("Startup animation · Connected", "Connected"),
    "boot_skip": ("Startup animation · Skip hint", "Tap to skip"),
    "pinshort": ("Warning for a 4-digit PIN", "4 digits are less secure"),
    "twofa": ("Title of the PIN prompt after the key", "Confirm with PIN"),
    "twofa_sub": ("Hint for the PIN prompt after the key", "Key recognized. Now enter your PIN."),
    "reply1": ("Custom answer 1", "One moment", "I'll be with you in a few minutes."),
    "reply2": ("Custom answer 2", "Leave the parcel", "Please leave the parcel at the door."),
    "reply3": ("Custom answer 3", "Come to the back", "Please come around to the garden."),
    "noprefix": ("Prefix not allowed", "Not allowed", "This option is not enabled for you."),
    "failed": ("Action failed", "Failed", "The action could not be carried out."),
    "approve": ("Waiting for approval", "Approval requested", "Please wait until someone confirms your access."),
    "refused": ("Approval declined", "Declined", "Your request was declined."),
    "noanswer": ("Approval not answered", "No answer", "Nobody confirmed your request in time."),
    "choose": ("Title of the selection after login", "Please choose"),
    "choose_main": ("Regular access in the selection", "Access"),
    "choose_own": ("Own actions in the selection", "My actions"),
    "early": ("Access not valid yet", "Not valid yet", "Your access starts on a later day."),
    "weakpin": ("PIN too simple", "PIN too simple", "Please choose a PIN that is harder to guess."),
    "msg": ("Default title for messages", "Message"),
}

GROUPS = {"Startseite": "Home screen", "Begrüßung und Zutritt": "Greeting and access", "Klingel": "Doorbell",
          "Steuerung": "Controls", "PIN und Schlüssel": "PIN and keys", "System": "System",
          "Zutrittsbeschränkungen": "Access restrictions", "Farben": "Colors", "Zeiten": "Timing",
          "Display": "Display", "Bewegungsmelder": "Motion sensor", "Animationen": "Animations",
          "Sicherheit": "Security", "Ton": "Sound", "intern": "intern"}

ICONS = ["Lamp", "Socket", "Door", "Garage", "Scene", "Music", "Fan", "Lock", "House", "Play"]
SOUNDS = ["Playful", "Confirmation", "Rejection", "Ding-dong", "Westminster", "Marimba", "Classic bell",
          "Soft gong", "Retro", "Christmas bells", "Bright success", "Low error", "Click"]

# key: (Beschriftung, Hinweis oder Auswahl)
SETTINGS = {
    "show_pin": ("Show PIN button",),
    "show_light": ("Show light button", "Without the light button, the PIN button uses the full width."),
    "show_bell": ("Show bell button",),
    "show_sky": ("Show background image",),
    "show_alloff": ("Show “All off” button",),
    "light_login": ("Require login for the control menu", "The menu only opens after entering a PIN or with a key."),
    "col_bg": ("Background",), "col_card": ("Buttons and surfaces",), "col_accent": ("Accent color",),
    "col_on_accent": ("Text on accent color",), "col_text": ("Text",), "col_muted": ("Secondary text",),
    "col_ok": ("Success messages",), "col_err": ("Error messages",),
    "notice_s": ("Display time of messages",), "welcome_s": ("Display time of the greeting",),
    "menu_s": ("Return to home screen after", "Applies to PIN entry, the control menu and adding keys."),
    "request_s": ("Maximum wait for Home Assistant",), "pulse_s": ("Duration of the unlock signal",),
    "dim_level": ("Dimming strength", ["Light (50% brightness)", "Medium (25% brightness)", "Strong (12% brightness)", "Display black"]),
    "motion_wake": ("Wake display on motion",),
    "animate": ("Use animations",),
    "unlock_anim": ("Unlock animation", ["Opening lock", "Check mark", "Wave"]),
    "attempts": ("Failed attempts before PIN lockout",), "lock_s": ("Duration of PIN lockout",),
    "rfid_on": ("Allow access with RFID key",),
    "volume": ("General volume", "Applies to all sounds without their own volume. At 0% they stay silent."),
    "eq": ("Sound profile", ["Normal", "Pop", "Rock", "Jazz", "Classic", "Bass"]),
    "ring_loop": ("Playback", ["Once when pressed", "Continuously while ringing"]),
    "track_once": ("Sound when pressed",),
    "track_ring": ("Ringtone",), "track_ok": ("Access granted",), "track_err": ("Access denied",),
    "track_coming": ("Accepted after ringing",), "track_decline": ("Declined or no answer",),
    "track_key": ("Key tone during PIN entry",),
    "motion_on": ("Use motion sensor", "When off, neither the display nor Home Assistant reacts to motion."),
    "motion_hold": ("Hold time", "How long motion stays active after the last detection."),
    "motion_delay": ("Delay", "Motion only counts after the sensor has been triggered continuously for this long."),
    "boot_s": ("Show startup animation at most", "The animation ends once connected. 0 turns it off. First-time setup is always shown."),
    "layout": ("Home screen layout", ["Classic", "Large round bell", "Custom grid"]),
    "prefix_hint": ("Show prefixes during PIN entry", "Before the first digit, the prefixes and their names appear above the keypad. Anyone who opens PIN entry can see them."),
    "strong_pin": ("Reject simple PINs", "New PINs such as 1111, 1234, 1212 or 123123 are not accepted. Existing PINs remain valid."),
    "show_clock": ("Show clock",),
    "nfc_anim": ("NFC arrows", ["Animated", "No animation", "Hidden"]),
    "scramble": ("Shuffle keypad", "The digits are rearranged for every entry."),
    "escalate": ("Longer lockout on repetition", "Each further lockout lasts twice as long, up to 24 hours."),
    "lang": ("Device language", ["Deutsch", "English"]),
    "rotate_180": ("Rotate display by 180°", "Rotates the image and the touchscreen. Useful when the display is mounted upside down."),
    "reply1_neg": ("Custom answer 1 is a refusal",),
    "reply2_neg": ("Custom answer 2 is a refusal",),
    "reply3_neg": ("Custom answer 3 is a refusal",),
}


def text(key):
    if key in TEXTS:
        v = TEXTS[key]
        return (v[0] + " · Title", v[1]) if len(v) == 3 else v
    v = TEXTS[key[:-2]]
    return v[0] + " · Description", v[2]


def setting(st):
    key = st["key"]
    if st["group"] == "intern":
        return {"label": st["label"]}
    if key.startswith("vol_"):
        return {"label": "Volume: " + SETTINGS[key.replace("vol_", "track_")][0]}
    v = SETTINGS[key]
    out = {"label": v[0]}
    if st["type"] == "select":
        assert len(v[1]) == len(st["options"]), key
        out["options"] = v[1]
    elif st.get("hint"):
        out["hint"] = v[1]
    return out
