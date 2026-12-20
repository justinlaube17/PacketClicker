"""Spieloberfläche. Dieselbe Geometrie dient Darstellung und Trefferprüfung."""

import math

import pygame
from pygame import Rect

from packet_art import (
    BG,
    BORDER,
    CYAN_C,
    DIM,
    GOLD,
    GREEN_C,
    INK_MUTE,
    PANEL,
    PANEL_HL,
    RFC_COL,
    WHITE,
    logo,
    mix,
)
from packet_content import (
    ACH_TOAST_MS,
    ACHIEVEMENTS,
    HS_HITZONE_W,
    RESEARCH,
    RFC_SHOP,
    UPGRADES,
    fmt,
)
from packet_panels import achievement_row, icon_button, rfc_item, stats_values
from packet_world import HUBS, draw_network, draw_packet

TOP = {
    "help": Rect(998, 17, 40, 40),
    "music": Rect(1048, 17, 40, 40),
    "sfx": Rect(1098, 17, 40, 40),
    "menu": Rect(1148, 17, 112, 40),
}
MAP = Rect(20, 92, 742, 364)
TARGET = (MAP.centerx, 274)
RADIUS = 97
CLAIM = Rect(20, 456, 742, 82)
TICKER = Rect(20, 554, 361, 146)
LOG_SWITCH = Rect(331, 564, 36, 32)
PRESTIGE = Rect(397, 554, 365, 146)
RIGHT = Rect(780, 92, 480, 608)
TABS = {
    "upgrades": Rect(781, 93, 127, 54),
    "research": Rect(908, 93, 130, 54),
    "rfc_shop": Rect(1038, 93, 120, 54),
    "stats": Rect(1158, 93, 101, 54),
}
BULK = {mode: Rect(966 + 68 * i, 158, 62, 33) for i, mode in enumerate((1, 10, 100, "max"))}
SHOP = Rect(792, 201, 446, 490)
ITEM_H = 83
SCROLLBAR = Rect(1239, SHOP.y, 19, SHOP.h)
RFC_ITEMS = [Rect(795, 218 + i * 143, 450, 129) for i in range(len(RFC_SHOP))]
STATS_MORE = Rect(796, 641, 448, 43)
# Die zweite Aktionstaste bleibt zusätzlich zum Würfel klickbar.
SEND = Rect(266, 406, 250, 42)


def target_hit(pos):
    return math.dist(pos, TARGET) <= RADIUS + 12 or SEND.collidepoint(pos)


def shop_rect(game, index):
    return Rect(SHOP.x, SHOP.y + index * ITEM_H - round(game.shop_scroll), SHOP.w, ITEM_H - 8)


def focus_rect(game):
    i = game.key_focus
    if i is None:
        return None
    if game.tab == "upgrades":
        return shop_rect(game, i)
    if game.tab == "research":
        return node_rect(RESEARCH[i]["pos"])
    if game.tab == "rfc_shop":
        return RFC_ITEMS[i]
    return STATS_MORE


def shop_limit():
    return max(0, len(UPGRADES) * ITEM_H - 8 - SHOP.h)


def thumb(scroll):
    length = max(30, round(SCROLLBAR.h**2 / (SHOP.h + shop_limit())))
    offset = round(scroll * (SCROLLBAR.h - length) / max(1, shop_limit()))
    return Rect(SCROLLBAR.centerx - 2, SHOP.y + offset, 5, length)


def node_rect(pos):
    return Rect(793 + pos[0] * 154, 209 + pos[1] * 86, 145, 75)


def _header(c, game):
    c.fade((0, 0, 1280, 75), (16, 29, 53), (12, 23, 44))
    c.line(BORDER, (0, 75), (1280, 75))
    c.image("packet", 41, 42, 37)
    logo(c, 71, 29)
    for x, icon, name, value, col, width in (
        (277, "packet", "Pakete", fmt(game.packets), CYAN_C, 209),
        (486, "pulse", "Pro Sekunde", fmt(game.passive_rate), GREEN_C, 180),
        (666, "cursor", "Pro Klick", fmt(game.click_power), GOLD, 152),
        (
            818,
            "rfc",
            "RFC-Punkte",
            fmt(game.rfc_points) if game.rfc_unlocked else "Gesperrt",
            RFC_COL if game.rfc_unlocked else INK_MUTE,
            169,
        ),
    ):
        c.line(BORDER, (x, 15), (x, 59))
        c.icon(icon, 22, col, x + 29, 37)
        c.text(name, 12, DIM, x + 51, 23, bold=True)
        if icon == "rfc" and not game.rfc_unlocked:
            c.icon("lock", 14, INK_MUTE, x + 58, 48)
            c.text(value, 14, INK_MUTE, x + 72, 48, bold=True)
        else:
            c.text(
                value, 25 if icon == "packet" else 21, col, x + 50, 48, bold=True, max_w=width - 59
            )
    icon_button(c, TOP["help"], "help")
    icon_button(c, TOP["music"], "music", game.music_muted or not game.music_volume)
    icon_button(c, TOP["sfx"], "sound", game.sfx_muted or not game.sfx_volume)
    c.button(TOP["menu"], "Menü", "menu", size=15)


def event_description(game, ev):
    factor = game.event_factor(ev, "pps_m")
    pct = fmt(100 * abs(factor))
    if ev["id"] == "ddos":
        return f"Hardware {pct} % · Klick oder Ziffer (−1,5 s)"
    if ev["id"] == "bgp":
        return f"Hardware und Klicks liefern {pct} %."
    if factor < 0:
        return f"{pct} % des Hardwareertrags gehen verloren."
    if factor == 0:
        return "Deine Hardware pausiert."
    if factor != 1:
        return f"Deine Hardware liefert {pct} %."
    return f"Klickertrag ×{fmt(game.event_factor(ev, 'clk_m'))}"


def _status(c, game, now):
    if game.hs_state:
        x1, x2, y = handshake_line()
        c.panel((41, 102, 700, 65), (8, 21, 41), CYAN_C, 10)
        phase = {"syn": "1/3    SYN  →", "synack": "2/3    ←  SYN-ACK", "ack": "3/3    ACK  →"}[
            game.hs_state
        ]
        c.text(f"TCP    {phase}", 13, WHITE, 60, 120, bold=True)
        c.text("Paket anklicken oder in der Mitte F drücken", 13, DIM, 390, 120, "center")
        counter = (
            f"Perfekt  {game.hs_perfects}/3" if game.hs_perfects else f"Serie  ×{game.hs_combo + 1}"
        )
        c.text(counter, 13, GOLD, 721, 120, "midright", True)
        c.line(BORDER, (x1, y), (x2, y), 3)
        c.panel(((x1 + x2 - HS_HITZONE_W) // 2, y - 9, HS_HITZONE_W, 18), (16, 65, 66), GREEN_C, 6)
        for x in (x1, x2):
            c.circle(CYAN_C, x, y, 4)
        pos = game._hs_packet_pos(now)
        if pos:
            c.light(*pos, 28, (15, 126, 181))
            c.image("packet", 34, *pos)
            c.pointer |= c.enabled and math.dist(c.mouse, pos) <= 22
        return
    if game.event:
        ev = game.event
        col = ev["col"]
        c.panel((34, 103, 714, 43), (9, 19, 39), mix(col, BG, 0.54), 10)
        c.icon("alert" if ev["negative"] else "bolt", 21, col, 58, 124)
        c.text(ev["name"], 15, col, 80, 124, bold=True, max_w=181)
        desc = event_description(game, ev)
        c.text(desc, 14, WHITE, 273, 124, max_w=379)
        remaining = max(0, math.ceil((game.event_until - now) / 1000))
        c.text(f"{remaining} s", 15, col, 728, 124, "midright", True)
    else:
        c.icon("globe", 18, CYAN_C, 49, 119)
        c.text(f"AS {64512 + game.prestige}", 14, WHITE, 66, 119, bold=True)
        if game.ascension_ms:
            c.panel((236, 100, 310, 38), (44, 34, 30), GOLD, 12)
            c.icon("prestige", 21, GOLD, 259, 119)
            c.text(
                f"Aufstieg  ·  Ertrag ×{fmt(game.prestige_mult)}",
                16,
                GOLD,
                403,
                119,
                "center",
                True,
                245,
            )
        if game.click_buff_remaining:
            c.text(
                f"×2 pro Klick  ·  {math.ceil(game.click_buff_remaining / 1000)} s",
                14,
                GOLD,
                741,
                119,
                "midright",
                True,
            )
        else:
            c.light(630, 119, 12, (4, 82, 64))
            c.circle(GREEN_C, 630, 119, 4)
            c.text("Netz stabil", 14, GREEN_C, 741, 119, "midright", True)


def handshake_line():
    return 74, 708, 146


def _contract(c, contract):
    col = GREEN_C if contract.ready else GOLD
    hover = c.hover(CLAIM, contract.ready) and contract.ready
    c.panel(CLAIM, (18, 46, 61) if hover else PANEL, None, 14)
    c.panel((CLAIM.x, CLAIM.y, CLAIM.w, 15), (18, 46, 61) if hover else PANEL, None, 0)
    c.line(BORDER, CLAIM.topleft, CLAIM.topright)
    c.panel((40, 476, 43, 43), mix(PANEL, col, 0.10), None, 10)
    c.icon("route" if not contract.ready else "check", 24, col, 61, 497)
    number = contract.completed + 1
    tag = "BONUSAUFTRAG" if number % 5 == 0 else "AUFTRAG"
    c.text(f"{tag}  {number:02}", 12, col, 98, 484, bold=True, max_w=210)
    city_a, city_b = HUBS[contract.origin][2], HUBS[contract.destination][2]
    c.text(f"{city_a} → {city_b}", 16, WHITE, 98, 508, bold=True, max_w=217)
    progress = fmt(min(contract.target, contract.progress))
    target = fmt(contract.target)
    counter = f"{progress} / {target} Pakete"
    if not contract.ready and progress == target:
        counter = f"Noch {fmt(contract.target - contract.progress)} Pakete"
    c.text(counter, 14, WHITE, 338, 486, bold=True, max_w=211)
    c.bar((338, 505, 208, 8), contract.progress / contract.target, col)
    reward = "+" + fmt(contract.reward)
    rfc = "+" + fmt(contract.rfc_reward)
    if contract.ready:
        c.button((571, 466, 173, 36), "Abholen  [E]", color=GREEN_C, solid=True)
        if contract.rfc_reward:
            c.icon("packet", 15, CYAN_C, 578, 521)
            c.text(reward, 13, CYAN_C, 590, 521, bold=True, max_w=76)
            c.icon("rfc", 15, RFC_COL, 681, 521)
            c.text(rfc, 13, RFC_COL, 693, 521, bold=True, max_w=57)
        else:
            c.text(reward + " Pakete", 13, GREEN_C, 657, 521, "center", True, 178)
    else:
        c.line(BORDER, (571, 476), (571, 518))
        if contract.rfc_reward:
            for y, icon, amount, col in (
                (484, "packet", reward + " Pakete", GOLD),
                (508, "rfc", rfc + " RFC", RFC_COL),
            ):
                c.icon(icon, 17, col, 597, y)
                c.text(amount, 14, col, 614, y, bold=True, max_w=132)
        else:
            c.text("Prämie", 13, DIM, 593, 484)
            c.text(reward + " Pakete", 16, GOLD, 593, 507, bold=True, max_w=151)


def _traffic(c, game):
    c.panel(TICKER)
    c.icon("terminal" if game.log_view else "pulse", 19, CYAN_C, 48, 580)
    c.text("Protokoll" if game.log_view else "Datenverkehr", 15, WHITE, 68, 580, bold=True)
    icon_button(c, LOG_SWITCH, "pulse" if game.log_view else "terminal")
    if game.log_view:
        for i, (msg, col) in enumerate(game.noc_logs[-4:]):
            c.text(msg, 12, DIM if col == INK_MUTE else col, 39, 610 + 21 * i, max_w=324)
        return
    c.text(f"Max. {fmt(game.pps_peak)}/s", 12, DIM, 321, 580, "midright", max_w=114)
    for y in (609, 632, 656):
        c.line((30, 48, 76), (40, y), (359, y))
    maximum = max(1, max(game.click_history), max(game.pps_history))
    for series, col in ((game.click_history, CYAN_C), (game.pps_history, GREEN_C)):
        pts = [
            (41 + i * 316 / (len(series) - 1), 656 - 47 * max(0, f) / maximum)
            for i, f in enumerate(series)
        ]
        if any(series):
            shade = mix(PANEL, col, 0.095)
            pygame.draw.polygon(c.screen, shade, [c.xy(p) for p in (pts + [(357, 656), (41, 656)])])
            c.path(col, pts, 2)
            c.path(col, pts)
            c.circle(col, *pts[-1], 3)
    if not any(game.click_history):
        c.text(
            "Noch kein Datenverkehr"
            if game.total_clicks or game.owned
            else "Sende dein erstes Paket",
            13,
            DIM,
            200,
            632,
            "center",
        )
    c.circle(CYAN_C, 45, 679, 4)
    c.text("Gesamt", 12, DIM, 56, 679)
    c.circle(GREEN_C, 136, 679, 4)
    c.text("Automatisch", 12, DIM, 147, 679)
    c.text("Letzte 22 s", 12, DIM, 361, 679, "midright")


def _prestige(c, game):
    progress = game.total_packets / game.prestige_target
    ready = game.can_prestige
    hover = c.hover(PRESTIGE, ready)
    factor = fmt(game.fx["prestige_bonus"] * 2)
    c.panel(PRESTIGE, PANEL_HL if hover and ready else PANEL, GOLD if ready else BORDER)
    c.icon("prestige", 19, GOLD, 425, 580)
    c.text(f"Prestige  {game.prestige}", 15, WHITE, 444, 580, bold=True, max_w=192)
    c.text(f"Faktor ×{fmt(game.prestige_mult)}", 13, GOLD, 741, 580, "midright", True, 124)
    if game.prestige_limit:
        c.text("Höchste Stufe erreicht", 18, GOLD, 418, 624, bold=True)
        c.text("Dein Netzwerk läuft mit vollem Faktor weiter.", 13, DIM, 418, 665)
    elif ready:
        c.text(f"Paketertrag ×{factor} beim Aufstieg", 14, WHITE, 418, 614, bold=True)
        c.button((418, 637, 323, 42), "Aufsteigen", "prestige", GOLD, solid=True, size=16)
    else:
        target = fmt(game.prestige_target)
        current = fmt(game.total_packets)
        text = f"{current} / {target} Pakete"
        if current == target:
            text = f"Noch {fmt(game.prestige_target - game.total_packets)} Pakete"
        c.text(text, 14, WHITE, 418, 619, bold=True, max_w=238)
        pct = "<0,01" if 0 < progress < 0.0001 else fmt(min(99.99, progress * 100))
        c.text(f"{pct} %", 13, DIM, 741, 619, "midright")
        c.bar((418, 640, 323, 8), progress, GOLD)
        c.text(f"Nächster Aufstieg    ×{factor} Paketertrag", 13, DIM, 418, 674)


def _map(c, game, now):
    tier = max((i for i, u in enumerate(UPGRADES) if game.owned.get(u["id"])), default=-1)
    draw_network(c, MAP, game.contract, tier, game.delivery_ms, game.ascension_ms)
    hover = c.enabled and target_hit(c.mouse)
    c.pointer |= hover
    c.clip(MAP)
    draw_packet(c, game, TARGET, RADIUS, hover)
    c.clip()
    c.panel(SEND, PANEL_HL if hover else PANEL, CYAN_C if hover else BORDER, 21)
    c.icon("cursor", 16, CYAN_C, SEND.x + 23, SEND.centery)
    c.text("Paket senden", 14, WHITE, SEND.x + 40, SEND.centery, bold=True)
    c.panel((SEND.x + 157, SEND.y + 9, 80, 24), BG, BORDER, 6)
    c.text("Leertaste", 12, DIM, SEND.x + 197, SEND.centery, "center", True)
    _contract(c, game.contract)
    c.panel((MAP.x, MAP.y, MAP.w, MAP.h + CLAIM.h), None, BORDER, 14)
    _status(c, game, now)
    _traffic(c, game)


def _tabs(c, game):
    c.panel(RIGHT, (10, 21, 41), BORDER, 14)
    c.line(BORDER, (781, 147), (1258, 147))
    for (key, r), name, icon in zip(
        TABS.items(),
        ("Hardware", "Forschung", "RFC-Shop", "Erfolge"),
        ("hardware", "research", "rfc", "trophy"),
    ):
        selected = game.tab == key
        locked = key in ("research", "rfc_shop") and not game.rfc_unlocked
        hover = c.hover(r, not locked)
        col = CYAN_C if selected else WHITE if hover else INK_MUTE if locked else DIM
        if selected or hover:
            c.panel(r.inflate(-8, -9), (19, 42, 66) if selected else PANEL, None, 9)
        if selected:
            c.line(CYAN_C, (r.x + 13, 147), (r.right - 12, 147), 3)
        c.icon("lock" if locked else icon, 16, col, r.x + 21, r.centery)
        c.text(name, 14, col, r.x + 36, r.centery, "midleft", True, r.w - 43)


def _shop(c, game):
    c.text("Kaufmenge", 14, DIM, 804, 174, bold=True)
    for count, r in BULK.items():
        selected = count == game.buy_mode
        hover = c.hover(r)
        c.panel(
            r,
            (19, 61, 83) if selected else PANEL_HL if hover else PANEL,
            CYAN_C if selected else INK_MUTE if hover else BORDER,
            8,
        )
        label = "Max." if count == "max" else f"×{count}"
        c.text(label, 14, CYAN_C if selected else WHITE, *r.center, "center", True)
    scroll = thumb(game.shop_scroll)
    drag = c.hover(SCROLLBAR) or game.dragging == "shop"
    c.panel((scroll.x, SCROLLBAR.y, 5, SCROLLBAR.h), PANEL_HL, None, 3)
    c.panel(scroll, CYAN_C if drag else (61, 100, 137), None, 3)
    c.clip(SHOP)
    tip = None
    for i, u in enumerate(UPGRADES):
        r = shop_rect(game, i)
        if not SHOP.colliderect(r):
            continue
        uid = u["id"]
        needs = game.needs_challenge(uid)
        unlocked = not needs or game.is_challenge_available(uid)
        cooldown = math.ceil(game.challenge_cd_left(uid) / 1000)
        count, price = game.bulk_upgrade_info(uid, 1 if needs else None)
        owned = game.owned.get(uid, 0)
        can = (unlocked and cooldown == 0) if needs else price <= game.packets
        hover = SHOP.collidepoint(c.mouse) and c.hover(r, can)
        col = GOLD if needs else CYAN_C
        active = can or owned
        border = col if hover and can else (43, 83, 115) if active else BORDER
        bg = (19, 38, 65) if active else (14, 27, 49)
        if can and needs:
            bg = (36, 38, 53)
            border = GOLD if hover else (112, 90, 61)
        c.panel(r, mix(bg, DIM, 0.07) if hover else bg, border, 11)
        if can and not needs:
            c.panel((r.x + 1, r.y + 15, 3, 45), CYAN_C, None, 2)
        c.image(i, 54 if not hover or not c.motion else 58, r.x + 43, r.centery, dim=not unlocked)
        c.text(
            u["name"],
            17,
            WHITE if unlocked else (179, 198, 221),
            r.x + 83,
            r.y + 24,
            bold=True,
            max_w=148 if owned else 196,
        )
        if owned:
            c.text(f"×{owned}", 13, CYAN_C, r.x + 278, r.y + 24, "midright", True, 44)
        rate = u["pps"] * count * game.fx["pps_mult"] * game.fx["all_mult"] * game.prestige_mult
        if u.get("cdn"):
            rate *= game.fx["cdn_mult"]
        production = f"+{fmt(rate)} Pakete/s"
        c.text(production, 14, GREEN_C if active else DIM, r.x + 83, r.y + 49, max_w=195)
        if unlocked and not needs and not can:
            c.bar((r.x + 83, r.bottom - 9, 187, 3), game.packets / price, CYAN_C)
        bx = r.right - 84
        if needs:
            c.text(f"{fmt(price)} Pakete", 13, DIM, bx, r.y + 19, "center", True, 137)
            if can:
                c.button(
                    (bx - 71, r.y + 33, 142, 31), "Freischalten", "play", GOLD, solid=True, size=13
                )
            else:
                c.icon("clock" if unlocked else "lock", 14, INK_MUTE, bx - 43, r.y + 48)
                c.text(
                    f"{cooldown} s" if unlocked else "Gesperrt",
                    13,
                    INK_MUTE,
                    bx + 10,
                    r.y + 48,
                    "center",
                    True,
                )
        else:
            c.button(
                (bx - 69, r.y + 16, 138, 41),
                f"{fmt(price)}",
                "packet",
                CYAN_C,
                solid=can,
                enabled=can,
                size=15,
            )
            if game.buy_mode == "max" and can:
                c.text(f"×{count} kaufen", 11, DIM, bx, r.bottom - 8, "center")
        if hover:
            if needs and not unlocked:
                hint = "Schalte zuerst " + UPGRADES[i - 1]["name"] + " frei."
            elif needs:
                hint = "Bestehe das Minispiel, um das Gerät zu kaufen."
            elif not can:
                hint = f"Es fehlen {fmt(price - game.packets)} Pakete für den Kauf."
            else:
                hint = f"{count} kaufen   ·   {production}"
            tip = (u["name"], u["desc"], hint, col, i)
    c.clip()
    return tip


def _rfc_header(c, game, info):
    c.icon("rfc", 18, RFC_COL, 807, 178)
    c.text(f"{fmt(game.rfc_points)} RFC", 16, RFC_COL, 826, 178, bold=True, max_w=173)
    c.text(f"+{fmt(game.rfc_rate)}/s", 13, DIM, 1004, 178)
    c.text(info, 13, DIM, 1241, 178, "midright", max_w=135)


def _research(c, game):
    _rfc_header(c, game, f"{len(game.research_done)} / {len(RESEARCH)} erforscht")
    by_id = {node["id"]: node for node in RESEARCH}
    hover_node = None
    for node in RESEARCH:
        r = node_rect(node["pos"])
        for parent in node["prereqs"]:
            prev = node_rect(by_id[parent]["pos"])
            col = RFC_COL if parent in game.research_done else BORDER
            if prev.y == r.y:
                c.line(col, prev.midright, r.midleft, 2)
            else:
                h = r.y - 6
                c.path(col, [prev.midbottom, (prev.centerx, h), (r.centerx, h), r.midtop], 2)
    for node in RESEARCH:
        rid = node["id"]
        r = node_rect(node["pos"])
        known = rid in game.research_done
        can = game.can_research(rid)
        prereqs = game.prereqs_met(rid)
        col = GREEN_C if known else RFC_COL if prereqs else INK_MUTE
        hover = c.hover(r, can)
        if hover:
            hover_node = node
        c.panel(
            r,
            mix(PANEL, col, 0.15 if hover else 0.07 if prereqs else 0),
            col if can or hover else mix(col, PANEL, 0.55) if known else BORDER,
            8,
        )
        c.text(
            node["name"],
            13,
            WHITE if prereqs else DIM,
            r.x + 9,
            r.y + 16,
            bold=True,
            max_w=r.w - 16,
        )
        c.text(node["desc"], 12, DIM, r.x + 9, r.y + 37, max_w=r.w - 16)
        icon = "check" if known else "rfc" if prereqs else "lock"
        c.icon(icon, 14, col, r.x + 16, r.y + 58)
        label = "Erforscht" if known else f"{node['cost']} RFC"
        c.text(label, 12, col, r.x + 29, r.y + 58, bold=True)
    if hover_node:
        node = hover_node
        missing = [by_id[p]["name"] for p in node["prereqs"] if p not in game.research_done]
        if missing:
            note = "Benötigt " + " und ".join(missing)
        elif node["id"] in game.research_done:
            note = "Bereits erforscht"
        elif not game.can_research(node["id"]):
            note = f"Noch {fmt(node['cost'] - game.rfc_points)} RFC nötig"
        else:
            note = f"Für {node['cost']} RFC erforschen"
        title = node["name"] + "   ·   " + node.get("detail", node["desc"])
    else:
        title = "Dauerhafte Verbesserungen"
        note = "Zeige auf eine Forschung, um ihre Voraussetzungen zu sehen."
    c.text(title, 14, WHITE, 799, 656, bold=True, max_w=444)
    c.text(note, 13, DIM, 799, 679, max_w=444)


def _upgrades(c, game):
    _rfc_header(c, game, "Dauerhaft")
    for item, r, icon in zip(RFC_SHOP, RFC_ITEMS, ("cursor", "pulse", "bolt")):
        rfc_item(c, game, item, r, icon, full=True)
    c.text("Alle Stufen bleiben nach einem Aufstieg erhalten.", 14, DIM, 1020, 661, "center")


def _stats(c, game):
    for i, (name, value) in enumerate(stats_values(game)[:6]):
        x, y = 800 + i % 2 * 228, 172 + i // 2 * 27
        c.text(name, 12, DIM, x, y, max_w=140)
        c.text(value, 13, WHITE, x + 210, y, "midright", True, 69)
    c.line(BORDER, (800, 249), (1240, 249))
    c.text("Erfolge", 16, GOLD, 800, 275, bold=True)
    c.text(f"{len(game.achievements)} / {len(ACHIEVEMENTS)}", 14, GOLD, 1240, 275, "midright", True)
    for i, achievement in enumerate(ACHIEVEMENTS):
        achievement_row(c, game, achievement, Rect(800, 294 + 22 * i, 440, 22))
    c.button(STATS_MORE, "Gesamte Statistik", "stats", size=15)


def _context(c, game, now, tip):
    """Der Infobereich darf niemals ein Ziel oder einen Messwert überdecken."""
    if not c.enabled or PRESTIGE.collidepoint(c.mouse):
        _prestige(c, game)
        return
    if game.notice and now < game.notice["until"]:
        item = game.notice
        col = item["col"]
        c.panel(PRESTIGE, mix(PANEL, col, 0.04), mix(BORDER, col, 0.6))
        c.icon(item["icon"], 29, col, 434, 597)
        c.text(item["title"], 17, col, 463, 597, bold=True, max_w=279)
        c.text(item["message"], 17, WHITE, 418, 641, bold=True, max_w=323)
        if c.motion:
            c.bar((418, 676, 323, 4), (item["until"] - now) / 2100, col)
    elif tip and game.hover_ms >= 450 and not game.ach_toasts:
        title, description, note, col, index = tip
        c.panel(PRESTIGE, PANEL, mix(BORDER, col, 0.5))
        c.image(index, 43, 439, 589)
        c.text(title, 18, col, 476, 589, bold=True, max_w=265)
        c.text(description, 14, WHITE, 418, 632, max_w=323)
        c.text(note, 13, DIM, 418, 671, max_w=323)
    elif game.ach_toasts:
        toast = game.ach_toasts[0]
        age = now - toast["born"]
        factor = min(1, max(0, age / 360)) if c.motion else 1
        c.panel(PRESTIGE, (23, 36, 61), GOLD)
        c.light(457, 627, 67, (80, 46, 7))
        c.image(15, 80 + 10 * math.sin(math.pi * factor), 457, 627 - 16 * (1 - factor) ** 2)
        c.text("Erfolg freigeschaltet", 14, GOLD, 517, 608, bold=True)
        c.text(toast["name"], 19, WHITE, 517, 640, bold=True, max_w=225)
        if c.motion:
            c.bar((418, 681, 323, 4), 1 - age / ACH_TOAST_MS, GOLD)
    else:
        _prestige(c, game)


def draw_playing(c, game, now):
    c.screen.fill(BG)
    _header(c, game)
    _map(c, game, now)
    _tabs(c, game)
    tip = {"upgrades": _shop, "research": _research, "rfc_shop": _upgrades, "stats": _stats}[
        game.tab
    ](c, game)
    if game.tab == "upgrades":
        for pkt in game.net_packets[-8:]:
            pkt.draw(c)
    for f in game.floats:
        f.draw(c)
    for pkt in game.ddos_packets:
        pkt.draw(c)
    _context(c, game, now, tip)
    if not c.enabled:
        return
    if game.save_notice:
        c.panel((23, 76, 734, 23), (46, 34, 32), None, 5)
        c.text(game.save_notice, 13, GOLD, 390, 87, "center", True, max_w=720)
    if not game.rfc_unlocked and any(
        TABS[k].collidepoint(c.mouse) for k in ("research", "rfc_shop")
    ):
        c.panel((789, 151, 459, 44), (25, 35, 62), RFC_COL, 8)
        c.text(
            "Kaufe die erste Firewall für Forschung und RFC-Shop.",
            14,
            WHITE,
            1019,
            173,
            "center",
            True,
            438,
        )
    for key, desc in (("music", "Musik"), ("sfx", "Soundeffekte"), ("help", "Spielhilfe")):
        if TOP[key].collidepoint(c.mouse) and game.hover_ms >= 300:
            x = TOP[key].centerx
            c.panel((x - 65, 64, 130, 32), PANEL, BORDER, 7)
            c.text(desc, 13, WHITE, x, 80, "center", True)
