"""Vollständiger Durchlauf per Tastatur, ohne Testguthaben oder Zeitreisen im Save."""

import random

import pygame as pg

import packet_challenges as challenges
import packet_clicker as pc


def _select(ui, tab, index):
    for _ in pc.hud.TABS:
        if ui.g.tab == tab:
            break
        ui.key(pg.K_TAB)
    assert ui.g.tab == tab
    if ui.g.key_focus is None:
        ui.key(pg.K_DOWN)
    for _ in range(max(len(pc.UPGRADES), len(pc.RESEARCH))):
        if ui.g.key_focus == index:
            break
        ui.key(pg.K_RIGHT if tab == "research" else pg.K_DOWN)
    assert ui.g.key_focus == index
    ui.key(pg.K_RETURN)


def _solve(ui, uid):
    """Simuliert die sechs Aufgaben mit Denkzeit anhand der angezeigten Daten."""
    mg = ui.g.minigame
    assert mg["target"] == uid
    ui.step(3500)
    ui.key(pg.K_RETURN)
    for i in range(50):
        if mg["result"]:
            break
        if uid == "hub":
            cable = mg["cables"][i]
            ui.step(650)
            ui.key(pg.K_1 + cable["slot_idx"])
            ui.step(620)
            ui.key(pg.K_a + cable["pc_idx"])
        elif uid == "switch":
            ui.step(360)
            ui.step(350)
            ui.key(pg.K_1 + pc.MG_FF_PORTS.index(mg["frame"]["port"]))
            ui.step(115)
            ui.key(pg.K_DOWN)
        elif uid == "router":
            ui.step(770)
            ui.step(630)
            ip = mg["packet_ip"]
            ui.key(
                pg.K_1 if ip.startswith("10.") else pg.K_2 if ip.startswith("192.168.") else pg.K_3
            )
        elif uid == "firewall":
            ui.step(925)
            ui.step(950)
            result = next((r["verdict"] for r in mg["rules"] if r["match"](mg["packet"])), "drop")
            ui.key(pg.K_a if result == "allow" else pg.K_d)
        elif uid == "dns":
            ui.step(801)
            ui.step(720)
            q = mg["query"]
            ip = next(row["ip"] for row in q["zone"] if row["name"] == q["name"])
            ui.key(pg.K_1 + q["options"].index(ip))
        elif uid == "loadbal":
            ui.step(770)
            ui.step(540)
            loads = mg["loads"]
            while mg["request"] and min(loads) + mg["request"]["weight"] > 100:
                ui.step(60)
            ui.key(pg.K_1 + loads.index(min(loads)))
    assert mg["result"] == "won", uid
    ui.step(pc.MG_RESULT_DELAY + 100)
    assert uid in ui.g.unlocked


def _invest(ui):
    g = ui.g
    research = next((i for i, r in enumerate(pc.RESEARCH) if g.can_research(r["id"])), None)
    if research is not None:
        _select(ui, "research", research)
    elif len(g.research_done) > 7:
        # Automatische Klicks priorisieren.
        index = (2, 2, 2, 0, 1)[sum(g.rfc_upgrades.values()) % 5]
        if g.rfc_points >= g.rfc_upgrade_cost(pc.RFC_SHOP[index]["id"]):
            _select(ui, "rfc_shop", index)


def _run(ui):
    g = ui.play()
    next_buy = next_invest = 0

    def price_per_packet(i):
        item = pc.UPGRADES[i]
        rate = item["pps"] * (g.fx["cdn_mult"] if item.get("cdn") else 1)
        return g.upgrade_price(item["id"]) / rate

    # Vier manuelle Klicks pro Sekunde, höchstens zwei simulierte Stunden.
    deadline = ui.now + 7_200_000
    while ui.now < deadline:
        if g.event_choice:
            ui.draw()
            ui.step(720)
            name = g.event_choice["id"]
            decline = name == "patch_choice" or (
                name == "peer_choice" and g.packets * 0.2 > g.pps * 30
            )
            ui.key(pg.K_2 if decline else pg.K_1)
            assert not g.event_choice
            continue
        if g.show_rfc_intro:
            ui.step(2300)
            ui.key(pg.K_RETURN)
        if g.contract.ready:
            ui.key(pg.K_e)
        if g.hs_state:
            ui.step(780)
            ui.key(pg.K_f)
            continue
        ui.key(pg.K_SPACE)
        if g.can_prestige and g.prestige < 5:
            before = g.prestige
            ui.key(pg.K_p)
            ui.draw()
            ui.step(1000)
            ui.event(pg.KEYDOWN, key=pg.K_RETURN, mod=pg.KMOD_CTRL)
            assert g.prestige == before + 1 and not g.owned
            next_buy = 0
            ui.step(250)
            ui.draw()
            continue
        if len(g.owned) == len(pc.UPGRADES) and len(g.research_done) == len(pc.RESEARCH):
            ui.step(1000)
            return
        if ui.now >= next_buy:
            next_buy = ui.now + 1000
            unlocked = min(len(pc.UPGRADES), len(g.owned) + 1)
            index = min(range(unlocked), key=price_per_packet)
            uid = pc.UPGRADES[index]["id"]
            if g.packets >= g.upgrade_price(uid):
                before = g.owned.get(uid, 0)
                _select(ui, "upgrades", index)
                if g.minigame:
                    _solve(ui, uid)
                    _select(ui, "upgrades", index)
                assert g.owned.get(uid) == before + 1
        if g.rfc_unlocked and not pc._overlay(g) and ui.now >= next_invest:
            next_invest = ui.now + 2300
            _invest(ui)
        ui.step(250)
    raise AssertionError(f"Ziel verfehlt nach {g.prestige} Aufstiegen mit {len(g.owned)} Geräten")


def test_complete_campaign_and_reload(ui, monkeypatch):
    rng = random.Random(886)
    monkeypatch.setattr(pc, "random", rng)
    monkeypatch.setattr(challenges, "random", rng)
    g = ui.g
    with pc.SaveWorker(g._slot) as g.writer:
        _run(ui)
        assert g.save_on_exit()
    resumed = pc.Game()
    assert resumed.packets == g.packets
    assert resumed.owned == g.owned and len(g.owned) == len(pc.UPGRADES)
    assert resumed.prestige == 5 and resumed.prestige_mult == g.prestige_mult
    assert resumed.research_done == {r["id"] for r in pc.RESEARCH}
    assert resumed.minigames_won == len(pc.TIER_CHALLENGE)
    assert resumed.contract.completed == g.contract.completed >= 100
    assert resumed.achievements == g.achievements == {a["id"] for a in pc.ACHIEVEMENTS}
