"""Packet Clicker – Netzwerk-Clicker mit Routing-Aufträgen und Minispielen.

Start mit python packet_clicker.py. Die Hauptschleife trennt Zeitfortschritt,
Eingabeverteilung und Zeichnen. Spielregeln und aktueller Zustand liegen in
Game. Die Inhalte stehen in packet_content, die einzelnen Ansichten in
packet_hud, packet_challenges und packet_panels. packet_art und packet_world
zeichnen in nativer Auflösung mit einem gemeinsamen logischen 1280×720-Raster.

Leertaste sendet Pakete, E löst einen Auftrag ein, Tab wechselt die Ansicht.
Mit Esc schließt du ein Fenster oder öffnest das Menü. F12 öffnet im Spiel
das Testmenü. Die Spielstände sind unter SAVE_PATH versioniert.
"""

import math
import os
import random
import sys
import time

import pygame

import packet_challenges as challenges
import packet_hud as hud
import packet_panels as panels
from packet_art import (
    BLUE_C,
    CYAN_C,
    DIM,
    GOLD,
    GREEN_C,
    INK_MUTE,
    ORANGE_C,
    RED_C,
    RFC_COL,
    Canvas,
    sprite,
)
from packet_art import HEIGHT as H
from packet_art import WIDTH as W
from packet_art import asset as _asset
from packet_audio import PacketAudio
from packet_challenges import (
    _cp_anchor_pos,
    _cp_port_pos,
    _cp_slot_pos,
    _cp_socket_pos,
    _dns_make_query,
    _ff_panel_rect,
    _pi_build_rules,
    _pi_make_packet,
    _rt_match_route,
    _rt_random_ip,
    _rt_routes,
)
from packet_content import (
    ACH_TOAST_MS,
    ACHIEVEMENTS,
    ASCENSION_MS,
    CHOICE_EVENT_PROB,
    CHOICE_EVENTS,
    EVENTS,
    FPS_LIMITS,
    HS_BONUS_MIN,
    HS_BONUS_SECS,
    HS_COMBO_CAP,
    HS_COMBO_STEP,
    HS_HITZONE_W,
    HS_MIN_TOTAL,
    HS_NEXT_MAX,
    HS_NEXT_MIN,
    HS_PACKET_HIT,
    HS_PERFECT_BUFF_MS,
    HS_PERFECT_BUFF_MULT,
    HS_RETRY_DELAY,
    HS_TRAVEL_MS,
    MAX_PRESTIGE_MULT,
    MG_COOLDOWN_MS,
    MG_CP_BAND_FRACS,
    MG_CP_JITTER_Y,
    MG_CP_LIVES,
    MG_CP_PICK_R,
    MG_CP_ROW_GAP,
    MG_CP_SNAP_R,
    MG_CP_TIME_MS,
    MG_CP_TOP_OFFSET,
    MG_DNS_GOAL,
    MG_DNS_LIVES,
    MG_DNS_TIME_BASE,
    MG_DNS_TIME_MIN,
    MG_DNS_ZONE_N,
    MG_FAIL_COST,
    MG_FF_ARENA_H,
    MG_FF_FALL_BASE,
    MG_FF_FALL_CURVE,
    MG_FF_FALL_MIN,
    MG_FF_FRAME_H,
    MG_FF_GOAL,
    MG_FF_LIVES,
    MG_FF_PORTS,
    MG_FF_RESPAWN_BASE,
    MG_FF_RESPAWN_MIN,
    MG_LB_DRAIN,
    MG_LB_GOAL,
    MG_LB_LIVES,
    MG_LB_POOLS,
    MG_LB_TIME_BASE,
    MG_LB_TIME_MIN,
    MG_LB_W_BASE,
    MG_LB_W_JITTER,
    MG_LB_W_STEP,
    MG_PI_FLASH_MS,
    MG_PI_GOAL,
    MG_PI_INTRO_BONUS,
    MG_PI_LIVES,
    MG_PI_NEXT_DELAY,
    MG_PI_TIME_BASE,
    MG_PI_TIME_MIN,
    MG_PI_TIME_STEP,
    MG_RESULT_DELAY,
    MG_RT_GOAL,
    MG_RT_LIVES,
    MG_RT_TIME_MIN,
    MG_RT_TIME_MS,
    OFFLINE_CAP_SECS,
    OFFLINE_MIN_SECS,
    PI_RULES_POOL,
    PRESTIGE_TARGET,
    RESEARCH,
    RESOLUTIONS,
    RFC_AUTO_STEP,
    RFC_OC_STEP,
    RFC_PP_STEP,
    RFC_SHOP,
    TIER_CHALLENGE,
    UPGRADES,
    fmt,
    fmt_dur,
)
from packet_storage import (
    DEFAULT_MUSIC_VOLUME,
    DEFAULT_SFX_VOLUME,
    SAVE_VERSION,
    SaveSlot,
    SaveWorker,
    migrate_save,
)
from packet_world import DDoSPacket, FloatingText, NetPacket
from route_contracts import RouteContract

# Auch die ursprünglich direkt in diesem Modul definierten Hilfen bleiben verfügbar.
__all__ = [
    "PI_RULES_POOL",
    "Game",
    "draw_game",
    "fmt",
    "fmt_dur",
    "handle_event",
    "main",
    "migrate_save",
    "tick_game",
]


def _userdata(name):
    if getattr(sys, "frozen", False):
        base = os.path.join(os.path.expanduser("~"), "Documents", "PacketClicker")
    else:
        base = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base, name)


SMOKE_TEST = __name__ == "__main__" and sys.argv[1:] == ["--smoke-test"]
if SMOKE_TEST:
    os.environ.update(SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy")

pygame.mixer.pre_init(44100, -16, 2, 512)
pygame.init()
pygame.display.set_caption("Packet Clicker")
SAVE_PATH = _userdata("packet_save.json")
FPS = 60
clock = pygame.time.Clock()
screen = None
ui = None


def apply_display_settings(game):
    """Erhält 16:9 im Vollbild und fängt nicht verfügbare Modi ab."""
    global screen, ui, FPS
    FPS = FPS_LIMITS[game.fps_idx]
    size = RESOLUTIONS[game.res_idx]
    flags = pygame.FULLSCREEN if game.fullscreen else 0
    try:
        display = pygame.display.set_mode(size, flags)
    except pygame.error:
        game.fullscreen = False
        game.res_idx = 0
        display = pygame.display.set_mode(RESOLUTIONS[0])
    display.fill((0, 0, 0))
    rect = pygame.Rect(0, 0, W, H).fit(display.get_rect())
    screen = display.subsurface(rect)
    ui = Canvas(screen)
    pygame.display.set_icon(sprite("packet", 48))


# Music: "Going Undercover" by Tomasz Kucza (Magnesus) via OpenGameArt.org (CC-BY 4.0)
MUSIC_END = pygame.USEREVENT + 1
INTRO_PATH = _asset("Packet_Clicker.mp3")
BGM_PATH = _asset("bgm.ogg")
_audio = PacketAudio()
CURRENT_GAME = None


def apply_audio_settings(game):
    _audio.set_music(0 if game.music_muted else game.music_volume)
    _audio.set_effects(0 if game.sfx_muted else game.sfx_volume)


def start_bgm():
    _audio.start(INTRO_PATH, BGM_PATH, MUSIC_END)


def _start_bgm_loop():
    _audio.loop(BGM_PATH)


def play_sfx(name):
    if CURRENT_GAME is not None and not CURRENT_GAME.sfx_muted:
        _audio.play(name)


class Game:
    """Gesamter Spielzustand + Spiellogik (Single Source of Truth).

    Hält ausschließlich Daten und Regeln — kennt keine pygame-Surfaces und
    zeichnet nichts. Die draw_*-Funktionen lesen aus einer Game-Instanz und
    rendern auf das globale `screen`. Pro Prozess existiert genau eine Instanz,
    zusätzlich referenziert über das Modul-Global CURRENT_GAME (damit play_sfx
    die Stummschaltung kennt).

    Wichtige Zustands-Gruppen (Details an den Feldern in __init__):
        Währungen/Fortschritt  packets, total_packets, owned, prestige,
                               prestige_mult, rfc_points, research_done,
                               rfc_upgrades, unlocked
        Laufende Effekte       event/event_until/event_choice, click_buff_until
        TCP-Handshake          hs_* (Skillshot-Minispiel über dem Klick-Kreis)
        Minispiele             minigame (siehe unten), challenge_cooldown
        UI/Overlays            state, tab, show_* Flags, *_scroll
        Statistik/Achievements total_clicks, hs_success, achievements, …

    Abgeleitete Werte sind Properties (pps, click_power, rfc_rate, fx …) und
    werden bei Bedarf neu berechnet; Forschungs-/Shop-Effekte sind in `fx`
    gecacht und via _invalidate_fx() nach jeder Änderung zu verwerfen.

    self.minigame ist None oder ein Dict, dessen Felder vom "type" abhängen.
    Gemeinsame Felder aller Typen:
        type        Minispiel-Typ-String (siehe TIER_CHALLENGE)
        target      uid des Tiers, das bei Sieg freigeschaltet wird
        lives       verbleibende Leben
        result      None | "won" | "lost"  (nach result_at folgt _finish)
        result_at   ms-Zeitstempel des Ergebnisses
        tutorial    True solange das Erklär-Overlay sichtbar ist
    Typ-spezifische Felder (Auswahl):
        cable_patch        cables[], dragging_idx, start_time
        frame_forwarder    score, frame, next_spawn
        route_table        score, packet_ip, correct, timer_start/ms, feedback
        packet_inspector   rules, score, packet, deadline, time_per_pkt, feedback
        dns_resolver       score, query{zone,name,options,correct}, timer_*, feedback
        load_balancer      score, loads[3], request{weight}, timer_*, feedback
    """

    def __init__(self, *, reset_from=None):
        global CURRENT_GAME
        CURRENT_GAME = self

        self.packets = 0.0
        self.total_packets = 0.0
        self.owned = {}
        self.prestige = 0
        self.prestige_mult = 1.0
        self.ascension_ms = 0
        self.rfc_points = 0.0
        self.research_done = set()
        self.event = None
        self.event_until = 0
        self.event_choice = None  # offene Entscheidung (Dict) oder None
        self.deferred_zeroday = False  # Risiko eines verschobenen Patches
        self.next_event = pygame.time.get_ticks() + 45_000
        self.shop_scroll = 0
        self.tab = "upgrades"
        self._last_save = pygame.time.get_ticks()
        self.floats = []
        self.net_packets = []
        self.ddos_packets = []
        self.ddos_spawn_timer = 0
        self.click_pulse = 0.0
        self.delivery_ms = 0
        self.click_shockwaves = []  # [{"age":ms, "ttl":ms, "col":(r,g,b)}]
        self.show_debug = False

        # TCP-Handshake
        self.hs_state = None  # None | "syn" | "synack" | "ack"
        self.hs_started = 0  # ms timestamp aktueller Phase
        self.hs_next = pygame.time.get_ticks() + 60_000
        self.hs_combo = 0
        self.hs_perfects = 0  # PERFEKT-Hits in aktueller Sequenz
        self.click_buff_until = 0  # ms timestamp – Klick-Multiplikator aktiv bis

        # Tier-Unlock-Challenges
        self.unlocked = set()  # alle Tiers gelockt, hub via Cable-Patch
        self.minigame = None  # None oder Minigame-State-Dict
        self.training_best = {}  # Bestzeit je Minispiel in Millisekunden
        self.challenge_cooldown = {}  # uid -> ms timestamp bis wann gesperrt
        self.mg_tutorials_seen = set()  # Minigame-Typen für die das Tutorial schon gezeigt wurde

        # RFC-Forschung: erst nach Firewall-Kauf zugänglich
        self.rfc_unlocked = False
        self.show_rfc_intro = False

        # Einführungs-Popup: nur beim allerersten Start
        self.show_intro = True

        self._fx_cache = None  # cached research effects

        # Statistiken (persistent, ueberleben Prestige)
        self.total_clicks = 0
        self.minigames_won = 0
        self.hs_success = 0  # erfolgreiche Handshakes
        self.best_combo = 0  # hoechste je erreichte HS-Combo
        self.events_seen = 0  # ausgeloeste Netzwerk-Events
        self.play_secs = 0.0  # aktive Spielzeit in Sekunden

        # Achievements + Toast-Benachrichtigungen
        self.achievements = set()  # ids erreichter Achievements
        self.ach_toasts = []  # [{"name":str,"col":rgb,"born":ms}]

        # Offline-Progress (beim Laden befuellt)
        self.show_offline = False
        self.offline_gain = 0.0
        self.offline_rfc = 0.0
        self.offline_secs = 0

        # Verkehrskurve und Shopansicht gelten nur für diese Sitzung.
        self.buy_mode = 1  # 1 | 10 | 100 | "max"
        self.shop_scroll_target = 0.0
        self.pps_history = [0.0] * 48
        self.click_history = [0.0] * 48
        self.pps_peak = 0.0
        self._pps_sample_acc = 0.0
        self._click_burst_acc = 0.0
        self._ambient_log_timer = 4500.0
        self.noc_logs = []

        # RFC-Shop: wiederholbare Upgrades (id -> Stufe), ueberlebt Prestige
        self.rfc_upgrades = {}
        self.show_rfc_shop = False

        # Stats/Achievement-Screen: Ruecksprungziel merken
        self.prev_state = "menu"

        self.state = "menu"  # "menu" | "playing" | "training" | "settings" | "credits" | "stats"
        self.credit_page = 0
        self.music_muted = False
        self.sfx_muted = False
        self.music_volume = DEFAULT_MUSIC_VOLUME
        self.sfx_volume = DEFAULT_SFX_VOLUME
        self.reduced_motion = False
        self.res_idx = 0
        self.fps_idx = 1
        self.fullscreen = False

        self.log_view = False
        self.menu_focus = None
        self.key_focus = None
        self.hover_ms = 0
        self.dragging = None
        self.drag_offset = 0
        self.notice = None
        self.dialog = None
        self.exit_failed = False
        self.decision_shown = None
        self.decision_ready = 0
        self.blocked_click = None
        self.claimed_at = -1000
        self.focus_lost = False
        self.show_help = False
        self.paused_for_focus = False
        self.running = True
        self.contract = None
        self.writer = reset_from.writer if reset_from is not None else None
        if reset_from is None:
            self.load()
        else:
            self._slot = reset_from._slot
            for key in (
                "music_muted",
                "sfx_muted",
                "music_volume",
                "sfx_volume",
                "reduced_motion",
                "fullscreen",
                "fps_idx",
                "res_idx",
            ):
                setattr(self, key, getattr(reset_from, key))
        self.has_started = not self.show_intro or bool(self.total_packets)
        if self.contract is None:
            self.contract = self._new_contract(0)
        self.add_log(f"AS {64512 + self.prestige} online", GREEN_C)
        self.add_log("Globale Verbindung hergestellt", CYAN_C)
        apply_audio_settings(self)
        apply_display_settings(self)

    # ── Forschungs-Effekte ───────────────────────────────────────────
    def _compute_fx(self):
        """Aggregiert alle dauerhaften Multiplikatoren aus Forschung + RFC-Shop
        zu einem fx-Dict. Jeder RESEARCH-Effekt multipliziert seinen Key; die
        wiederholbaren RFC-Shop-Upgrades kommen additiv-pro-Stufe dazu. Ergebnis
        wird in fx gecacht (siehe Property fx / _invalidate_fx). Neue Effekt-Art
        = hier einen Default-Key ergänzen UND ihn an der Wirkungsstelle anwenden."""
        fx = {
            "click_mult": 1.0,
            "pps_mult": 1.0,
            "all_mult": 1.0,
            "neg_dur": 1.0,
            "neg_eff": 1.0,
            "cdn_mult": 1.0,
            "prestige_bonus": 1.0,
            # Tier-5-Ast "Betrieb & Automation"
            "rfc_mult": 1.0,
            "offline_mult": 1.0,
            "hs_mult": 1.0,
        }
        for r in RESEARCH:
            if r["id"] in self.research_done:
                fx[r["effect"]] *= r["val"]
        # RFC-Shop: wiederholbare Multiplikator-Upgrades
        fx["click_mult"] *= 1 + RFC_OC_STEP * self.rfc_upgrades.get("overclock", 0)
        fx["pps_mult"] *= 1 + RFC_PP_STEP * self.rfc_upgrades.get("pipelining", 0)
        return fx

    @property
    def fx(self):
        if self._fx_cache is None:
            self._fx_cache = self._compute_fx()
        return self._fx_cache

    def _invalidate_fx(self):
        self._fx_cache = None

    # ── Achievements ─────────────────────────────────────────────────
    def _sync_achievements(self, silent=False):
        """Prueft alle Achievements. Neu erreichte werden gemerkt; bei
        silent=False zusaetzlich als Toast eingeblendet und vertont.
        silent=True nutzt das Laden, damit Altspielstaende nicht eine
        Flut von Benachrichtigungen ausloesen."""
        for a in ACHIEVEMENTS:
            if a["id"] in self.achievements:
                continue
            if a["check"](self):
                self.achievements.add(a["id"])
                if not silent:
                    born = pygame.time.get_ticks()
                    if self.ach_toasts:
                        born = max(born, self.ach_toasts[-1]["born"] + ACH_TOAST_MS)
                    self.ach_toasts.append({"name": a["name"], "col": a["col"], "born": born})
                    play_sfx("achievement")

    # ── RFC-Generierung ──────────────────────────────────────────────
    @property
    def rfc_rate(self):
        """RFC-Punkte pro Sekunde. 0 bis RFC freigeschaltet ist (erste Firewall).
        Steigt mit jedem unterschiedlichen besessenen Tier und je abgeschlossener
        Forschung, skaliert mit dem Monitoring-Bonus (rfc_mult)."""
        if not self.rfc_unlocked:
            return 0.0
        unique = sum(1 for u in UPGRADES if self.owned.get(u["id"], 0) > 0)
        return (0.08 * unique + 0.02 * len(self.research_done)) * self.fx["rfc_mult"]

    # ── Pakete/s ─────────────────────────────────────────────────────
    def raw_pps(self):
        """Basis-Pakete/s aus allen besessenen Tiers, inkl. Forschungs-/Shop-
        Multiplikatoren (pps_mult, all_mult, cdn_mult), aber OHNE Prestige und
        OHNE Event-Effekte. Grundlage für pps, pps_drain und Offline-Ertrag."""
        total = 0.0
        cdn_m = self.fx["cdn_mult"]
        for u in UPGRADES:
            cnt = self.owned.get(u["id"], 0)
            if cnt == 0:
                continue
            up = u["pps"] * cnt
            if u.get("cdn"):
                up *= cdn_m
            total += up
        return total * self.fx["pps_mult"] * self.fx["all_mult"]

    @property
    def pps(self):
        """Effektive Pakete/s: raw_pps × Prestige × aktiver Event-Multiplikator.
        Negative-Event-Wirkung wird durch neg_eff (Zero-Trust-Forschung)
        abgemildert. Diebstahl-Events (pps_m<0) werden NICHT hier, sondern
        separat über pps_drain abgezogen."""
        base = self.raw_pps() * self.prestige_mult
        if self.event and self.event.get("pps_m", 1) >= 0:
            base *= self.event_factor(self.event, "pps_m")
        return base

    def event_factor(self, ev, key):
        """Anzeige und Produktion verwenden dieselbe Störungsminderung."""
        factor = ev.get(key, 1)
        if ev.get("negative") and factor < 1:
            if factor < 0:
                return factor * self.fx["neg_eff"]
            return 1 - (1 - factor) * self.fx["neg_eff"]
        return factor

    def event_duration(self, ev):
        seconds = ev["dur"]
        if ev.get("negative") and seconds > 0:
            return max(1, int(seconds * self.fx["neg_dur"]))
        return seconds

    @property
    def pps_drain(self):
        if self.event and self.event.get("pps_m", 1.0) < 0:
            return abs(self.event_factor(self.event, "pps_m")) * self.raw_pps() * self.prestige_mult
        return 0.0

    @property
    def base_click_power(self):
        """Klickstärke ohne zeitlich begrenzte Events und Handshake-Buffs."""
        # Der Hardwareanteil enthält den globalen Bonus bereits.
        base = (self.fx["all_mult"] + self.raw_pps() * 0.1) * self.prestige_mult
        return base * self.fx["click_mult"]

    def _event_click_power(self):
        """Klickstärke mit laufendem Event, vor dem Handshake-Bonus."""
        base = self.base_click_power
        if self.event:
            base *= self.event_factor(self.event, "clk_m")
        return base

    @property
    def click_power(self):
        mult = HS_PERFECT_BUFF_MULT if self.click_buff_remaining else 1.0
        return self._event_click_power() * mult

    @property
    def base_passive_rate(self):
        """Dauerhafte Pakete/s aus Hardware und automatischen Klicks."""
        auto = self.rfc_upgrades.get("autoresolver", 0) * RFC_AUTO_STEP
        return self.raw_pps() * self.prestige_mult + auto * self.base_click_power

    @property
    def passive_rate(self):
        """Aktuelle Netto-Pakete/s einschließlich Events und Auto-Resolver."""
        auto = self.rfc_upgrades.get("autoresolver", 0) * RFC_AUTO_STEP
        return self.pps - self.pps_drain + (auto * self.click_power if auto else 0)

    @property
    def click_buff_remaining(self):
        return max(0, self.click_buff_until - pygame.time.get_ticks())

    # ── Upgrade-Preis ────────────────────────────────────────────────
    def upgrade_price(self, uid):
        """Aktueller Kaufpreis eines Tiers: base_price × 1.20^(bereits besessen)."""
        u = next(u for u in UPGRADES if u["id"] == uid)
        return int(u["base_price"] * (1.20 ** self.owned.get(uid, 0)))

    # ── Forschung verfügbar? ─────────────────────────────────────────
    def can_research(self, rid):
        r = next(r for r in RESEARCH if r["id"] == rid)
        if rid in self.research_done:
            return False
        if self.rfc_points < r["cost"]:
            return False
        return all(p in self.research_done for p in r["prereqs"])

    def prereqs_met(self, rid):
        r = next(r for r in RESEARCH if r["id"] == rid)
        return all(p in self.research_done for p in r["prereqs"])

    # ── NOC Console-Log ───────────────────────────────────────────────
    def add_log(self, msg: str, col=DIM):
        """Fügt eine zeitgestempelte Telemetrie-Zeile zum BGP-Console-Ticker hinzu."""
        ts = time.strftime("%H:%M:%S")
        self.noc_logs.append((f"[{ts}] {msg}", col))
        if len(self.noc_logs) > 6:
            self.noc_logs = self.noc_logs[-6:]

    # ── Routing-Aufträge ──────────────────────────────────────────────
    def _new_contract(self, completed):
        starter = (
            not completed
            and not self.prestige
            and not self.owned
            and self.total_packets < UPGRADES[0]["base_price"]
        )
        return RouteContract.issue(
            completed, self.base_passive_rate, self.base_click_power, self.rfc_rate, starter=starter
        )

    def _advance_contract(self, produced):
        if self.contract.advance(produced):
            play_sfx("route_ready")

    def claim_contract(self):
        """Einmalig auszahlen und die nächste Etappe ohne Übertrag starten."""
        route = self.contract
        if not route.ready:
            return False
        self.packets += route.reward
        self.total_packets += route.reward
        self.rfc_points += route.rfc_reward
        self.contract = self._new_contract(route.completed + 1)
        if not self.reduced_motion:
            self.delivery_ms = 850
        amount = f"+{fmt(route.reward)} Pakete"
        if route.rfc_reward:
            amount += f"  +{route.rfc_reward} RFC"
        self.add_log(f"{route.origin} → {route.destination}  {amount}", GREEN_C)
        play_sfx("route_claim")
        self.request_save()
        return True

    # ── Aktionen ─────────────────────────────────────────────────────
    def click(self, mx, my):
        earned = self.click_power
        self.total_clicks += 1
        self.packets += earned
        self.total_packets += earned
        self._advance_contract(earned)
        self.click_pulse = 1.0
        self._click_burst_acc += earned
        # Der Stoß breitet sich vom Sockel nach außen aus.
        buff_active = self.click_buff_remaining > 0
        sw_col = GOLD if buff_active else CYAN_C
        if not self.reduced_motion:
            self.click_shockwaves.append({"age": 0, "ttl": 620, "col": sw_col})
        if len(self.click_shockwaves) > 8:
            self.click_shockwaves = self.click_shockwaves[-8:]
        play_sfx("boost" if buff_active else "click")
        col = GOLD if buff_active or (self.event and self.event.get("clk_m", 1) > 1) else CYAN_C
        lane = (self.total_clicks - 1) % 4 if not self.reduced_motion else 0
        self.floats[:] = [f for f in self.floats if f.lane != lane]
        self.floats.append(FloatingText(hud.TARGET, lane, f"+{fmt(earned)}", col))
        if self.tab == "upgrades" and not self.reduced_motion:
            for i, item in enumerate(UPGRADES):
                card = hud.shop_rect(self, i)
                if self.owned.get(item["id"]) and hud.SHOP.collidepoint(card.center):
                    self.net_packets.append(
                        NetPacket(*hud.TARGET, card.x + 43, card.centery, item["col"])
                    )
                    self.net_packets = self.net_packets[-8:]
                    break

    # ── TCP-Handshake ────────────────────────────────────────────────
    def _hs_packet_pos(self, now):
        """Aktuelle Paketposition auf der Leitung, oder None wenn Paket draussen."""
        if self.hs_state not in ("syn", "synack", "ack"):
            return None
        x1, x2, y = hud.handshake_line()
        t = (now - self.hs_started) / HS_TRAVEL_MS
        if t < 0 or t > 1.0:
            return None
        if self.hs_state == "synack":
            x = x2 - (x2 - x1) * t  # rechts -> links
        else:
            x = x1 + (x2 - x1) * t  # links -> rechts
        return (int(x), y)

    def _hs_start_phase(self, phase, now):
        self.hs_state = phase
        self.hs_started = now

    def _update_handshake(self, now):
        if self.hs_state is None:
            if (
                now >= self.hs_next
                and self.total_packets > HS_MIN_TOTAL
                and not self.event
                and not self.event_choice
                and not self.deferred_zeroday
            ):
                self.hs_perfects = 0
                self._hs_start_phase("syn", now)
                play_sfx("hs_start")
            return
        # Paket hat das Ende der Leitung erreicht, ohne getroffen worden zu sein
        if now - self.hs_started > HS_TRAVEL_MS:
            self._handshake_fail()

    def try_hs_click(self, mx, my):
        """Klick-Hit-Test auf das fliegende Paket. True = vom Handshake konsumiert."""
        if self.hs_state not in ("syn", "synack", "ack"):
            return False
        now = pygame.time.get_ticks()
        pos = self._hs_packet_pos(now)
        if pos is None:
            return False
        px, py = pos
        if math.hypot(mx - px, my - py) > HS_PACKET_HIT:
            return False
        # Treffer! Sweet-Spot pruefen
        x1, x2, _ = hud.handshake_line()
        center = (x1 + x2) // 2
        perfect = abs(px - center) <= HS_HITZONE_W // 2
        if perfect:
            self.hs_perfects += 1
        if self.hs_state == "syn":
            play_sfx("syn")
            self._hs_start_phase("synack", now)
        elif self.hs_state == "synack":
            play_sfx("synack")
            self._hs_start_phase("ack", now)
        else:  # ack -> erfolgreich abgeschlossen
            self._handshake_success(mx, my)
        return True

    def _handshake_fail(self):
        _notify(
            self,
            "Versuche es gleich noch einmal.",
            title="TCP-Verbindung unterbrochen",
            icon="alert",
            col=RED_C,
        )
        self.add_log("TCP · Zeit abgelaufen", RED_C)
        self.hs_state = None
        self.hs_combo = 0
        self.hs_perfects = 0
        self.hs_next = pygame.time.get_ticks() + HS_RETRY_DELAY
        play_sfx("error")

    def _handshake_success(self, mx, my):
        self.hs_combo += 1
        self.hs_success += 1
        self.best_combo = max(self.best_combo, self.hs_combo)
        base = max(HS_BONUS_MIN * self.fx["all_mult"], self.pps * HS_BONUS_SECS)
        # Combo (sequenzuebergreifend) + Perfect-Bonus (innerhalb dieser Sequenz)
        mult = min(HS_COMBO_CAP, 1.0 + HS_COMBO_STEP * (self.hs_combo - 1))
        if self.hs_perfects == 3:
            mult *= 1.5  # alle drei Phasen im Sweet-Spot
        bonus = base * mult * self.fx["hs_mult"]
        self.packets += bonus
        self.total_packets += bonus
        self._advance_contract(bonus)
        tag = (
            " · 3× perfekt"
            if self.hs_perfects == 3
            else (f" · Serie ×{self.hs_combo}" if self.hs_combo > 1 else "")
        )
        _notify(self, f"+{fmt(bonus)} Pakete", title=f"TCP verbunden{tag}", icon="bolt", col=GOLD)
        self.add_log(f"TCP verbunden (+{fmt(bonus)} PKT){tag}", GOLD)
        if self.hs_perfects == 3:
            now = pygame.time.get_ticks()
            self.click_buff_until = max(self.click_buff_until, now + HS_PERFECT_BUFF_MS)
        play_sfx("perfect" if self.hs_perfects == 3 else "link")
        self.hs_state = None
        self.hs_next = pygame.time.get_ticks() + random.randint(HS_NEXT_MIN, HS_NEXT_MAX)

    # ── Tier-Unlock-Minigame ─────────────────────────────────────────
    def needs_challenge(self, uid):
        """True, wenn das Tier eine (noch nicht bestandene) Unlock-Challenge hat."""
        return (uid in TIER_CHALLENGE) and (uid not in self.unlocked)

    def is_challenge_available(self, uid):
        """Progressives Gating: die Challenge eines Tiers ist erst spielbar, wenn
        die Challenge des in UPGRADES davorliegenden Challenge-Tiers bestanden
        (= im unlocked-Set) ist. Tiers ohne Challenge sind immer verfügbar."""
        if uid not in TIER_CHALLENGE:
            return True
        order = [u["id"] for u in UPGRADES if u["id"] in TIER_CHALLENGE]
        idx = order.index(uid)
        return idx == 0 or order[idx - 1] in self.unlocked

    def challenge_cd_left(self, uid):
        """Verbleibende Sperrzeit (ms) nach einer verlorenen Challenge."""
        return max(0, self.challenge_cooldown.get(uid, 0) - pygame.time.get_ticks())

    def start_minigame(self, uid):
        """Startet eine Freischaltung im Spiel oder eine Übung im Trainingsraum."""
        practice = self.state == "training"
        if self.minigame is not None or uid not in TIER_CHALLENGE:
            return
        if not practice and (
            not self.needs_challenge(uid)
            or not self.is_challenge_available(uid)
            or self.challenge_cd_left(uid) > 0
        ):
            return
        mg_type = TIER_CHALLENGE[uid]
        show_tutorial = practice or mg_type not in self.mg_tutorials_seen
        if mg_type == "frame_forwarder":
            self.minigame = {
                "type": "frame_forwarder",
                "target": uid,
                "score": 0,
                "lives": MG_FF_LIVES,
                "frame": None,
                "next_spawn": 0,
                "result": None,
                "result_at": 0,
                "tutorial": show_tutorial,
            }
        elif mg_type == "cable_patch":
            self.minigame = self._build_cable_patch(uid)
            self.minigame["tutorial"] = show_tutorial
        elif mg_type == "route_table":
            self.minigame = {
                "type": "route_table",
                "target": uid,
                "score": 0,
                "lives": MG_RT_LIVES,
                "packet_ip": None,
                "correct": None,
                "timer_start": 0,
                "timer_ms": MG_RT_TIME_MS,
                "next_spawn": pygame.time.get_ticks() + 600,
                "feedback": None,
                "result": None,
                "result_at": 0,
                "tutorial": show_tutorial,
            }
        elif mg_type == "packet_inspector":
            self.minigame = {
                "type": "packet_inspector",
                "target": uid,
                "rules": _pi_build_rules(),
                "score": 0,
                "lives": MG_PI_LIVES,
                "packet": None,
                "time_per_pkt": MG_PI_TIME_BASE,
                "deadline": 0,
                "next_spawn": pygame.time.get_ticks() + 600,
                "feedback": None,
                "result": None,
                "result_at": 0,
                "intro": True,
                "tutorial": show_tutorial,
            }
        elif mg_type == "dns_resolver":
            self.minigame = {
                "type": "dns_resolver",
                "target": uid,
                "score": 0,
                "lives": MG_DNS_LIVES,
                "query": None,
                "timer_start": 0,
                "timer_ms": MG_DNS_TIME_BASE,
                "next_spawn": pygame.time.get_ticks() + 600,
                "feedback": None,
                "result": None,
                "result_at": 0,
                "tutorial": show_tutorial,
            }
        elif mg_type == "load_balancer":
            self.minigame = {
                "type": "load_balancer",
                "target": uid,
                "score": 0,
                "lives": MG_LB_LIVES,
                "loads": [0.0] * MG_LB_POOLS,
                "request": None,
                "timer_start": 0,
                "timer_ms": MG_LB_TIME_BASE,
                "next_spawn": pygame.time.get_ticks() + 600,
                "feedback": None,
                "result": None,
                "result_at": 0,
                "tutorial": show_tutorial,
            }
        else:
            return
        if practice:
            self.minigame.update(practice=True, elapsed_ms=0)
        play_sfx("challenge")

    def begin_challenge(self):
        """Schließt die Anleitung und startet die volle Zeit für Aufgabe 1."""
        mg = self.minigame
        if not mg or not mg.get("tutorial"):
            return False
        mg["tutorial"] = False
        if not mg.get("practice"):
            self.mg_tutorials_seen.add(mg["type"])
            self.request_save()
        now = pygame.time.get_ticks()
        if mg["type"] == "cable_patch":
            mg["start_time"] = now
        else:
            mg["next_spawn"] = now if mg["type"] == "frame_forwarder" else now + 600
        return True

    def retry_training(self):
        mg = self.minigame
        if mg and mg.get("practice") and mg["result"] and self.state == "training":
            self._finish_minigame()
            self.start_minigame(mg["target"])
            self.begin_challenge()

    def _cp_band_perms(self):
        """Pro Band eine Nicht-Identitäts-Permutation → an jedem Band crossen Kabel."""
        non_identity = [[1, 0, 2], [0, 2, 1], [2, 1, 0], [1, 2, 0], [2, 0, 1]]
        # Möglichst unterschiedliche Permutationen aufeinanderfolgend
        result = []
        for _ in range(len(MG_CP_BAND_FRACS)):
            choices = [p for p in non_identity if not result or p != result[-1]]
            result.append(random.choice(choices))
        return result

    def _cp_apply_waypoints(self, cables, band_perms):
        """Setzt waypoints anhand der Band-Permutationen + leichtes Y-Jitter."""
        _, py = _ff_panel_rect()
        y_levels = [py + MG_CP_TOP_OFFSET + lvl * MG_CP_ROW_GAP for lvl in range(3)]
        anchor_x = _cp_anchor_pos(0)[0]
        slot_x = _cp_slot_pos(0)[0]
        band_xs = [int(anchor_x + (slot_x - anchor_x) * f) for f in MG_CP_BAND_FRACS]
        for c in cables:
            i = c["pc_idx"]
            wps = []
            for b, bx in enumerate(band_xs):
                lvl = band_perms[b][i]
                jitter = random.randint(-MG_CP_JITTER_Y, MG_CP_JITTER_Y)
                wps.append((bx, y_levels[lvl] + jitter))
            c["waypoints"] = wps

    def _build_cable_patch(self, uid):
        # Slot-Permutation (Endposition der losen Enden) – nur Zyklen
        slot_perm = random.choice([[1, 2, 0], [2, 0, 1]])
        colors = [BLUE_C, ORANGE_C, GREEN_C]
        cables = []
        for i in range(3):
            slot = _cp_slot_pos(slot_perm[i])
            cables.append(
                {
                    "pc_idx": i,
                    "color": colors[i],
                    "waypoints": [],  # gleich gefüllt
                    "end_pos": slot,
                    "start_pos": slot,
                    "slot_idx": slot_perm[i],
                    "placed_port": None,
                }
            )
        self._cp_apply_waypoints(cables, self._cp_band_perms())
        return {
            "type": "cable_patch",
            "target": uid,
            "lives": MG_CP_LIVES,
            "cables": cables,
            "dragging_idx": None,
            "start_time": pygame.time.get_ticks(),
            "result": None,
            "result_at": 0,
        }

    def _cp_reshuffle_curves(self):
        """Re-tangle aller noch nicht plazierten Kabel: neue Band-Permutationen + Jitter."""
        mg = self.minigame
        if mg is None or mg.get("type") != "cable_patch":
            return
        unplaced = [c for c in mg["cables"] if c["placed_port"] is None]
        if unplaced:
            self._cp_apply_waypoints(unplaced, self._cp_band_perms())

    def cp_key(self, key):
        """1–3 wählen den Stecker nach Zeile. A–C bezeichnen die Buchse."""
        mg = self.minigame
        if (
            not mg
            or mg["type"] != "cable_patch"
            or mg["dragging_idx"] is not None
            or not self._mg_input_open()
        ):
            return
        if pygame.K_1 <= key <= pygame.K_3:
            chosen = next(
                (
                    i
                    for i, cable in enumerate(mg["cables"])
                    if cable["slot_idx"] == key - pygame.K_1 and cable["placed_port"] is None
                ),
                None,
            )
            mg["keyboard_idx"] = chosen
            play_sfx("pickup" if chosen is not None else "back")
        elif pygame.K_a <= key <= pygame.K_c and mg.get("keyboard_idx") is not None:
            mg["dragging_idx"] = mg.pop("keyboard_idx")
            self.cp_release(_cp_port_pos(key - pygame.K_a))

    def cp_pickup(self, pos):
        mg = self.minigame
        if mg is None or mg.get("type") != "cable_patch":
            return
        if mg["dragging_idx"] is not None or not self._mg_input_open():
            return
        best_i, best_d = None, None
        for i, c in enumerate(mg["cables"]):
            if c["placed_port"] is not None:
                continue
            d = math.hypot(pos[0] - c["end_pos"][0], pos[1] - c["end_pos"][1])
            if d <= MG_CP_PICK_R and (best_d is None or d < best_d):
                best_i, best_d = i, d
        if best_i is not None:
            mg.pop("keyboard_idx", None)
            mg["dragging_idx"] = best_i
            play_sfx("pickup")

    def cp_drag(self, pos):
        mg = self.minigame
        if mg is None or mg.get("type") != "cable_patch":
            return
        if mg.get("tutorial") or mg["result"] is not None:
            return
        idx = mg["dragging_idx"]
        if idx is None:
            return
        mg["cables"][idx]["end_pos"] = pos

    def cp_release(self, pos):
        mg = self.minigame
        if mg is None or mg.get("type") != "cable_patch":
            return
        if not self._mg_input_open():
            return
        idx = mg["dragging_idx"]
        if idx is None:
            return
        cable = mg["cables"][idx]
        mg["dragging_idx"] = None
        target_port = None
        for port_i in range(3):
            ppos = _cp_port_pos(port_i)
            if math.hypot(pos[0] - ppos[0], pos[1] - ppos[1]) <= MG_CP_SNAP_R:
                target_port = port_i
                break
        if target_port is None:
            cable["end_pos"] = cable["start_pos"]
            return
        if target_port == cable["pc_idx"]:
            cable["placed_port"] = target_port
            cable["end_pos"] = _cp_socket_pos(target_port)
            play_sfx("plug")
            if all(c["placed_port"] is not None for c in mg["cables"]):
                self._mg_set_result("won")
        else:
            mg["lives"] -= 1
            cable["end_pos"] = cable["start_pos"]
            self._cp_reshuffle_curves()
            play_sfx("error")
            self._mg_check_end()

    def abort_minigame(self):
        if self.minigame is None:
            return
        if self.minigame.get("tutorial") or self.minigame.get("practice"):
            self.minigame = None
            return
        if self.minigame["result"] is not None:
            self._finish_minigame()
            return
        self._mg_apply_loss(self.minigame["target"])
        self.minigame = None
        self.request_save()
        play_sfx("back")

    @property
    def would_forfeit(self):
        mg = self.minigame
        return bool(mg and not mg.get("practice") and not mg["tutorial"] and not mg["result"])

    def save_on_exit(self):
        """Übernimmt den angekündigten Abbruch nur bei erfolgreichem Speichern."""
        if not self.would_forfeit:
            return self.save()
        packets, cooldowns = self.packets, self.challenge_cooldown.copy()
        self._mg_apply_loss(self.minigame["target"])
        if self.save():
            self.minigame = None
            return True
        self.packets, self.challenge_cooldown = packets, cooldowns
        return False

    def _mg_apply_loss(self, uid):
        self.packets *= 1.0 - MG_FAIL_COST
        self.challenge_cooldown[uid] = pygame.time.get_ticks() + MG_COOLDOWN_MS

    def _ff_make_frame(self, score):
        t = min(1.0, score / MG_FF_GOAL)
        fall_ms = MG_FF_FALL_BASE - (MG_FF_FALL_BASE - MG_FF_FALL_MIN) * (t**MG_FF_FALL_CURVE)
        vy = (MG_FF_ARENA_H - MG_FF_FRAME_H) / fall_ms
        port = random.choice(MG_FF_PORTS)
        target_col = MG_FF_PORTS.index(port)
        # Spawn in einer FALSCHEN Spalte, damit immer gesteuert werden muss
        choices = [i for i in range(len(MG_FF_PORTS)) if i != target_col]
        return {"port": port, "y": 0.0, "vy": vy, "col": random.choice(choices)}

    def _ff_respawn_ms(self, score):
        t = min(1.0, score / MG_FF_GOAL)
        return int(
            MG_FF_RESPAWN_BASE - (MG_FF_RESPAWN_BASE - MG_FF_RESPAWN_MIN) * (t**MG_FF_FALL_CURVE)
        )

    def _update_minigame(self, dt):
        """Tickt das aktive Minispiel (statt der normalen Spiel-Logik — siehe
        update()). Pausiert während des Tutorials; nach gesetztem result wird
        nach MG_RESULT_DELAY _finish_minigame() aufgerufen. Pro Typ ein Block.
        Neuer Typ: hier Timeout/Spawn/Fortschritt analog ergänzen."""
        mg = self.minigame
        if mg is None:
            return
        if mg.get("tutorial"):
            return
        now = pygame.time.get_ticks()

        if mg["result"] is not None:
            if not mg.get("practice") and now - mg["result_at"] >= MG_RESULT_DELAY:
                self._finish_minigame()
            return

        if mg["type"] == "cable_patch":
            if now - mg["start_time"] >= MG_CP_TIME_MS:
                self._mg_set_result("lost")
            return

        if mg["type"] == "frame_forwarder":
            if mg["frame"] is None and now >= mg["next_spawn"]:
                mg["frame"] = self._ff_make_frame(mg["score"])
            elif mg["frame"] is not None:
                # Die Zeit vor dem ersten sichtbaren Frame gehört zur Spawnpause.
                f = mg["frame"]
                f["y"] += f["vy"] * dt
                if f["y"] >= MG_FF_ARENA_H - MG_FF_FRAME_H:
                    self.ff_drop(automatic=True)

        if mg["type"] == "route_table":
            if mg.get("feedback") and now - mg["feedback"]["at"] > 600:
                mg["feedback"] = None
            if (
                mg["packet_ip"] is not None
                and mg.get("feedback") is None
                and now - mg["timer_start"] >= mg["timer_ms"]
            ):
                mg["lives"] -= 1
                mg["feedback"] = {
                    "type": "timeout",
                    "clicked": -1,
                    "correct": mg["correct"],
                    "at": now,
                }
                mg["last_ip"] = mg["packet_ip"]
                mg["packet_ip"] = None
                mg["next_spawn"] = now + 700
                play_sfx("error")
                self._mg_check_end()
            if mg["packet_ip"] is None and not mg["feedback"] and now >= mg["next_spawn"]:
                ip = _rt_random_ip()
                mg["packet_ip"] = ip
                mg["correct"] = _rt_match_route(ip)
                mg["timer_start"] = now
                t = min(1.0, mg["score"] / MG_RT_GOAL)
                mg["timer_ms"] = int(MG_RT_TIME_MS - (MG_RT_TIME_MS - MG_RT_TIME_MIN) * t)

        if mg["type"] == "packet_inspector":
            # Feedback-Phase ablaufen lassen
            if mg.get("feedback") and now - mg["feedback"]["at"] > MG_PI_FLASH_MS:
                mg["feedback"] = None
            # Timeout: aktives Paket, kein Feedback, deadline überschritten
            if mg["packet"] is not None and mg.get("feedback") is None and now >= mg["deadline"]:
                mg["lives"] -= 1
                mg["feedback"] = {
                    "type": "timeout",
                    "verdict": None,
                    "expected": mg["packet"]["expected"],
                    "matched_rule": mg["packet"]["matched_rule"],
                    "at": now,
                }
                mg["last_packet"] = mg["packet"]
                mg["packet"] = None
                mg["next_spawn"] = now + MG_PI_NEXT_DELAY
                play_sfx("error")
                self._mg_check_end()
            # Spawn neues Paket
            if mg["packet"] is None and not mg["feedback"] and now >= mg["next_spawn"]:
                mg["packet"] = _pi_make_packet(mg["rules"], mg["score"])
                # Erstes Paket bekommt Bonuszeit
                bonus = MG_PI_INTRO_BONUS if mg.get("intro") else 0
                mg["intro"] = False
                mg["window_ms"] = mg["time_per_pkt"] + bonus
                mg["deadline"] = now + mg["window_ms"]

        if mg["type"] == "dns_resolver":
            if mg.get("feedback") and now - mg["feedback"]["at"] > 600:
                mg["feedback"] = None
            if (
                mg["query"] is not None
                and mg.get("feedback") is None
                and now - mg["timer_start"] >= mg["timer_ms"]
            ):
                mg["lives"] -= 1
                mg["feedback"] = {
                    "type": "timeout",
                    "clicked": -1,
                    "correct": mg["query"]["correct"],
                    "at": now,
                }
                mg["last_query"] = mg["query"]
                mg["query"] = None
                mg["next_spawn"] = now + 700
                play_sfx("error")
                self._mg_check_end()
            if mg["query"] is None and not mg["feedback"] and now >= mg["next_spawn"]:
                mg["query"] = _dns_make_query()
                mg["timer_start"] = now
                t = min(1.0, mg["score"] / MG_DNS_GOAL)
                mg["timer_ms"] = int(MG_DNS_TIME_BASE - (MG_DNS_TIME_BASE - MG_DNS_TIME_MIN) * t)

        if mg["type"] == "load_balancer":
            # Passiver Last-Abfluss aller Pools
            for i in range(MG_LB_POOLS):
                mg["loads"][i] = max(0.0, mg["loads"][i] - MG_LB_DRAIN * dt)
            if mg.get("feedback") and now - mg["feedback"]["at"] > 500:
                mg["feedback"] = None
            if (
                mg["request"] is not None
                and mg.get("feedback") is None
                and now - mg["timer_start"] >= mg["timer_ms"]
            ):
                mg["lives"] -= 1
                mg["feedback"] = {"type": "timeout", "pool": -1, "at": now}
                mg["request"] = None
                mg["next_spawn"] = now + 600
                play_sfx("error")
                self._mg_check_end()
            if mg["request"] is None and not mg["feedback"] and now >= mg["next_spawn"]:
                w = (
                    MG_LB_W_BASE
                    + mg["score"] * MG_LB_W_STEP
                    + random.uniform(-MG_LB_W_JITTER, MG_LB_W_JITTER)
                )
                mg["request"] = {"weight": round(max(12.0, min(60.0, w)))}
                mg["timer_start"] = now
                t = min(1.0, mg["score"] / MG_LB_GOAL)
                mg["timer_ms"] = int(MG_LB_TIME_BASE - (MG_LB_TIME_BASE - MG_LB_TIME_MIN) * t)

    def ff_drop(self, *, automatic=False):
        """Leitet den aktuellen Frame sofort oder bei Bodenkontakt weiter."""
        mg = self.minigame
        if (
            not mg
            or mg["type"] != "frame_forwarder"
            or not mg["frame"]
            or not self._mg_input_open()
        ):
            return
        f = mg["frame"]
        if not automatic and "moved" not in f:
            # Ein zweiter Druck auf die Starttaste darf kein Leben kosten.
            return
        now = pygame.time.get_ticks()
        correct = MG_FF_PORTS[f["col"]] == f["port"]
        mg["landing"] = {"at": now, "col": f["col"], "y": f["y"], "correct": correct}
        mg["frame"] = None
        if correct:
            mg["score"] += 1
            play_sfx("correct")
            if mg["score"] >= MG_FF_GOAL:
                self._mg_set_result("won")
        else:
            mg["lives"] -= 1
            play_sfx("error")
            self._mg_check_end()
        mg["next_spawn"] = now + self._ff_respawn_ms(mg["score"])

    def mg_move(self, direction):
        """Wechselt die Spur. Nur die Darstellung interpoliert die Bewegung."""
        mg = self.minigame
        if mg is None or mg["result"] is not None or mg["type"] != "frame_forwarder":
            return
        f = mg["frame"]
        if not f or not direction:
            return
        new_col = f["col"] + direction
        if 0 <= new_col < len(MG_FF_PORTS):
            f["from"] = f["col"]
            f["moved"] = pygame.time.get_ticks()
            f["col"] = new_col
            play_sfx("move")

    def _mg_check_end(self):
        mg = self.minigame
        if mg is None or mg["result"] is not None:
            return
        if mg["lives"] <= 0:
            self._mg_set_result("lost")

    def _mg_input_open(self):
        """Auch Eingaben auf der Zeitgrenze als Ablauf werten."""
        mg = self.minigame
        if mg.get("tutorial") or mg["result"] is not None or mg.get("feedback"):
            return False
        if "start_time" in mg:
            deadline = mg["start_time"] + MG_CP_TIME_MS
        elif mg.get("timer_start"):
            deadline = mg["timer_start"] + mg["timer_ms"]
        else:
            deadline = mg.get("deadline")
        if deadline and pygame.time.get_ticks() >= deadline:
            self._update_minigame(0)
            return False
        return True

    def rt_click(self, route_idx):
        mg = self.minigame
        if mg is None or mg.get("type") != "route_table":
            return
        if (
            not 0 <= route_idx < len(_rt_routes())
            or mg["packet_ip"] is None
            or not self._mg_input_open()
        ):
            return
        now = pygame.time.get_ticks()
        mg["last_ip"] = mg["packet_ip"]
        if route_idx == mg["correct"]:
            mg["score"] += 1
            mg["feedback"] = {
                "type": "correct",
                "clicked": route_idx,
                "correct": route_idx,
                "at": now,
            }
            mg["packet_ip"] = None
            mg["next_spawn"] = now + 500
            play_sfx("correct")
            if mg["score"] >= MG_RT_GOAL:
                self._mg_set_result("won")
        else:
            mg["lives"] -= 1
            mg["feedback"] = {
                "type": "wrong",
                "clicked": route_idx,
                "correct": mg["correct"],
                "at": now,
            }
            mg["packet_ip"] = None
            mg["next_spawn"] = now + 700
            play_sfx("error")
            self._mg_check_end()

    def pi_decide(self, verdict):
        """verdict: 'allow' | 'drop'"""
        mg = self.minigame
        if mg is None or mg.get("type") != "packet_inspector":
            return
        if mg["packet"] is None or not self._mg_input_open():
            return
        now = pygame.time.get_ticks()
        pkt = mg["packet"]
        mg["last_packet"] = pkt
        correct = verdict == pkt["expected"]
        if correct:
            mg["score"] += 1
            mg["time_per_pkt"] = max(MG_PI_TIME_MIN, mg["time_per_pkt"] - MG_PI_TIME_STEP)
            mg["feedback"] = {
                "type": "correct",
                "verdict": verdict,
                "expected": pkt["expected"],
                "matched_rule": pkt["matched_rule"],
                "at": now,
            }
            play_sfx("correct")
            if mg["score"] >= MG_PI_GOAL:
                self._mg_set_result("won")
        else:
            mg["lives"] -= 1
            mg["feedback"] = {
                "type": "wrong",
                "verdict": verdict,
                "expected": pkt["expected"],
                "matched_rule": pkt["matched_rule"],
                "at": now,
            }
            play_sfx("error")
            self._mg_check_end()
        mg["packet"] = None
        mg["next_spawn"] = now + MG_PI_NEXT_DELAY

    def dns_pick(self, idx):
        """idx: gewaehlte Antwort-Option (IP) im DNS-Resolver."""
        mg = self.minigame
        if mg is None or mg.get("type") != "dns_resolver":
            return
        if not 0 <= idx < MG_DNS_ZONE_N or mg["query"] is None or not self._mg_input_open():
            return
        mg["last_query"] = mg["query"]
        now = pygame.time.get_ticks()
        correct_idx = mg["query"]["correct"]
        if idx == correct_idx:
            mg["score"] += 1
            mg["feedback"] = {"type": "correct", "clicked": idx, "correct": correct_idx, "at": now}
            mg["query"] = None
            mg["next_spawn"] = now + 450
            play_sfx("correct")
            if mg["score"] >= MG_DNS_GOAL:
                self._mg_set_result("won")
        else:
            mg["lives"] -= 1
            mg["feedback"] = {"type": "wrong", "clicked": idx, "correct": correct_idx, "at": now}
            mg["query"] = None
            mg["next_spawn"] = now + 700
            play_sfx("error")
            self._mg_check_end()

    def lb_assign(self, idx):
        """idx: Backend-Pool, dem der aktuelle Request zugewiesen wird."""
        mg = self.minigame
        if mg is None or mg.get("type") != "load_balancer":
            return
        if mg["request"] is None or not self._mg_input_open():
            return
        if not (0 <= idx < MG_LB_POOLS):
            return
        now = pygame.time.get_ticks()
        w = mg["request"]["weight"]
        if mg["loads"][idx] + w <= 100.0:
            mg["loads"][idx] += w
            mg["score"] += 1
            mg["feedback"] = {"type": "correct", "pool": idx, "at": now}
            mg["request"] = None
            mg["next_spawn"] = now + 300
            play_sfx("correct")
            if mg["score"] >= MG_LB_GOAL:
                self._mg_set_result("won")
        else:
            mg["lives"] -= 1
            mg["feedback"] = {"type": "overflow", "pool": idx, "at": now}
            mg["request"] = None
            mg["next_spawn"] = now + 600
            play_sfx("error")
            self._mg_check_end()

    def mg_option(self, idx):
        """Einheitlicher Options-Handler fuer die Zahltasten 1–4 / Klicks."""
        mg = self.minigame
        if not mg or mg.get("tutorial") or mg["result"] or idx < 0:
            return
        t = mg["type"]
        if t == "frame_forwarder" and mg["frame"] and idx < len(MG_FF_PORTS):
            if idx == mg["frame"]["col"]:
                self.ff_drop()
            else:
                self.mg_move(idx - mg["frame"]["col"])
        elif t == "route_table" and idx < len(_rt_routes()):
            self.rt_click(idx)
        elif t == "packet_inspector" and idx < 2:
            self.pi_decide(("allow", "drop")[idx])
        elif t == "dns_resolver":
            self.dns_pick(idx)
        elif t == "load_balancer":
            self.lb_assign(idx)

    def _mg_set_result(self, result):
        """Markiert Sieg/Niederlage ("won"/"lost"). Das Ergebnis bleibt für
        MG_RESULT_DELAY ms sichtbar, danach räumt _finish_minigame() auf."""
        mg = self.minigame
        if not mg or mg["result"] is not None:
            return
        mg["result"] = result
        mg["result_at"] = pygame.time.get_ticks()
        mg["frame"] = None
        self._settle_minigame()
        play_sfx("win" if result == "won" else "lose")

    def _settle_minigame(self):
        """Sichert das Ergebnis bereits vor der Animation, genau einmal."""
        mg = self.minigame
        if not mg or not mg["result"] or mg.get("settled"):
            return
        mg["settled"] = True
        target = mg["target"]
        if mg.get("practice"):
            if mg["result"] == "won":
                elapsed = max(1, round(mg["elapsed_ms"]))
                previous = self.training_best.get(target)
                if previous is None or elapsed < previous:
                    self.training_best[target] = elapsed
                    mg["record"] = True
                    self.request_save()
            return
        if mg["result"] == "won":
            self.minigames_won += 1
            self.unlocked.add(target)
        else:
            self._mg_apply_loss(target)
        self.request_save()

    def _finish_minigame(self):
        self._settle_minigame()
        self.minigame = None

    def buy_upgrade(self, uid):
        price = self.upgrade_price(uid)
        if self.packets < price:
            return False
        self.packets -= price
        self.owned[uid] = self.owned.get(uid, 0) + 1
        self._invalidate_fx()
        play_sfx("buy")
        u = next((x for x in UPGRADES if x["id"] == uid), None)
        if u:
            self.add_log(f"{u['name']} gekauft · {self.owned[uid]} aktiv", u["col"])
        # Erstkauf einer Firewall schaltet RFC-Forschung frei
        if uid == "firewall" and not self.rfc_unlocked:
            self.rfc_unlocked = True
            self.show_rfc_intro = True
            self.add_log("RFC-FORSCHUNG FREIGESCHALTET", RFC_COL)
            play_sfx("research")
            self.request_save()
        return True

    def bulk_upgrade_info(self, uid, mode=None):
        """Berechnet (anzahl, gesamtpreis) für den aktuellen Bulk-Buy-Modus (1/10/100/'max')."""
        if mode is None:
            mode = self.buy_mode
        u = next(u for u in UPGRADES if u["id"] == uid)
        owned = self.owned.get(uid, 0)
        base = u["base_price"]
        if mode == "max":
            total = 0
            cnt = 0
            while cnt < 500:
                nxt = int(base * (1.20 ** (owned + cnt)))
                if total + nxt > self.packets:
                    break
                total += nxt
                cnt += 1
            if cnt == 0:
                return 1, int(base * (1.20**owned))
            return cnt, total
        n = int(mode)
        total = sum(int(base * (1.20 ** (owned + k))) for k in range(n))
        return n, total

    def buy_upgrade_bulk(self, uid, mode=None):
        """Kauft 1, 10, 100 oder MAX Einheiten eines Upgrades atomar."""
        cnt, total = self.bulk_upgrade_info(uid, mode)
        if cnt <= 0 or self.packets < total:
            return False
        if cnt == 1:
            return self.buy_upgrade(uid)
        self.packets -= total
        self.owned[uid] = self.owned.get(uid, 0) + cnt
        self._invalidate_fx()
        play_sfx("bulk")
        u = next((x for x in UPGRADES if x["id"] == uid), None)
        if u:
            self.add_log(f"{cnt} × {u['name']} gekauft", u["col"])
        if uid == "firewall" and not self.rfc_unlocked:
            self.rfc_unlocked = True
            self.show_rfc_intro = True
            self.add_log("RFC-FORSCHUNG FREIGESCHALTET", RFC_COL)
            play_sfx("research")
            self.request_save()
        return True

    def do_research(self, rid):
        r = next(r for r in RESEARCH if r["id"] == rid)
        if not self.can_research(rid):
            return False
        self.rfc_points -= r["cost"]
        self.research_done.add(rid)
        self._invalidate_fx()
        play_sfx("research")
        _notify(
            self,
            r.get("detail", r["desc"]),
            title=r["name"] + " erforscht",
            icon="research",
            col=RFC_COL,
        )
        self.add_log(f"{r['name']} erforscht", RFC_COL)
        return True

    # ── RFC-Shop (wiederholbare Upgrades) ────────────────────────────
    def rfc_upgrade_cost(self, uid):
        item = next(s for s in RFC_SHOP if s["id"] == uid)
        level = self.rfc_upgrades.get(uid, 0)
        return int(item["base"] * (item["mult"] ** level))

    def buy_rfc_upgrade(self, uid):
        cost = self.rfc_upgrade_cost(uid)
        if self.rfc_points < cost:
            return False
        self.rfc_points -= cost
        self.rfc_upgrades[uid] = self.rfc_upgrades.get(uid, 0) + 1
        self._invalidate_fx()
        play_sfx("buy")
        item = next((s for s in RFC_SHOP if s["id"] == uid), None)
        if item:
            _notify(
                self,
                item["desc"],
                title=f"{item['name']} · Stufe {self.rfc_upgrades[uid]}",
                icon="rfc",
                col=RFC_COL,
            )
            self.add_log(f"RFC-Shop · {item['name']} Stufe {self.rfc_upgrades[uid]}", item["col"])
        return True

    @property
    def prestige_target(self):
        # Bis zum letzten Prestige-Erfolg bleibt das ursprüngliche Ziel bestehen.
        # Später soll ein Neustart auch bei großem Faktor ein neues Netz erfordern.
        if self.prestige < 5:
            return PRESTIGE_TARGET
        return PRESTIGE_TARGET * max(1, self.prestige_mult / 32)

    @property
    def prestige_limit(self):
        # Reserve für die größte Hardware, RFC-Stufen und acht Stunden offline.
        return self.prestige_mult * 2 * self.fx["prestige_bonus"] > MAX_PRESTIGE_MULT

    @property
    def can_prestige(self):
        return not self.prestige_limit and self.total_packets >= self.prestige_target

    def do_prestige(self):
        if self.prestige_limit:
            return
        bonus = self.fx["prestige_bonus"]
        self.prestige += 1
        self.prestige_mult *= 2.0 * bonus
        self.ascension_ms = ASCENSION_MS
        self.packets = 0.0
        self.total_packets = 0.0
        self.owned = {}
        self.event = None
        self.event_choice = None
        self.deferred_zeroday = False
        self.next_event = pygame.time.get_ticks() + 45_000
        self.hs_state = None
        self.hs_combo = 0
        self.hs_perfects = 0
        self.hs_started = 0
        self.hs_next = pygame.time.get_ticks() + 60_000
        self.click_buff_until = 0
        self.minigame = None
        # unlocked + challenge_cooldown bleiben erhalten – einmal bestandene
        # Challenges muessen nach Prestige nicht wiederholt werden.
        self._invalidate_fx()
        self.ddos_packets.clear()
        self.ddos_spawn_timer = 0
        self.click_pulse = 0.0
        self.delivery_ms = 0
        self.click_shockwaves.clear()
        self.floats.clear()
        self.net_packets.clear()
        self.ach_toasts.clear()
        self.notice = None
        self.buy_mode = 1
        self.key_focus = None
        self.tab = "upgrades"
        self.shop_scroll = self.shop_scroll_target = 0.0
        self.pps_history = [0.0] * len(self.pps_history)
        self.click_history = [0.0] * len(self.click_history)
        self.pps_peak = self._pps_sample_acc = self._click_burst_acc = 0.0
        self.log_view = False
        # Etappenzähler bleibt, die Frachtmenge passt sich dem Neustart an.
        self.contract = self._new_contract(self.contract.completed)
        self.add_log(f"Aufstieg → AS{64512 + self.prestige} (x{fmt(self.prestige_mult)})", GOLD)
        play_sfx("prestige")
        self.request_save()

    # ── Event-Entscheidung anwenden ──────────────────────────────────
    def _activate_event(self, ev, now):
        """Einheitliche Dauer, Statistik und Rückmeldung für alle Auslöser."""
        self.event = dict(ev)
        self.events_seen += 1
        self.event_until = now + self.event_duration(ev) * 1000
        self.add_log(f"Beginn · {ev['name']}", ev.get("col", GOLD))
        play_sfx("event_neg" if ev.get("negative") else "event_pos")

    def can_choose_event(self, opt_idx, choice=None):
        """Gemeinsame Prüfung für die Anzeige und für Maus und Tastatur."""
        if choice is None:
            choice = self.event_choice
        if choice is None or type(opt_idx) is not int:
            return False
        options = choice["options"]
        if not 0 <= opt_idx < len(options):
            return False
        return self.rfc_points >= options[opt_idx]["outcome"].get("rfc_cost", 0)

    def resolve_event_choice(self, opt_idx):
        if not self.can_choose_event(opt_idx):
            if self.event_choice is not None:
                play_sfx("error")
            return False
        outcome = self.event_choice["options"][opt_idx]["outcome"]
        now = pygame.time.get_ticks()
        self.rfc_points -= outcome.get("rfc_cost", 0)
        if outcome.get("cost_pct"):
            self.packets *= 1.0 - outcome["cost_pct"]
        risk = outcome.get("zeroday_risk", 0)
        if risk and random.random() < risk:
            self.deferred_zeroday = True
            self.next_event = now + 12_000
        if outcome.get("event"):
            self._activate_event(outcome["event"], now)
        else:
            play_sfx("ui")
        self.event_choice = None
        self.request_save()
        return True

    def _next_network_event(self, now):
        self.next_event = now + random.randint(25_000, 80_000)
        if self.deferred_zeroday:
            self.deferred_zeroday = False
            self._activate_event(next(e for e in EVENTS if e["id"] == "zeroday"), now)
            return
        if random.random() < CHOICE_EVENT_PROB:
            # Nur Entscheidungen mit echten Alternativen anbieten.
            choices = [
                ec
                for ec in CHOICE_EVENTS
                if all(self.can_choose_event(i, ec) for i in range(len(ec["options"])))
            ]
            if choices:
                self.event_choice = dict(random.choice(choices))
                self.add_log(f"Entscheidung nötig · {self.event_choice['name'].upper()}", GOLD)
                play_sfx("decision")
                return
        self._activate_event(random.choice(EVENTS), now)

    # ── Update ───────────────────────────────────────────────────────
    def pause_timers(self, dt, include_minigame=True):
        """Verschiebt Zeitstempel um die Pause, ohne Spielzeit gutzuschreiben.

        Alle Anzeigen und Eingabeprüfungen vergleichen weiterhin mit derselben
        SDL-Uhr. Die laufende Challenge kann separat weiterspielen.
        """
        self.next_event += dt
        self.hs_next += dt
        self._last_save += dt
        if self.event:
            self.event_until += dt
        if self.hs_state:
            self.hs_started += dt
        if self.click_buff_until:
            self.click_buff_until += dt
        for uid in self.challenge_cooldown:
            self.challenge_cooldown[uid] += dt
        for toast in self.ach_toasts:
            toast["born"] += dt
        if self.notice:
            self.notice["until"] += dt
        mg = self.minigame
        if include_minigame and mg:
            for key in ("start_time", "timer_start", "deadline", "next_spawn", "result_at"):
                if key in mg:
                    mg[key] += dt
            for name in ("feedback", "landing"):
                if mg.get(name):
                    mg[name]["at"] += dt
            if mg.get("frame") and "moved" in mg["frame"]:
                mg["frame"]["moved"] += dt

    def _produce(self, start, end):
        """Rechnet ein Intervall ohne Eventwechsel ab, auch bei langen Frames."""
        seconds = (end - start) / 1000
        produced = self.pps * seconds
        auto = self.rfc_upgrades.get("autoresolver", 0) * RFC_AUTO_STEP
        if auto:
            # Nur der Teil des Frames vor Bonusende verdient doppelte Klicks.
            boosted = 0.0
            if self.click_buff_until:
                boosted = max(0, min(self.click_buff_until, end) - start) / 1000
            clicks = auto * (seconds + boosted * (HS_PERFECT_BUFF_MULT - 1))
            produced += clicks * self._event_click_power()
        self.packets = max(0.0, self.packets + produced - self.pps_drain * seconds)
        self.total_packets += produced
        self._advance_contract(produced)

    def update(self, dt):
        """Ein Spiel-Tick (dt = Millisekunden seit letztem Frame). Läuft nur im
        Zustand "playing". Schreibt Pakete/RFC fort, altert Animationen, tickt
        Handshake, würfelt Events/Entscheidungen aus, prüft Achievements und
        speichert periodisch. Bei aktivem Minispiel wird stattdessen nur
        _update_minigame() ausgeführt (der Rest pausiert)."""
        if self.minigame is not None:
            tutorial = self.minigame.get("tutorial", False)
            self.pause_timers(dt, include_minigame=tutorial)
            if not tutorial and self.minigame["result"] is None:
                if self.minigame.get("practice"):
                    self.minigame["elapsed_ms"] += dt
                else:
                    self.play_secs += dt / 1000
            self._update_minigame(dt)
            return
        now = pygame.time.get_ticks()
        self.play_secs += dt / 1000
        self.rfc_points += self.rfc_rate * dt / 1000
        start = now - dt
        if self.event and now >= self.event_until:
            if self.event_until > start:
                self._produce(start, self.event_until)
                start = self.event_until
            self.add_log(f"Ende · {self.event['name']}", GREEN_C)
            self.event = None
            self.ddos_packets.clear()
            self.ddos_spawn_timer = 0
        self._produce(start, now)
        self.click_pulse = max(0.0, self.click_pulse - dt * 0.004)
        self.delivery_ms = max(0, self.delivery_ms - dt)
        self.ascension_ms = max(0, self.ascension_ms - dt)
        for sw in self.click_shockwaves:
            sw["age"] += dt
        self.click_shockwaves = [s for s in self.click_shockwaves if s["age"] < s["ttl"]]
        for effects in (self.floats, self.net_packets, self.ddos_packets):
            if effects:
                for effect in effects:
                    effect.update(dt)
                effects[:] = [effect for effect in effects if not effect.done]

        # Smooth-Scrolling im Shop
        diff = self.shop_scroll_target - self.shop_scroll
        if abs(diff) > 0.5 and not self.reduced_motion:
            self.shop_scroll += diff * (1.0 - math.exp(-dt * 0.021))
        else:
            self.shop_scroll = self.shop_scroll_target

        # Live-PPS-Telemetrie (alle 450 ms ein Sample für den Oszilloskop-Graph)
        self._pps_sample_acc += dt
        if self._pps_sample_acc >= 450.0:
            windows, self._pps_sample_acc = divmod(self._pps_sample_acc, 450.0)
            samples = min(48, int(windows))
            cur_pps = max(0.0, self.passive_rate)
            clk_rate = self._click_burst_acc / (windows * 0.45)
            self._click_burst_acc = 0.0
            total_rate = cur_pps + clk_rate
            self.pps_peak = max(self.pps_peak, total_rate)
            self.pps_history = (self.pps_history + [cur_pps] * samples)[-48:]
            self.click_history = (self.click_history + [total_rate] * samples)[-48:]

        # Periodischer Ambient-BGP-Heartbeat im Console-Ticker
        self._ambient_log_timer -= dt
        if self._ambient_log_timer <= 0:
            self._ambient_log_timer = random.uniform(7000.0, 13000.0)
            asn = 64512 + self.prestige
            peer = random.choice(["DE-CIX", "LINX", "AMS-IX", "EQIX-ASH", "JPNAP", "SGIX"])
            if self.passive_rate > 0:
                self.add_log(f"AS{asn} ↔ {peer}   +{fmt(self.passive_rate)}/s", DIM)
            else:
                self.add_log(f"AS{asn} ↔ {peer}   Bereit", INK_MUTE)

        if self.event and self.event.get("id") == "ddos":
            self.ddos_spawn_timer -= dt
            if self.ddos_spawn_timer <= 0:
                packet = DDoSPacket.spawn(hud.MAP, self.ddos_packets, self.reduced_motion)
                if packet is not None:
                    self.ddos_packets.append(packet)
                self.ddos_spawn_timer = random.uniform(300, 800)

        # Bei einer offenen Entscheidung produziert das Netz weiter. Die
        # nächste Entscheidung und der nächste Handshake warten auf die Antwort.
        if self.event_choice:
            self.next_event += dt
        if self.focus_lost or self.event_choice:
            self.hs_next += dt
            if self.hs_state:
                self.hs_started += dt
        else:
            self._update_handshake(now)

        if (
            self.event is None
            and self.event_choice is None
            and self.hs_state is None
            and (not self.focus_lost or self.deferred_zeroday)
            and now >= self.next_event
            and (self.total_packets > 50 or self.deferred_zeroday)
        ):
            self._next_network_event(now)

        # Achievements pruefen + Toasts altern lassen
        if self.event_choice:
            for toast in self.ach_toasts:
                toast["born"] += dt
        elif self.notice:
            hidden_for = max(0, min(dt, self.notice["until"] - now + dt))
            for toast in self.ach_toasts:
                toast["born"] += hidden_for
        self._sync_achievements()
        if self.notice and now >= self.notice["until"]:
            self.notice = None
        if self.ach_toasts:
            self.ach_toasts = [t for t in self.ach_toasts if now - t["born"] < ACH_TOAST_MS]

        if now - self._last_save >= 30_000:
            self.request_save()

    # ── Speichern / Laden ─────────────────────────────────────────────
    @property
    def save_notice(self):
        """Leerer Text bei normalem Betrieb, sonst ein Hinweis fürs Menü."""
        return self._slot.notice

    def request_save(self):
        """Im Spiel bleibt der Renderthread frei, auch bei mehreren schnellen Käufen."""
        if self.writer is None:
            self.save()
        else:
            self.writer.request(self._snapshot())

    def save(self):
        """Synchroner Abschluss für Beenden, Zurücksetzen und direkte Aufrufe."""
        if self.writer is not None:
            self.writer.flush()
        return self._slot.save(self._snapshot())

    def _snapshot(self):
        """Nur unabhängige Werte übergeben. Sämtliche SDL-Zugriffe bleiben hier."""
        self._last_save = pygame.time.get_ticks()
        return {
            "version": SAVE_VERSION,
            "packets": self.packets,
            "total": self.total_packets,
            "owned": self.owned.copy(),
            "prestige": self.prestige,
            "prestige_mult": self.prestige_mult,
            "rfc": self.rfc_points,
            "research": sorted(self.research_done),
            "rfc_upgrades": self.rfc_upgrades.copy(),
            "deferred_zeroday": self.deferred_zeroday,
            "network": {
                "next_event_ms": max(0, round(self.next_event - self._last_save)),
                "choice": self.event_choice.get("id") if self.event_choice else None,
                "active": self.event.get("id") if self.event else None,
                "active_ms": max(0, round(self.event_until - self._last_save)) if self.event else 0,
                "boost_ms": self.click_buff_remaining,
                "combo": self.hs_combo,
            },
            "unlocked": sorted(self.unlocked),
            "rfc_unlocked": self.rfc_unlocked,
            "show_rfc_intro": self.show_rfc_intro,
            "show_intro": self.show_intro,
            "mg_tutorials_seen": sorted(self.mg_tutorials_seen),
            "training_best": self.training_best.copy(),
            "challenge_wait_ms": {
                uid: round(end - self._last_save)
                for uid, end in self.challenge_cooldown.items()
                if end > self._last_save
            },
            "music_muted": self.music_muted,
            "sfx_muted": self.sfx_muted,
            "music_volume": self.music_volume,
            "sfx_volume": self.sfx_volume,
            "reduced_motion": self.reduced_motion,
            "res_idx": self.res_idx,
            "fps_idx": self.fps_idx,
            "fullscreen": self.fullscreen,
            "total_clicks": self.total_clicks,
            "minigames_won": self.minigames_won,
            "hs_success": self.hs_success,
            "best_combo": self.best_combo,
            "events_seen": self.events_seen,
            "play_secs": self.play_secs,
            "achievements": sorted(self.achievements),
            "contract": self.contract.to_dict() if self.contract else None,
            "last_played": time.time(),
        }

    def load(self):
        """Übernimmt einen vollständig geprüften Stand oder die Startwerte."""
        self._slot = SaveSlot(SAVE_PATH)
        d = self._slot.load()
        if d is None:
            return

        self.packets = d["packets"]
        self.total_packets = d.get("total", self.packets)
        self.owned = d.get("owned", {})
        self.prestige = d.get("prestige", 0)
        self.prestige_mult = d.get("prestige_mult", 1.0)
        self.rfc_points = d.get("rfc", 0.0)
        self.research_done = set(d.get("research", []))
        self.rfc_upgrades = d.get("rfc_upgrades", {})
        self.deferred_zeroday = d.get("deferred_zeroday") is True
        self._invalidate_fx()
        self.unlocked = set(d.get("unlocked", ["hub"]))
        self.mg_tutorials_seen = set(d.get("mg_tutorials_seen", []))
        records = d.get("training_best")
        if isinstance(records, dict):
            self.training_best = {
                uid: value
                for uid, value in records.items()
                if uid in TIER_CHALLENGE and type(value) is int and 0 < value < 86_400_000
            }
        self.rfc_unlocked = d.get("rfc_unlocked") is True or self.owned.get("firewall", 0) > 0
        self.show_rfc_intro = d.get("show_rfc_intro") is True
        self.show_intro = d.get("show_intro") is True

        # Eine ungültige Grafikeinstellung soll keinen Fortschritt kosten.
        def option(key, count, fallback):
            value = d.get(key)
            return value if type(value) is int and 0 <= value < count else fallback

        self.music_muted = d.get("music_muted") is True
        self.sfx_muted = d.get("sfx_muted") is True
        self.music_volume = option("music_volume", 101, DEFAULT_MUSIC_VOLUME)
        self.sfx_volume = option("sfx_volume", 101, DEFAULT_SFX_VOLUME)
        self.reduced_motion = d.get("reduced_motion") is True
        self.res_idx = option("res_idx", len(RESOLUTIONS), 0)
        self.fps_idx = option("fps_idx", len(FPS_LIMITS), 1)
        self.fullscreen = d.get("fullscreen") is True

        self.total_clicks = d.get("total_clicks", 0)
        self.minigames_won = d.get("minigames_won", 0)
        self.hs_success = d.get("hs_success", 0)
        self.best_combo = d.get("best_combo", 0)
        self.events_seen = d.get("events_seen", 0)
        self.play_secs = d.get("play_secs", 0.0)
        self.achievements = set(d.get("achievements", []))
        self.contract = RouteContract.from_dict(d.get("contract"))
        self._restore_network(d)
        self._restore_elapsed(d)
        self._sync_achievements(silent=True)

    def _restore_network(self, data):
        """Restzeiten sind aktive Spielzeit. Nur bekannte Ereignisse übernehmen."""
        state = data.get("network")
        if not isinstance(state, dict):
            state = {}

        def number(name, limit, default=0):
            value = state.get(name)
            return value if type(value) is int and 0 <= value <= limit else default

        now = pygame.time.get_ticks()
        delay = 12_000 if self.deferred_zeroday else 45_000
        self.next_event = now + number(
            "next_event_ms", 12_000 if self.deferred_zeroday else 80_000, delay
        )
        self.hs_combo = number("combo", self.best_combo)
        boost = number("boost_ms", HS_PERFECT_BUFF_MS)
        if boost:
            self.click_buff_until = now + boost
        if self.deferred_zeroday:
            return
        for ev in EVENTS:
            if ev["id"] == state.get("active"):
                remaining = number("active_ms", ev["dur"] * 1000)
                if remaining:
                    self.event = dict(ev)
                    self.event_until = now + remaining
                    return
        for choice in CHOICE_EVENTS:
            if choice["id"] == state.get("choice"):
                self.event_choice = dict(choice)
                return

    def _restore_elapsed(self, d):
        """Überträgt Sperrzeiten und berechnet die Produktion seit Spielende."""
        now = time.time()
        last = d.get("last_played")
        elapsed = now - last if type(last) in (int, float) and 0 < last <= now else 0
        waits = d.get("challenge_wait_ms")
        if isinstance(waits, dict) and elapsed * 1000 < MG_COOLDOWN_MS:
            ticks = pygame.time.get_ticks()
            for uid, wait in waits.items():
                if (
                    uid in TIER_CHALLENGE
                    and type(wait) is int
                    and elapsed * 1000 < wait <= MG_COOLDOWN_MS
                ):
                    self.challenge_cooldown[uid] = ticks + wait - int(elapsed * 1000)
        self._credit_offline(elapsed)

    def _credit_offline(self, elapsed):
        if elapsed < OFFLINE_MIN_SECS:
            return
        capped = min(elapsed, OFFLINE_CAP_SECS)
        gain = self.base_passive_rate * capped * self.fx["offline_mult"]
        rfc_gain = self.rfc_rate * capped
        if gain < 1 and rfc_gain < 0.01:
            return
        self.packets += gain
        self.total_packets += gain
        self.rfc_points += rfc_gain
        self.offline_gain = gain
        self.offline_rfc = rfc_gain
        self.offline_secs = int(capped)
        self.show_offline = True
        if self.contract:
            self.contract.advance(gain)


# ── Eingaben und Fenster ──────────────────────────────────────────────
def _overlay(game):
    """Eingabe, Uhr und Darstellung benutzen dieselbe Priorität."""
    if game.dialog:
        return game.dialog
    if game.state == "training":
        return "challenge" if game.minigame else None
    if game.state != "playing":
        return None
    if game.show_debug:
        return "debug"
    if game.show_offline:
        return "offline"
    if game.show_intro:
        return "intro"
    if game.show_rfc_intro:
        return "rfc_intro"
    if game.show_help:
        return "help"
    if game.show_rfc_shop:
        return "rfc_shop"
    if game.event_choice:
        return "event"
    if game.minigame:
        return "challenge"
    return None


def _event_choice_rects():
    return 318, 180, panels.EVENT_OPTIONS


def draw_event_choice(game):
    panels.event_view(ui, game)


def event_choice_click(game, mx, my):
    if not game.event_choice:
        return False
    for i, rect in enumerate(_event_choice_rects()[2]):
        if rect.collidepoint(mx, my):
            game.resolve_event_choice(i)
            break
    return True


def _rfc_shop_row_rects():
    return panels.RFC_ROWS, panels.RFC_CLOSE


def draw_rfc_shop(game):
    panels.rfc_dialog(ui, game)


def rfc_shop_click(game, mx, my):
    if not game.show_rfc_shop:
        return False
    rows, close = _rfc_shop_row_rects()
    if close.collidepoint(mx, my):
        game.show_rfc_shop = False
        play_sfx("back")
    for item, r in zip(RFC_SHOP, rows):
        if r.collidepoint(mx, my):
            _buy_rfc(game, item["id"])
    return True


def _buy_rfc(game, uid):
    if game.buy_rfc_upgrade(uid):
        game.request_save()
    else:
        play_sfx("error")


def _toggle_audio(game, key):
    muted = key + "_muted"
    volume = key + "_volume"
    if not getattr(game, volume):
        setattr(game, volume, DEFAULT_MUSIC_VOLUME if key == "music" else DEFAULT_SFX_VOLUME)
        setattr(game, muted, False)
    else:
        setattr(game, muted, not getattr(game, muted))
    apply_audio_settings(game)
    game.request_save()
    play_sfx("ui")


def _set_volume(game, key, x):
    slider = panels.SETTINGS[key]
    percent = min(100, max(0, round(100 * (x - slider.x) / slider.w)))
    if getattr(game, key) != percent or getattr(game, key.replace("volume", "muted")):
        setattr(game, key, percent)
        setattr(game, key.replace("volume", "muted"), False)
        apply_audio_settings(game)


def _release_drag(game):
    if game.dragging in ("music_volume", "sfx_volume"):
        game.request_save()
        play_sfx("ui")
    game.dragging = None


def _settings_click(game, pos):
    global FPS
    for key, rect in panels.SETTINGS.items():
        if not panels.setting_hitbox(key).collidepoint(pos):
            continue
        if key == "back":
            _escape(game)
            return
        if key == "credits":
            game.state = "credits"
            game.credit_page = 0
            game.key_focus = None
            play_sfx("ui")
            return
        if key in ("music", "sfx"):
            _toggle_audio(game, key)
            return
        if key.endswith("_volume"):
            game.dragging = key
            _set_volume(game, key, pos[0])
            return
        direction = -1 if pos[0] < rect.centerx else 1
        if key == "fullscreen":
            game.fullscreen = not game.fullscreen
            apply_display_settings(game)
        elif key == "resolution":
            game.res_idx = (game.res_idx + direction) % len(RESOLUTIONS)
            apply_display_settings(game)
        elif key == "fps":
            game.fps_idx = (game.fps_idx + direction) % len(FPS_LIMITS)
            FPS = FPS_LIMITS[game.fps_idx]
        elif key == "motion":
            game.reduced_motion = not game.reduced_motion
            game.click_shockwaves.clear()
            game.delivery_ms = 0
            game.net_packets.clear()
            game.floats.clear()
        game.request_save()
        play_sfx("ui")
        return


def _menu_action(game, key):
    game.menu_focus = None
    game.key_focus = None
    if key in ("music", "sfx"):
        _toggle_audio(game, key)
        return
    if key == "start":
        game.state = "playing"
        game.has_started = True
        play_sfx("start")
        return
    if key == "exit":
        game.dialog = "exit"
    elif key in ("training", "stats", "settings"):
        game.prev_state = "menu"
        game.state = key
    play_sfx("ui")


def _select_tab(game, key):
    if key in ("rfc_shop", "research") and not game.rfc_unlocked:
        _notify(game, "Kaufe die erste Firewall für Forschung und RFC-Shop.", "error")
        return
    game.tab = key
    game.key_focus = None
    game.dragging = None
    game.net_packets.clear()
    play_sfx("ui")


def _notify(game, message, sound=None, *, title="Hinweis", icon="help", col=CYAN_C):
    game.notice = {
        "title": title,
        "message": message,
        "icon": icon,
        "col": col,
        "until": pygame.time.get_ticks() + 2100,
    }
    if sound:
        play_sfx(sound)


def _claim(game):
    route = game.contract
    now = pygame.time.get_ticks()
    if not route.ready and now - game.claimed_at < 350:
        return
    if game.claim_contract():
        game.claimed_at = now
        reward = f"+{fmt(route.reward)} Pakete"
        if route.rfc_reward:
            reward += f"    +{fmt(route.rfc_reward)} RFC"
        _notify(
            game,
            reward,
            title=f"{route.origin} → {route.destination} abgeschlossen",
            icon="route",
            col=GREEN_C,
        )
    else:
        _notify(game, f"Noch {fmt(route.target - route.progress)} Pakete bis zur Prämie.")


def _drag_scrollbar(game, y):
    bar = hud.thumb(game.shop_scroll)
    t = (y - hud.SCROLLBAR.y - game.drag_offset) / (hud.SCROLLBAR.h - bar.h)
    game.shop_scroll = game.shop_scroll_target = max(0, min(1, t)) * hud.shop_limit()


def shop_click(game, mx, my):
    for mode, r in hud.BULK.items():
        if r.collidepoint(mx, my):
            game.buy_mode = mode
            play_sfx("ui")
            return
    if hud.SCROLLBAR.collidepoint(mx, my):
        game.dragging = "shop"
        thumb = hud.thumb(game.shop_scroll)
        game.drag_offset = my - thumb.y if thumb.top <= my < thumb.bottom else thumb.h / 2
        _drag_scrollbar(game, my)
        return
    if not hud.SHOP.collidepoint(mx, my):
        return
    for i, item in enumerate(UPGRADES):
        r = hud.shop_rect(game, i)
        if not r.collidepoint(mx, my):
            continue
        uid = item["id"]
        if game.needs_challenge(uid):
            if not game.is_challenge_available(uid):
                _notify(game, f"Schalte zuerst {UPGRADES[i - 1]['name']} frei.", "error")
            elif game.challenge_cd_left(uid):
                _notify(game, "Die nächste Runde ist gleich verfügbar.", "error")
            else:
                game.start_minigame(uid)
            return
        count, total = game.bulk_upgrade_info(uid)
        if game.buy_upgrade_bulk(uid):
            _notify(
                game,
                f"{game.owned[uid]} im Einsatz",
                title=f"{count} × {item['name']} gekauft",
                icon="hardware",
                col=GREEN_C,
            )
            # Große Käufe und Erstkäufe sofort sichern, Serienkäufe per Autosave.
            if count > 1 or game.owned[uid] == 1:
                game.request_save()
        else:
            _notify(
                game,
                f"Noch {fmt(total - game.packets)} Pakete für {count} × {item['name']}.",
                "error",
            )
        return


def _right_click(game, pos):
    for key, r in hud.TABS.items():
        if r.collidepoint(pos):
            _select_tab(game, key)
            return
    if game.tab == "upgrades":
        shop_click(game, *pos)
    elif game.tab == "research":
        for node in RESEARCH:
            if hud.node_rect(node["pos"]).collidepoint(pos):
                if game.do_research(node["id"]):
                    game.request_save()
                else:
                    play_sfx("error")
                return
    elif game.tab == "rfc_shop":
        for r, item in zip(hud.RFC_ITEMS, RFC_SHOP):
            if r.collidepoint(pos):
                _buy_rfc(game, item["id"])
                return
    elif game.tab == "stats" and hud.STATS_MORE.collidepoint(pos):
        game.state, game.prev_state = "stats", "playing"
        play_sfx("ui")


def _filter_packet(game, packet):
    remaining = game.event_until - pygame.time.get_ticks()
    if remaining <= 0:
        return
    game.ddos_packets.remove(packet)
    game.event_until -= min(remaining, 1500)
    if remaining <= 1500:
        game.ddos_packets.clear()
    _notify(
        game,
        "Angriff abgewehrt." if remaining <= 1500 else "Angriff um 1,5 Sekunden verkürzt.",
        title="Störpaket gefiltert",
        icon="check",
        col=GREEN_C,
    )
    play_sfx("filter")


def _play_click(game, pos):
    for name, rect in hud.TOP.items():
        if not rect.collidepoint(pos):
            continue
        if name == "menu":
            _escape(game)
        elif name == "help":
            game.show_help = True
            play_sfx("ui")
        else:
            _toggle_audio(game, name)
        return
    if hud.RIGHT.collidepoint(pos):
        _right_click(game, pos)
    elif hud.CLAIM.collidepoint(pos):
        _claim(game)
    elif hud.PRESTIGE.collidepoint(pos):
        if game.can_prestige:
            game.dialog = "prestige"
            play_sfx("ui")
        elif not game.prestige_limit:
            _notify(
                game,
                f"Noch {fmt(game.prestige_target - game.total_packets)} Pakete bis zum Aufstieg.",
                icon="prestige",
                col=GOLD,
            )
    elif hud.LOG_SWITCH.collidepoint(pos):
        game.log_view = not game.log_view
        play_sfx("ui")
    elif hud.MAP.collidepoint(pos):
        if game.try_hs_click(*pos):
            return
        for p in game.ddos_packets:
            if p.hit(pos):
                _filter_packet(game, p)
                return
        if hud.target_hit(pos):
            game.click(*pos)


def _debug_click(game, pos):
    for i, rect in enumerate(panels.DEBUG):
        if not rect.collidepoint(pos):
            continue
        now = pygame.time.get_ticks()
        if i < len(EVENTS):
            game.ddos_packets.clear()
            game.hs_state = None
            game._activate_event(EVENTS[i], now)
        elif rect is panels.DEBUG[-3]:
            game.ddos_packets.clear()
            game.event = None
            game.hs_perfects = 0
            game._hs_start_phase("syn", now)
            play_sfx("event_pos")
        elif rect is panels.DEBUG[-2]:
            game.packets += PRESTIGE_TARGET
            game.total_packets += PRESTIGE_TARGET
            _notify(game, "+1 Mrd. Pakete", title="Testguthaben", icon="packet", col=GOLD)
            play_sfx("prestige")
        else:
            game.dialog = "reset"
            play_sfx("ui")
            return
        game.show_debug = False
        return


def _accept(game):
    dialog = game.dialog
    if dialog == "exit":
        if game.exit_failed or game.save_on_exit():
            game.running = False
        else:
            game.exit_failed = True
            play_sfx("error")
        return
    game.dialog = None
    if dialog == "abort":
        game.abort_minigame()
    elif dialog == "prestige" and game.can_prestige:
        game.do_prestige()
    elif dialog == "reset":
        global CURRENT_GAME
        reset_game = Game(reset_from=game)
        CURRENT_GAME = game
        if reset_game.save():
            game.__dict__.update(reset_game.__dict__)
        else:
            game.show_debug = False
            _notify(game, "Zurücksetzen fehlgeschlagen. Dein Spielstand bleibt erhalten.")
        play_sfx("back")


def _dismiss(game, what):
    if what == "intro":
        game.show_intro = False
        game.request_save()
    elif what == "offline":
        game.show_offline = False
        game.request_save()
    elif what == "rfc_intro":
        game.show_rfc_intro = False
        game.request_save()
    elif what == "help":
        game.show_help = False
    elif what == "rfc_shop":
        game.show_rfc_shop = False
    play_sfx("ui")


def _escape(game):
    _release_drag(game)
    game.key_focus = None
    overlay = _overlay(game)
    if game.dialog:
        game.dialog = None
        game.exit_failed = False
    elif game.state == "menu":
        game.dialog = "exit"
    elif game.state == "credits":
        game.state = "settings"
    elif game.state in ("settings", "stats") or (game.state == "training" and not game.minigame):
        game.state = game.prev_state
    elif overlay == "debug":
        game.show_debug = False
    elif overlay == "challenge":
        mg = game.minigame
        if mg["tutorial"] or mg["result"] or mg.get("practice"):
            game.abort_minigame()
        else:
            if mg.get("dragging_idx") is not None:
                game.cp_release((-1, -1))
            game.dialog = "abort"
    elif overlay and overlay != "event":
        _dismiss(game, overlay)
        return
    else:
        game.state = "menu"
        game.menu_focus = None
        game.request_save()
    play_sfx("back")


def _click(game, pos):
    overlay = _overlay(game)
    if game.dialog:
        yes, no = panels.confirm_buttons(game)
        if yes.collidepoint(pos):
            _accept(game)
        elif no.collidepoint(pos):
            _escape(game)
    elif game.state == "menu":
        for key, rect in panels.MENU.items():
            if rect.collidepoint(pos):
                _menu_action(game, key)
                break
    elif game.state == "settings":
        _settings_click(game, pos)
    elif game.state == "credits":
        if panels.CREDITS_BACK.collidepoint(pos):
            _escape(game)
        elif panels.CREDITS_NEXT.collidepoint(pos):
            _scroll(game, 1)
        elif panels.CREDITS_PREV.collidepoint(pos):
            _scroll(game, -1)
    elif game.state == "stats":
        if panels.STATS_BACK.collidepoint(pos):
            _escape(game)
    elif game.state == "training" and not game.minigame:
        if challenges.TRAIN_BACK.collidepoint(pos):
            _escape(game)
        else:
            for uid, rect in challenges.TRAIN_CARDS.items():
                if rect.collidepoint(pos):
                    game.start_minigame(uid)
                    return
    elif overlay == "debug":
        _debug_click(game, pos)
    elif overlay == "event":
        event_choice_click(game, *pos)
    elif overlay == "rfc_shop":
        rfc_shop_click(game, *pos)
    elif overlay == "challenge":
        mg = game.minigame
        if mg["result"] and mg.get("practice"):
            if challenges.RETRY.collidepoint(pos):
                game.retry_training()
            elif challenges.OVERVIEW.collidepoint(pos):
                _escape(game)
        elif mg["result"]:
            game._finish_minigame()
        elif challenges.CLOSE.collidepoint(pos):
            _escape(game)
        elif mg["tutorial"]:
            if challenges.START.collidepoint(pos):
                game.begin_challenge()
                play_sfx("ui")
        elif mg["type"] == "cable_patch":
            game.cp_pickup(pos)
        else:
            for i, rect in enumerate(challenges.option_rects(mg["type"])):
                if rect.collidepoint(pos):
                    game.mg_option(i)
                    break
    elif overlay:
        button = {"intro": panels.INTRO_OK, "help": panels.HELP_OK}.get(overlay, panels.MESSAGE_OK)
        if button.collidepoint(pos):
            _dismiss(game, overlay)
    else:
        _play_click(game, pos)


def _scroll(game, offset):
    if game.state == "credits" and not game.dialog and offset:
        page = game.credit_page + (1 if offset > 0 else -1)
        if 0 <= page < len(panels.credit_pages()):
            game.credit_page = page
            play_sfx("move")
        return
    if game.state == "playing" and game.tab == "upgrades" and not _overlay(game):
        target = min(hud.shop_limit(), max(0, game.shop_scroll_target + offset))
        game.shop_scroll_target = target
        game.key_focus = None
        if game.reduced_motion:
            game.shop_scroll = target
        game.hover_ms = 0


def _settings_key(game, key):
    keys = tuple(panels.SETTINGS)
    if key in (pygame.K_UP, pygame.K_DOWN, pygame.K_TAB):
        delta = -1 if key == pygame.K_UP else 1
        index = game.key_focus if game.key_focus is not None else (-1 if delta == 1 else 0)
        game.key_focus = (index + delta) % len(keys)
        play_sfx("move")
        return
    if key not in (
        pygame.K_LEFT,
        pygame.K_RIGHT,
        pygame.K_RETURN,
        pygame.K_KP_ENTER,
        pygame.K_SPACE,
    ):
        return
    if game.key_focus is None:
        if key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            _escape(game)
        return
    name = keys[game.key_focus]
    rect = panels.SETTINGS[name]
    if name.endswith("_volume"):
        if key in (pygame.K_LEFT, pygame.K_RIGHT):
            value = getattr(game, name) + (-5 if key == pygame.K_LEFT else 5)
            _set_volume(game, name, rect.x + rect.w * value / 100)
            game.request_save()
            play_sfx("ui")
        else:
            _toggle_audio(game, name.removesuffix("_volume"))
    elif name not in ("back", "credits") or key in (
        pygame.K_RETURN,
        pygame.K_KP_ENTER,
        pygame.K_SPACE,
    ):
        _settings_click(game, (rect.centerx - int(key == pygame.K_LEFT), rect.centery))


def _panel_key(game, key):
    """Der Fokus bleibt sichtbar. Auch Enter nutzt die normalen Kaufregeln."""
    if key in (pygame.K_RETURN, pygame.K_KP_ENTER):
        r = hud.focus_rect(game)
        if r:
            _right_click(game, r.center)
        return
    if game.tab == "upgrades" and key in (pygame.K_LEFT, pygame.K_RIGHT):
        modes = tuple(hud.BULK)
        offset = 1 if key == pygame.K_RIGHT else -1
        game.buy_mode = modes[(modes.index(game.buy_mode) + offset) % len(modes)]
        play_sfx("ui")
        return
    count = {
        "upgrades": len(UPGRADES),
        "research": len(RESEARCH),
        "rfc_shop": len(RFC_SHOP),
        "stats": 1,
    }[game.tab]
    step = 3 if game.tab == "research" and key in (pygame.K_UP, pygame.K_DOWN) else 1
    step *= -1 if key in (pygame.K_LEFT, pygame.K_UP) else 1
    if game.key_focus is None:
        game.key_focus = 0 if step > 0 else count - 1
    else:
        game.key_focus = (game.key_focus + step) % count
    if game.tab == "upgrades":
        rect = hud.focus_rect(game)
        offset = min(0, rect.top - hud.SHOP.top) + max(0, rect.bottom - hud.SHOP.bottom)
        game.shop_scroll = game.shop_scroll_target = max(
            0, min(hud.shop_limit(), round(game.shop_scroll) + offset)
        )
    game.hover_ms = 480
    play_sfx("move")


def _keydown(game, key, mod=0):
    enter = key in (pygame.K_RETURN, pygame.K_KP_ENTER)
    options = (pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4)
    if key == pygame.K_ESCAPE:
        _escape(game)
        return
    if game.dialog:
        # Abbruch und Aufstieg brauchen eine ausdrückliche Bestätigung.
        if (
            enter
            and mod & pygame.KMOD_CTRL
            and game.dialog in ("prestige", "abort")
            or enter
            and game.dialog == "exit"
            and not game.exit_failed
            and not game.would_forfeit
        ):
            _accept(game)
        return
    if game.state == "menu":
        keys = ("start", "training", "settings", "stats", "exit")
        if key in (pygame.K_DOWN, pygame.K_UP, pygame.K_TAB):
            previous = key == pygame.K_UP or (key == pygame.K_TAB and mod & pygame.KMOD_SHIFT)
            index = keys.index(game.menu_focus) if game.menu_focus else (0 if previous else -1)
            game.menu_focus = keys[(index + (-1 if previous else 1)) % len(keys)]
            play_sfx("ui")
        elif enter:
            _menu_action(game, game.menu_focus or "start")
        return
    if game.state == "settings":
        _settings_key(game, key)
        return
    if game.state == "credits":
        if key in (pygame.K_RIGHT, pygame.K_DOWN, pygame.K_PAGEDOWN):
            _scroll(game, 1)
        elif key in (pygame.K_LEFT, pygame.K_UP, pygame.K_PAGEUP):
            _scroll(game, -1)
        elif enter:
            _escape(game)
        return
    if game.state == "training" and not game.minigame:
        if pygame.K_1 <= key < pygame.K_1 + len(challenges.TRAIN_CARDS):
            game.start_minigame(tuple(challenges.TRAIN_CARDS)[key - pygame.K_1])
        return
    if game.state not in ("playing", "training"):
        if enter:
            _escape(game)
        return
    overlay = _overlay(game)
    if key == pygame.K_F12 and overlay in (None, "debug"):
        game.show_debug = not game.show_debug
        play_sfx("ui")
    elif overlay == "event":
        if key in options[:2]:
            game.resolve_event_choice(options.index(key))
    elif overlay == "challenge":
        mg = game.minigame
        if mg["tutorial"]:
            if enter or key == pygame.K_SPACE:
                game.begin_challenge()
                play_sfx("ui")
        elif mg["result"] and enter:
            if mg.get("practice"):
                game.retry_training()
            else:
                game._finish_minigame()
        elif mg["type"] == "cable_patch":
            game.cp_key(key)
        elif key in (pygame.K_SPACE, pygame.K_DOWN) and mg["type"] == "frame_forwarder":
            game.ff_drop()
        elif key in options:
            game.mg_option(options.index(key))
        elif key in (pygame.K_a, pygame.K_LEFT, pygame.K_d, pygame.K_RIGHT):
            left = key in (pygame.K_a, pygame.K_LEFT)
            if mg["type"] == "packet_inspector":
                game.pi_decide("allow" if left else "drop")
            else:
                game.mg_move(-1 if left else 1)
    elif overlay:
        if enter and overlay != "debug":
            _dismiss(game, overlay)
    elif key == pygame.K_SPACE:
        game.click(*hud.TARGET)
    elif key == pygame.K_e:
        _claim(game)
    elif pygame.K_1 <= key <= pygame.K_6 and game.ddos_packets:
        for packet in game.ddos_packets:
            if packet.key == key - pygame.K_1 + 1:
                _filter_packet(game, packet)
                break
    elif key == pygame.K_f and game.hs_state:
        pos = game._hs_packet_pos(pygame.time.get_ticks())
        x1, x2, _ = hud.handshake_line()
        if pos and abs(pos[0] - (x1 + x2) // 2) <= HS_HITZONE_W // 2:
            game.try_hs_click(*pos)
        else:
            play_sfx("error")
    elif key == pygame.K_p:
        _play_click(game, hud.PRESTIGE.center)
    elif key == pygame.K_l:
        _play_click(game, hud.LOG_SWITCH.center)
    elif enter or key in (pygame.K_LEFT, pygame.K_RIGHT, pygame.K_UP, pygame.K_DOWN):
        _panel_key(game, key)
    elif key == pygame.K_F1:
        game.show_help = True
        play_sfx("ui")
    elif key == pygame.K_TAB:
        available = [t for t in hud.TABS if game.rfc_unlocked or t not in ("research", "rfc_shop")]
        i = available.index(game.tab)
        _select_tab(game, available[(i + (-1 if mod & pygame.KMOD_SHIFT else 1)) % len(available)])
        game.key_focus = 0
        if game.tab == "upgrades":
            game.shop_scroll = game.shop_scroll_target = 0
    elif key in (pygame.K_PAGEUP, pygame.K_PAGEDOWN, pygame.K_HOME, pygame.K_END):
        _scroll(
            game,
            {
                pygame.K_PAGEUP: -hud.SHOP.h,
                pygame.K_PAGEDOWN: hud.SHOP.h,
                pygame.K_HOME: -hud.shop_limit(),
                pygame.K_END: hud.shop_limit(),
            }[key],
        )


def _decision(game):
    """Eingaben für überraschende Entscheidungen erst nach der ersten Anzeige."""
    if game.dialog:
        return game.dialog, game.exit_failed
    if _overlay(game) == "event":
        return "event", id(game.event_choice)
    return None


def _decision_waits(game, now):
    current = _decision(game)
    return current and (current != game.decision_shown or now < game.decision_ready)


def _click_layer(game):
    mg = game.minigame
    return (
        game.state,
        _overlay(game),
        game.exit_failed,
        mg and mg.get("tutorial"),
        mg and mg["result"],
    )


def _press(game, pos):
    """Doppelklicks über einen Fensterwechsel hinweg nicht weiterreichen."""
    now = pygame.time.get_ticks()
    if game.blocked_click:
        point, until = game.blocked_click
        if now < until and math.dist(pos, point) < 25:
            return
    if _decision_waits(game, now):
        return
    layer = _click_layer(game)
    _click(game, pos)
    if layer != _click_layer(game):
        game.blocked_click = pos, now + 280
        game.decision_shown = None


def handle_event(game, event):
    """Verarbeitet genau ein SDL-Event. Keine versteckten Klicks durch Dialoge."""
    if event.type == MUSIC_END:
        _start_bgm_loop()
    elif event.type == pygame.QUIT:
        _release_drag(game)
        if game.minigame:
            game.cp_release((-1, -1))
        game.dialog = "exit"
    elif event.type == pygame.WINDOWFOCUSLOST:
        game.focus_lost = True
        _release_drag(game)
        if game.minigame:
            game.cp_release((-1, -1))
            game.paused_for_focus = True
    elif event.type == pygame.WINDOWFOCUSGAINED:
        game.focus_lost = False
        game.paused_for_focus = False
    elif game.paused_for_focus:
        return
    elif event.type == pygame.KEYDOWN:
        if event.key == pygame.K_ESCAPE or not _decision_waits(game, pygame.time.get_ticks()):
            _keydown(game, event.key, getattr(event, "mod", 0))
    elif event.type == pygame.MOUSEWHEEL:
        _scroll(game, -event.y * hud.ITEM_H)
    elif event.type == pygame.MOUSEMOTION:
        pos = ui.logical(event.pos)
        game.menu_focus = None
        game.key_focus = None
        game.hover_ms = 0
        if game.dragging == "shop":
            _drag_scrollbar(game, pos[1])
        elif game.dragging:
            _set_volume(game, game.dragging, pos[0])
        elif _overlay(game) == "challenge":
            game.cp_drag(pos)
    elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
        game.hover_ms = 0
        game.key_focus = None
        _press(game, ui.logical(event.pos))
    elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
        _release_drag(game)
        if _overlay(game) == "challenge":
            game.cp_release(ui.logical(event.pos))


def tick_game(game, dt):
    game.hover_ms += dt
    active = game.state == "playing" or (game.state == "training" and game.minigame)
    if not active or game.paused_for_focus or _overlay(game) not in (None, "challenge", "event"):
        game.pause_timers(dt)
    elif dt >= OFFLINE_MIN_SECS * 1000:
        # Ein kompletter Standby-Sprung darf niemanden eine Prüfung kosten.
        game.pause_timers(dt)
        if not game.minigame:
            game._credit_offline(dt / 1000)
    else:
        game.update(dt)


def draw_game(game, dt=0, mouse=None):
    """Zeichnet einen Zustand, ohne Währungen oder Zeit zu verändern."""
    ui.begin(dt, game.reduced_motion, mouse)
    now = pygame.time.get_ticks()
    overlay = _overlay(game)
    decision = _decision(game)
    if decision != game.decision_shown:
        game.decision_shown = decision
        game.decision_ready = now + (550 if game.exit_failed else 260 if overlay == "event" else 0)
    ui.enabled = overlay is None
    focus = None
    if ui.enabled and game.key_focus is not None:
        if game.state == "playing":
            focus = hud.focus_rect(game)
        elif game.state == "settings":
            focus = tuple(panels.SETTINGS.values())[game.key_focus]
        if focus:
            ui.mouse = focus.center
    background = overlay if game.state == "playing" else None
    if overlay == "event":
        background = (overlay, now // 350)
    cached = ui.reuse_backdrop(background)
    if game.state == "menu":
        panels.draw_menu(ui, game)
    elif game.state == "settings":
        panels.draw_settings(ui, game)
    elif game.state == "credits":
        panels.draw_credits(ui, game.credit_page)
    elif game.state == "stats":
        panels.draw_stats(ui, game)
    elif game.state == "training":
        challenges.draw_training(ui, game)
    elif not cached:
        hud.draw_playing(ui, game, now)
    if focus:
        ui.panel(focus.inflate(4, 4), None, (230, 245, 255), 10, 2)
        ui.pointer = False
    if game.dialog:
        panels.draw_confirm(ui, game, game.dialog)
    elif overlay == "debug":
        panels.draw_debug(ui, game)
    elif overlay == "intro":
        panels.draw_intro(ui)
    elif overlay in ("rfc_intro", "offline", "help"):
        panels.draw_message(ui, game, overlay)
    elif overlay == "event":
        draw_event_choice(game)
    elif overlay == "rfc_shop":
        draw_rfc_shop(game)
    elif overlay == "challenge":
        challenges.draw(ui, game.minigame, now)


def play_intro_video(path):
    """Optionale Filmdatei älterer Quellinstallationen, überspringbar per Taste."""
    if not os.path.isfile(path):
        return True
    try:
        import cv2
    except (ImportError, OSError):
        return True
    video = cv2.VideoCapture(path)
    try:
        fps = video.get(cv2.CAP_PROP_FPS)
        rate = round(fps) if 1 <= fps <= 240 else 30
        timer = pygame.time.Clock()
        while video.isOpened():
            ok, frame = video.read()
            if not ok:
                break
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    return False
                if event.type in (pygame.KEYDOWN, pygame.MOUSEBUTTONDOWN):
                    return True
                if event.type == MUSIC_END:
                    _start_bgm_loop()
            h, w = frame.shape[:2]
            image = pygame.image.frombuffer(frame, (w, h), "BGR")
            pygame.transform.scale(image.convert(), screen.get_size(), screen)
            pygame.display.flip()
            timer.tick(rate)
    except (cv2.error, pygame.error, ValueError):
        pass
    finally:
        video.release()
    return True


def smoke_test():
    """Prüft das echte Paket mit einem temporären Spielstand und SDL-Testtreibern."""
    import tempfile

    global SAVE_PATH
    with tempfile.TemporaryDirectory(prefix="packet-clicker-check-") as directory:
        SAVE_PATH = os.path.join(directory, "packet_save.json")
        game = Game()
        draw_game(game, 16, (0, 0))
        for name in ("assets/CREDITS.txt", "FONT_LICENSE.txt"):
            if not os.path.isfile(_asset(name)):
                raise RuntimeError(f"Fehlende Datei {name}")
        for page in range(len(panels.credit_pages())):
            panels.draw_credits(ui, page)
        for path in (INTRO_PATH, BGM_PATH):
            pygame.mixer.music.load(path)
            pygame.mixer.music.play()
            pygame.mixer.music.stop()
        pygame.mixer.music.unload()
        if not _audio.bank:
            raise RuntimeError("Die Soundbank konnte nicht geladen werden.")
        for i in range(len(UPGRADES) + 1):
            if not sprite(i, 60).get_width():
                raise RuntimeError(f"Leere Grafik {i}")

        def key(k):
            handle_event(game, pygame.event.Event(pygame.KEYDOWN, key=k))

        key(pygame.K_RETURN)
        key(pygame.K_RETURN)
        for _ in range(12):
            key(pygame.K_SPACE)
        key(pygame.K_e)
        tick_game(game, 16)
        draw_game(game, 16, (0, 0))
        game.start_minigame("hub")
        key(pygame.K_RETURN)
        draw_game(game, 16, (0, 0))
        for cable in game.minigame["cables"]:
            game.cp_pickup(cable["start_pos"])
            game.cp_release(_cp_port_pos(cable["pc_idx"]))
        key(pygame.K_RETURN)
        with SaveWorker(game._slot) as game.writer:
            shop_click(game, *hud.shop_rect(game, 0).center)
            tick_game(game, 1000)
            if not game.save():
                raise RuntimeError(game.save_notice)
        after = Game()
        if after.packets != 0.5 or after.owned != {"hub": 1} or after.contract.completed != 1:
            raise RuntimeError("Spielstand konnte nicht wiederhergestellt werden.")
        _menu_action(after, "training")
        draw_game(after, 16, (0, 0))
        pygame.display.flip()


def main():
    game = Game()
    start_bgm()
    if not game.reduced_motion and not play_intro_video(
        _asset("abcdef_abcdef_abcdef_abcdefmp_.mp4")
    ):
        pygame.quit()
        return
    try:
        with SaveWorker(game._slot) as game.writer:
            run_game(game)
    finally:
        pygame.quit()


def run_game(game):
    pointer = False
    clock.tick()
    while game.running:
        dt = clock.tick(15 if game.focus_lost else FPS)
        tick_game(game, dt)
        for event in pygame.event.get():
            handle_event(game, event)
            if not game.running:
                break
        if not game.running:
            break
        draw_game(game, dt)
        if pointer != ui.pointer:
            pointer = ui.pointer
            try:
                pygame.mouse.set_cursor(
                    pygame.SYSTEM_CURSOR_HAND if pointer else pygame.SYSTEM_CURSOR_ARROW
                )
            except pygame.error:
                pass  # Der SDL-Dummytreiber hat keinen Systemcursor.
        pygame.display.flip()


if __name__ == "__main__":
    if SMOKE_TEST:
        try:
            smoke_test()
        except Exception as exc:
            if sys.stderr is not None:
                import traceback

                traceback.print_exc()
            raise SystemExit(1) from exc
        finally:
            pygame.quit()
    else:
        main()
