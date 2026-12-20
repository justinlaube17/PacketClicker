"""Menü, Einstellungen und Dialoge. Die Rechtecke gelten auch für Eingaben."""

import textwrap
from functools import lru_cache
from pathlib import Path

import pygame
from pygame import Rect

from packet_art import (
    BG,
    BORDER,
    CYAN_C,
    DIM,
    GOLD,
    GREEN_C,
    INK,
    INK_MUTE,
    PANEL,
    PANEL_HL,
    RED_C,
    RFC_COL,
    WHITE,
    asset,
    draw_city,
    logo,
    mix,
)
from packet_content import (
    ACHIEVEMENTS,
    EVENTS,
    FPS_LIMITS,
    RESEARCH,
    RESOLUTIONS,
    RFC_SHOP,
    UPGRADES,
    fmt,
    fmt_dur,
)

MENU = {
    "start": Rect(98, 318, 330, 58),
    "training": Rect(98, 392, 330, 48),
    "settings": Rect(98, 450, 330, 48),
    "stats": Rect(98, 508, 330, 48),
    "exit": Rect(98, 566, 330, 48),
    "music": Rect(98, 644, 42, 42),
    "sfx": Rect(150, 644, 42, 42),
}

SETTINGS = {
    "fullscreen": Rect(710, 167, 180, 39),
    "resolution": Rect(710, 219, 180, 39),
    "fps": Rect(710, 271, 180, 39),
    "motion": Rect(710, 323, 180, 39),
    "music": Rect(635, 415, 42, 40),
    "music_volume": Rect(694, 415, 141, 40),
    "sfx": Rect(635, 468, 42, 40),
    "sfx_volume": Rect(694, 468, 141, 40),
    "credits": Rect(750, 99, 140, 37),
    "back": Rect(394, 558, 496, 48),
}
CREDITS_BACK = Rect(887, 73, 137, 40)
CREDITS_PREV = Rect(258, 612, 147, 38)
CREDITS_NEXT = Rect(875, 612, 147, 38)
STATS_BACK = Rect(887, 83, 159, 40)
CONFIRM_CANCEL = Rect(401, 426, 221, 48)
CONFIRM_OK = Rect(648, 426, 231, 48)
INTRO_OK = Rect(493, 491, 294, 52)
MESSAGE_OK = Rect(504, 441, 272, 50)
HELP_OK = Rect(504, 581, 272, 50)
RFC_CLOSE = Rect(847, 136, 40, 40)
RFC_ROWS = [Rect(398, 200 + 116 * i, 484, 100) for i in range(len(RFC_SHOP))]
EVENT_OPTIONS = [Rect(346, 339 + i * 89, 588, 76) for i in range(2)]
DEBUG = [Rect(452, 152 + i * 42, 376, 36) for i in range(len(EVENTS) + 3)]


def icon_button(c, rect, key, muted=False, color=CYAN_C):
    hover = c.hover(rect)
    c.panel(rect, PANEL_HL if hover else PANEL, color if hover else BORDER, 10)
    c.icon(key, 20, INK_MUTE if muted else color if hover else WHITE, *rect.center)
    if muted:
        c.line(RED_C, (rect.x + 10, rect.bottom - 10), (rect.right - 10, rect.y + 10), 2)


def draw_menu(c, game):
    draw_city(c)
    logo(c, 89, 92, True)
    c.text("Vom ersten Hub zum globalen Netzwerk", 16, DIM, 99, 283)
    start = "Weiterspielen" if game.has_started else "Spiel starten"
    for key, icon, name in (
        ("start", "play", start),
        ("training", "bolt", "Minispiel-Training"),
        ("settings", "settings", "Einstellungen"),
        ("stats", "trophy", "Statistik & Erfolge"),
        ("exit", "exit", "Beenden"),
    ):
        r = MENU[key]
        active = key == "start"
        if key == game.menu_focus and c.enabled:
            c.panel(r.inflate(10, 10), None, WHITE, 13, 2)
        c.button(r, name, icon, solid=active, align_left=True, size=20 if active else 17)
        if active:
            c.icon("arrow", 21, INK, r.right - 30, r.centery)
    icon_button(c, MENU["music"], "music", game.music_muted or not game.music_volume)
    icon_button(c, MENU["sfx"], "sound", game.sfx_muted or not game.sfx_volume)
    if game.save_notice:
        c.panel((91, 13, 623, 36), (43, 34, 32), GOLD, 8)
        c.text(game.save_notice, 14, GOLD, 105, 31, bold=True, max_w=591)
    if game.has_started:
        c.text(
            f"AS {64512 + game.prestige}   ·   {fmt(game.packets)} Pakete",
            13,
            DIM,
            215,
            665,
            max_w=256,
        )
    if c.enabled:
        for key, desc in (("music", "Musik"), ("sfx", "Soundeffekte")):
            if MENU[key].collidepoint(c.mouse):
                c.text(desc, 12, WHITE, MENU[key].centerx, 702, "center", True)


def _sheet(c, rect):
    c.dim(182)
    c.panel(rect.move(0, 7), (3, 7, 17), None, 18)
    c.fade(rect, (18, 35, 62), (10, 20, 40), 18)
    c.panel(rect, None, (56, 83, 122), 18)


def setting_hitbox(key):
    rect = SETTINGS[key]
    return rect.inflate(18, 0) if key.endswith("_volume") else rect


def draw_settings(c, game):
    draw_city(c)
    _sheet(c, Rect(358, 71, 564, 570))
    c.icon("settings", 29, CYAN_C, 409, 117)
    c.text("Einstellungen", 27, WHITE, 440, 117, bold=True)
    c.button(SETTINGS["credits"], "Credits", "rfc")
    c.line(BORDER, (394, 149), (890, 149))
    w, h = RESOLUTIONS[game.res_idx]
    rows = (
        ("fullscreen", "Vollbild", game.fullscreen),
        ("resolution", "Auflösung", f"{w} × {h}"),
        ("fps", "Bildrate", str(FPS_LIMITS[game.fps_idx] or "Unbegrenzt")),
        ("motion", "Bewegung reduzieren", game.reduced_motion),
    )
    for key, label, value in rows:
        rect = SETTINGS[key]
        c.text(label, 16, WHITE, 394, rect.centery, bold=True)
        hover = c.hover(rect)
        if isinstance(value, bool):
            col = CYAN_C if value else INK_MUTE
            c.panel(
                (837, rect.y + 6, 53, 27), col if value else PANEL_HL, WHITE if hover else col, 14
            )
            c.circle(INK if value else WHITE, 876 if value else 850, rect.centery, 9)
            c.text("An" if value else "Aus", 14, col, 823, rect.centery, "midright", True)
        else:
            c.panel(rect, PANEL_HL if hover else BG, CYAN_C if hover else BORDER, 8)
            c.text(value, 15, WHITE, rect.centerx, rect.centery, "center", True, 128)
            c.text("‹", 22, CYAN_C, rect.x + 16, rect.centery - 2, "center", True)
            c.text("›", 22, CYAN_C, rect.right - 16, rect.centery - 2, "center", True)
    c.line(BORDER, (394, 389), (890, 389))
    for key, name, icon in (("music", "Musik", "music"), ("sfx", "Soundeffekte", "sound")):
        ctrl = SETTINGS[key + "_volume"]
        value = getattr(game, key + "_volume")
        muted = getattr(game, key + "_muted")
        c.text(name, 16, WHITE, 394, ctrl.centery, bold=True)
        icon_button(c, SETTINGS[key], icon, muted or not value)
        col = INK_MUTE if muted else CYAN_C
        c.bar((ctrl.x, ctrl.centery - 3, ctrl.w, 6), value / 100, col)
        x = ctrl.left + value / 100 * ctrl.w
        c.circle(
            WHITE
            if c.hover(setting_hitbox(key + "_volume")) or game.dragging == key + "_volume"
            else col,
            x,
            ctrl.centery,
            8,
        )
        c.text(f"{value} %", 13, DIM if muted else WHITE, 892, ctrl.centery, "midright", True)
    c.button(SETTINGS["back"], "Zurück", "back", solid=True, size=16)
    if game.save_notice:
        c.text(game.save_notice, 13, GOLD, 640, 531, "center")


@lru_cache(maxsize=1)
def credit_pages():
    """Zeigt auch in einem Ein-Datei-Build die mitgelieferten Herkunftsangaben."""
    credits = Path(asset("assets/CREDITS.txt")).read_text(encoding="utf-8").splitlines()
    license_text = Path(asset("FONT_LICENSE.txt")).read_text(encoding="utf-8")
    lines = []
    for line in license_text.splitlines():
        lines.extend(textwrap.wrap(line, width=82) or [""])
    return [[s for s in credits[1:] if s], *(lines[i : i + 23] for i in range(0, len(lines), 23))]


def draw_credits(c, page):
    draw_city(c)
    _sheet(c, Rect(222, 42, 836, 636))
    pages = credit_pages()
    c.icon("rfc", 28, CYAN_C, 272, 93)
    c.text("Schriftlizenzen" if page else "Credits", 26, WHITE, 300, 93, bold=True)
    c.button(CREDITS_BACK, "Zurück", "back", size=15)
    c.line(BORDER, (258, 130), (1022, 130))
    y = 154
    for line in pages[page]:
        if not page and line in ("Musik", "Illustrationen und Karte", "Schriften"):
            if y > 154:
                y += 14
            c.text(line, 17, CYAN_C, 258, y, bold=True)
            y += 25
        else:
            color = DIM if line.startswith("https://") else WHITE
            c.text(line, 14 if page else 15, color, 258, y, max_w=760)
            y += 19 if page else 20
    c.line(BORDER, (258, 597), (1022, 597))
    if page:
        c.button(CREDITS_PREV, "Vorherige", "back")
    c.text(f"Seite {page + 1} von {len(pages)}", 14, DIM, 640, 631, "center")
    if page < len(pages) - 1:
        c.button(CREDITS_NEXT, "Weiter" if page else "Lizenzen", "arrow")


def stats_values(game):
    return (
        ("Pakete in diesem Lauf", fmt(game.total_packets)),
        ("Klicks", fmt(game.total_clicks)),
        ("Aktive Geräte", str(sum(game.owned.values()))),
        (
            "Hardwaretypen",
            f"{sum(bool(game.owned.get(u['id'])) for u in UPGRADES)} / {len(UPGRADES)}",
        ),
        ("Aufträge geliefert", str(game.contract.completed)),
        ("Minispiele gewonnen", str(game.minigames_won)),
        ("TCP-Handshakes", str(game.hs_success)),
        ("Beste Serie", str(game.best_combo)),
        ("Netzwerkereignisse", str(game.events_seen)),
        ("Forschungen", f"{len(game.research_done)} / {len(RESEARCH)}"),
        ("Prestige", f"{game.prestige}   ×{fmt(game.prestige_mult)}"),
        ("Aktive Spielzeit", fmt_dur(game.play_secs)),
    )


def achievement_row(c, game, a, r):
    unlocked = a["id"] in game.achievements
    col = GOLD if unlocked else INK_MUTE
    c.icon("trophy" if unlocked else "lock", 16, col, r.x + 10, r.centery)
    c.text(a["name"], 13, col if unlocked else DIM, r.x + 27, r.centery, bold=True, max_w=173)
    c.text(
        a["desc"], 12, WHITE if unlocked else DIM, r.right, r.centery, "midright", max_w=r.w - 210
    )


def draw_stats(c, game):
    draw_city(c)
    _sheet(c, Rect(197, 50, 886, 620))
    c.icon("stats", 28, CYAN_C, 242, 103)
    c.text("Statistik & Erfolge", 27, WHITE, 277, 103, bold=True)
    c.button(STATS_BACK, "Zurück", "back", size=15)
    c.line(BORDER, (233, 143), (1046, 143))
    c.line(BORDER, (515, 169), (515, 632))
    c.text("Dein Netzwerk", 18, CYAN_C, 234, 184, bold=True)
    for i, (name, value) in enumerate(stats_values(game)):
        y = 229 + i * 35
        c.text(name, 13, DIM, 234, y)
        c.text(value, 14, WHITE, 487, y, "midright", True, 99)
    c.text("Erfolge", 18, GOLD, 541, 184, bold=True)
    c.text(f"{len(game.achievements)} / {len(ACHIEVEMENTS)}", 15, GOLD, 1046, 184, "midright", True)
    for i, achievement in enumerate(ACHIEVEMENTS):
        achievement_row(c, game, achievement, Rect(540, 212 + 28 * i, 506, 28))


def draw_intro(c):
    _sheet(c, Rect(316, 134, 648, 453))
    c.text("Deine erste Verbindung", 28, WHITE, 640, 182, "center", True)
    c.text("So bringst du dein Netzwerk online", 16, DIM, 640, 221, "center")
    guidance = (
        ("packet", "Sende 12 Pakete", "Klicke auf den Würfel oder drücke die Leertaste."),
        ("route", "Hol dir die Prämie", "Für die Route nach Ashburn gibt es 38 Pakete extra."),
        (
            "hardware",
            "Richte deinen Hub ein",
            "Verbinde die Kabel und kaufe den Hub für 50 Pakete.",
        ),
    )
    for i, (icon, title, note) in enumerate(guidance):
        y = 280 + 73 * i
        c.panel((357, y - 16, 51, 51), PANEL_HL, BORDER, 12)
        c.icon(icon, 26, CYAN_C, 383, y + 9)
        c.text(title, 17, WHITE, 429, y - 2, bold=True)
        c.text(note, 14, DIM, 429, y + 22, max_w=490)
    c.button(INTRO_OK, "Netzwerk starten", "play", solid=True, size=17)


def draw_help(c):
    _sheet(c, Rect(277, 59, 726, 602))
    c.icon("help", 29, CYAN_C, 330, 108)
    c.text("Spielhilfe", 27, WHITE, 359, 108, bold=True)
    c.text("Esc schließt dieses Fenster", 13, DIM, 964, 109, "midright")
    rows = (
        ("cursor", "Leertaste", "Klicke den Würfel an, um Pakete zu senden."),
        ("route", "E", "Hol die Prämie ab. Jeder fünfte Auftrag zahlt doppelt."),
        (
            "hardware",
            "↑ ↓   +   Enter",
            "Wähle ein Gerät. Enter startet das Minispiel oder kauft es.",
        ),
        ("packet", "← →", "Ändere die Kaufmenge, bis hin zum Maximum."),
        ("research", "Tab", "Wechsle die Ansicht. Eine Firewall öffnet die Forschung."),
        ("bolt", "F", "Triff beim Handshake alle drei Pakete in der grünen Zone."),
        ("terminal", "L", "Wechsle zwischen Datenverkehr und Protokoll."),
        ("prestige", "P", "Steige auf. Strg + Enter bestätigt den Neustart."),
    )
    for i, (icon, key, note) in enumerate(rows):
        y = 172 + i * 50
        c.line(BORDER, (315, y - 25), (965, y - 25))
        c.icon(icon, 19, CYAN_C, 330, y)
        c.panel((355, y - 15, 126, 30), BG, BORDER, 7)
        c.text(key, 14, CYAN_C, 418, y, "center", True, 110)
        c.text(note, 15, WHITE, 501, y, max_w=461)
    c.button(HELP_OK, "Weiter", "arrow", solid=True, size=16)


def draw_message(c, game, what):
    if what == "help":
        draw_help(c)
        return
    _sheet(c, Rect(331, 171, 618, 375))
    if what == "offline":
        c.icon("clock", 42, CYAN_C, 640, 226)
        title, color = "Willkommen zurück", CYAN_C
        info = f"Dein Netzwerk war {fmt_dur(game.offline_secs)} für dich aktiv."
        value = f"+{fmt(game.offline_gain)} Pakete"
        if game.offline_rfc > 0:
            value += f"    +{fmt(game.offline_rfc)} RFC"
        note = "Bereits gutgeschrieben. Es zählen bis zu acht Stunden."
    else:
        c.icon("research", 42, RFC_COL, 640, 226)
        title, color = "Forschung freigeschaltet", RFC_COL
        info = "Deine Firewall schaltet den RFC-Shop und die Forschung frei."
        value = f"+{game.rfc_rate:.2f} RFC pro Sekunde".replace(".", ",")
        note = "Forschung und RFC-Upgrades bleiben beim Aufstieg erhalten."
    c.text(title, 26, WHITE, 640, 284, "center", True)
    c.text(info, 15, DIM, 640, 329, "center", max_w=554)
    c.text(value, 20, color, 640, 368, "center", True, 554)
    c.text(note, 14, DIM, 640, 406, "center", max_w=554)
    c.button(MESSAGE_OK, "Weiter", "arrow", solid=True, size=16)


def confirm_buttons(game):
    # Die Warnung vor Verlust darf nie den gleichen Bestätigungsknopf erben.
    if game.exit_failed and game.dialog == "exit":
        return CONFIRM_CANCEL, CONFIRM_OK
    return CONFIRM_OK, CONFIRM_CANCEL


def draw_confirm(c, game, choice):
    _sheet(c, Rect(362, 215, 556, 297))
    if choice == "prestige":
        bonus = fmt(game.prestige_mult * 2 * game.fx["prestige_bonus"])
        icon, col, title, action = "prestige", GOLD, "Netzwerk neu starten?", "Aufsteigen"
        first = f"Für ×{bonus} startest du ohne Geräte und Pakete neu."
        second = "Die Route startet neu. Forschung, RFC und Freischaltungen bleiben."
    elif choice == "reset":
        icon, col, title, action = "alert", RED_C, "Spielstand zurücksetzen?", "Zurücksetzen"
        first = "Alle Pakete, Geräte und Freischaltungen gehen verloren."
        second = "Auch die Statistik und alle Erfolge werden gelöscht."
    elif choice == "abort":
        icon, col, title, action = "alert", RED_C, "Minispiel abbrechen?", "Abbrechen"
        first = "Du verlierst 25 % deiner Pakete."
        second = "Du kannst es nach 15 Sekunden erneut versuchen."
    else:
        icon, col, title, action = "exit", CYAN_C, "Spiel beenden?", "Beenden"
        first, second = "Dein Fortschritt wird beim Beenden gespeichert.", ""
        if game.would_forfeit:
            first = "Beenden bricht das Minispiel ab. Du verlierst 25 % deiner Pakete."
            second = "Die Sperre für den nächsten Versuch dauert 15 Sekunden."
            action, col = "Abbrechen & beenden", RED_C
        if game.exit_failed:
            first, second = (
                game.save_notice,
                "Ohne Speichern beenden? Der neue Fortschritt geht verloren.",
            )
            action, col = "Trotzdem beenden", RED_C
    c.icon(icon, 33, col, 640, 263)
    c.text(title, 24, WHITE, 640, 309, "center", True)
    c.text(
        first,
        15,
        col if game.exit_failed and choice == "exit" else WHITE,
        640,
        351,
        "center",
        max_w=500,
    )
    c.text(second, 14, DIM, 640, 379, "center", max_w=500)
    yes, no = confirm_buttons(game)
    if choice in ("abort", "prestige"):
        c.text("Strg + Enter bestätigt", 12, DIM, 640, 493, "center")
    c.button(no, "Zurück", "back", size=16)
    c.button(
        yes,
        action,
        color=col,
        solid=True,
        size=16,
        enabled=not game.exit_failed or game.decision_ready <= pygame.time.get_ticks(),
    )


def option_description(game, opt):
    outcome = opt["outcome"]
    ev = outcome.get("event")
    if ev is None:
        return opt["desc"]
    seconds = game.event_duration(ev)
    factor = game.event_factor(ev, "pps_m")
    if "cost_pct" in outcome:
        cost = fmt(game.packets * outcome["cost_pct"])
        pct = fmt(100 * outcome["cost_pct"])
        return f"{pct} % ({cost} Pakete) für {seconds} s Hardwareertrag ×{fmt(factor)}."
    if factor == 0:
        return f"Deine Hardware pausiert {seconds} Sekunden."
    return f"Deine Hardware liefert {seconds} Sekunden lang {fmt(100 * factor)} %."


def event_view(c, game):
    ec = game.event_choice
    if ec is None:
        return
    _sheet(c, Rect(318, 180, 644, 360))
    c.icon("alert" if ec["id"] == "ddos_choice" else "pulse", 28, ec["col"], 362, 224)
    c.text("NETZWERKEREIGNIS", 13, ec["col"], 390, 224, bold=True)
    if game.passive_rate:
        c.text(
            f"Netz aktiv  ·  +{fmt(game.passive_rate)} Pakete/s",
            13,
            GREEN_C,
            932,
            224,
            "midright",
            True,
            350,
        )
    c.text(ec["name"], 25, WHITE, 346, 266, bold=True, max_w=580)
    c.text(ec["desc"], 15, DIM, 346, 301, max_w=580)
    for i, (opt, r) in enumerate(zip(ec["options"], EVENT_OPTIONS)):
        available = game.can_choose_event(i)
        hover = c.hover(r, available) and available
        col = CYAN_C if available else INK_MUTE
        c.panel(r, PANEL_HL if hover else BG, col if hover else BORDER, 10)
        c.panel((r.x + 16, r.y + 20, 36, 36), PANEL_HL, BORDER, 8)
        c.text(str(i + 1), 18, col, r.x + 34, r.centery, "center", True)
        c.text(opt["label"], 16, WHITE if available else col, r.x + 70, r.y + 24, bold=True)
        desc = option_description(game, opt) if available else "Nicht genug RFC-Punkte"
        c.text(desc, 14, DIM, r.x + 70, r.y + 51, max_w=470)
        c.icon("chevron" if available else "lock", 17, col, r.right - 25, r.centery)


def rfc_item(c, game, item, r, icon, full=False):
    price = game.rfc_upgrade_cost(item["id"])
    active = game.rfc_points >= price
    col = item["col"]
    level = game.rfc_upgrades.get(item["id"], 0)
    hover = c.hover(r, active)
    c.panel(r, PANEL_HL if hover else (16, 31, 55), col if hover and active else BORDER, 12)
    c.panel((r.x + 14, r.y + 14, 43, 43), mix(PANEL, col, 0.11), None, 10)
    c.icon(icon, 24, col, r.x + 35, r.y + 35)
    c.text(item["name"], 17, WHITE, r.x + 70, r.y + 25, bold=True)
    c.text(f"Stufe {level}", 14, col, r.x + 70, r.y + 49, bold=True)
    c.text(item["desc"], 13, DIM, r.x + 17, r.y + 77, max_w=r.w - 170)
    buy = Rect(r.right - 151, r.centery - 20, 136, 40)
    c.button(buy, f"{fmt(price)} RFC", color=RFC_COL, solid=active, enabled=active)
    if full:
        key = item["id"]
        pct = f"+{level * 5} %" if key != "autoresolver" else f"+{fmt(level * 0.5)}/s"
        c.text(f"Aktueller Bonus   {pct}", 13, col, r.x + 17, r.bottom - 21, bold=True)


def rfc_dialog(c, game):
    if game.show_rfc_shop:
        _sheet(c, Rect(367, 107, 546, 500))
        c.text("RFC-Shop", 23, WHITE, 398, 155, bold=True)
        c.text(f"{fmt(game.rfc_points)} RFC", 17, RFC_COL, 821, 155, "midright", True, 157)
        icon_button(c, RFC_CLOSE, "close")
        for r, item, icon in zip(RFC_ROWS, RFC_SHOP, ("cursor", "pulse", "bolt")):
            rfc_item(c, game, item, r, icon)
        c.text("Alle Stufen bleiben nach einem Aufstieg erhalten.", 14, DIM, 640, 567, "center")


def draw_debug(c, game):
    _sheet(c, Rect(418, 72, 444, 560))
    c.text("Testmenü", 24, WHITE, 452, 113, bold=True)
    c.text("F12", 14, DIM, 828, 113, "midright", True)
    for rect, event in zip(DEBUG, EVENTS):
        c.button(rect, event["name"], color=event["col"])
    c.button(DEBUG[-3], "TCP-Handshake", color=CYAN_C)
    c.button(DEBUG[-2], "+1 Mrd. Pakete", color=GOLD)
    c.button(DEBUG[-1], "Spielstand zurücksetzen …", color=RED_C)
    c.text("Aktionen wirken sich auf deinen Spielstand aus.", 13, DIM, 640, 598, "center")
