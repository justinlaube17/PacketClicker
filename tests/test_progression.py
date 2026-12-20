"""Forschungsboni, Ereignistakt, dauerhafte Entscheidungen und Prestige."""

import pytest

import packet_clicker as pc
from packet_content import EVENT_BY_ID


@pytest.mark.parametrize("upgrade, factor", [("vpn", 1.25), ("sdwan", 1.9)])
@pytest.mark.parametrize("hubs", [0, 200])
def test_global_multiplier_applies_only_once(game, upgrade, factor, hubs):
    game.owned["hub"] = hubs
    click = game.click_power
    rate = game.pps
    game.research_done = {upgrade}
    game._invalidate_fx()
    assert game.click_power == pytest.approx(click * factor)
    assert game.pps == pytest.approx(rate * factor)
    game._handshake_success(0, 0)
    assert game.packets == pytest.approx(max(pc.HS_BONUS_MIN, rate * pc.HS_BONUS_SECS) * factor)


def test_downtime_text_and_actual_cost_use_same_research(game):
    game.research_done = {"bgpcom", "zerotrust"}
    game._invalidate_fx()
    game.owned["hub"] = 20
    game.event_choice = next(e for e in pc.CHOICE_EVENTS if e["id"] == "ddos_choice")
    description = pc.panels.option_description(game, game.event_choice["options"][1])
    assert "7 Sekunden" in description and "70 %" in description
    game.resolve_event_choice(1)
    assert game.pps == pytest.approx(7)
    assert "70 %" in pc.hud.event_description(game, game.event)


def test_active_time_of_postponed_patch_survives_reload(game, monkeypatch):
    now = 15_000
    monkeypatch.setattr(pc.pygame.time, "get_ticks", lambda: now)
    game.deferred_zeroday = True
    game.next_event = now + 2_000
    assert game.save()
    now += 45_000
    after = pc.Game()
    now += 1999
    after.update(1999)
    assert not after.event and after.deferred_zeroday
    now += 1
    after.update(1)
    assert after.event["id"] == "zeroday" and not after.deferred_zeroday


def test_reloading_choice_keeps_cost_and_does_not_duplicate_reward(game, monkeypatch):
    now = 10_000
    monkeypatch.setattr(pc.pygame.time, "get_ticks", lambda: now)
    game.packets = 10_000
    game.event_choice = next(e for e in pc.CHOICE_EVENTS if e["id"] == "peer_choice")
    game.save()
    now += 1000
    choice = pc.Game()
    assert choice.resolve_event_choice(0)
    now += 12_000
    choice.save()
    now += 99_000
    after = pc.Game()
    assert after.packets == 8000 and after.events_seen == 1
    assert not after.event_choice and after.event["id"] == "peering"
    assert after.event_until - now == 3000


def test_handshake_and_attack_never_obscure_each_other(game, monkeypatch):
    now = 20_000
    monkeypatch.setattr(pc.pygame.time, "get_ticks", lambda: now)
    game.total_packets = 5000
    game._activate_event(EVENT_BY_ID["ddos"], now)
    game.hs_next = now
    game.update(0)
    assert game.event and not game.hs_state
    now += 16_000
    game.next_event = now
    game.update(16_000)
    assert not game.ddos_packets and game.hs_state == "syn"
    assert not game.event and not game.event_choice


def test_attack_targets_never_cover_controls(game):
    for _ in range(50):
        target = pc.DDoSPacket.spawn(pc.hud.MAP)
        while not target.done:
            assert pc.hud.MAP.collidepoint(target.x, target.y)
            assert target.y > 146 + target.radius
            assert not pc.hud.target_hit((target.x, target.y))
            target.update(70)


def test_prestige_clears_old_network_preserves_other_progress(game):
    game.tab = "research"
    game.buy_mode = "max"
    game.pps_peak = game.shop_scroll_target = game.shop_scroll = 75
    game.unlocked = {"hub"}
    game.training_best = {"router": 14362}
    game.rfc_points = 111
    game.owned = {"hub": 7}
    game.click(*pc.hud.TARGET)
    game.ddos_packets.append(pc.DDoSPacket.spawn(pc.hud.MAP))
    game.do_prestige()
    assert not game.click_shockwaves and not game.net_packets and not game.ddos_packets
    assert game.buy_mode == 1 and not game.shop_scroll and not game.shop_scroll_target
    assert game.tab == "upgrades" and game.pps_peak == 0
    assert game.training_best == {"router": 14362}
    assert game.unlocked == {"hub"} and game.rfc_points == 111


def test_late_prestige_requires_a_network_and_keeps_finite_headroom(game):
    game.research_done = {"hyperscale"}
    game._invalidate_fx()
    game.prestige = 4
    game.prestige_mult = 3**4
    assert game.prestige_target == pc.PRESTIGE_TARGET
    game.prestige = 20
    game.prestige_mult = float(3**20)
    game.click(*pc.hud.TARGET)
    assert not game.can_prestige
    game.prestige_mult = pc.MAX_PRESTIGE_MULT
    game.total_packets = game.prestige_target
    assert game.prestige_limit and not game.can_prestige
    game.do_prestige()
    assert game.prestige == 20
    game.owned = {u["id"]: 250 for u in pc.UPGRADES}
    game.rfc_upgrades = {"autoresolver": 500}
    game.contract = game._new_contract(10)
    game._credit_offline(86_400)
    assert game.save()
    assert pc.Game().packets == game.packets


@pytest.mark.parametrize("target, badge", [(14, "round_trip"), (100, "courier")])
def test_route_awards_are_based_on_claims_and_survive_prestige(game, target, badge):
    game.contract = game._new_contract(target - 1)
    game.contract.advance(game.contract.target)
    game._sync_achievements()
    assert badge not in game.achievements
    assert game.claim_contract()
    game.update(5)
    assert badge in game.achievements and game.delivery_ms
    game.do_prestige()
    assert game.contract.completed == target and not game.delivery_ms
    assert badge in pc.Game().achievements


def test_multiple_achievements_wait_for_each_other(game, monkeypatch):
    now = 15_000
    monkeypatch.setattr(pc.pygame.time, "get_ticks", lambda: now)
    game.total_clicks = 500
    game.update(0)
    assert len(game.ach_toasts) == 2
    first, second = game.ach_toasts
    assert second["born"] - first["born"] == pc.ACH_TOAST_MS
    now += pc.ACH_TOAST_MS
    game.update(pc.ACH_TOAST_MS)
    assert game.ach_toasts == [second]
