"""Routing-Aufträge vom ersten Paket bis zum Prestige-Neustart."""

import json
import time

import pytest

import packet_clicker as pc
from route_contracts import PORTS, RouteContract


def test_starter_pays_exactly_for_first_hub_once(game, monkeypatch):
    cues = []
    monkeypatch.setattr(pc, "play_sfx", lambda name, *a, **kw: cues.append(name))
    for _ in range(11):
        game.click(100, 100)
    assert not game.claim_contract()
    assert game.packets == game.contract.progress == 11
    game.click(100, 100)
    assert game.contract.ready
    assert game.claim_contract()
    assert not game.claim_contract()
    assert game.packets == game.total_packets == game.upgrade_price("hub")
    assert game.needs_challenge("hub")  # Auftrag überspringt keine Challenge.
    assert game.contract.completed == 1
    assert game.contract.progress == 0
    assert cues.count("route_ready") == cues.count("route_claim") == 1
    # Der Claim ist auch nach einem Neustart endgültig.
    resumed = pc.Game()
    assert resumed.contract == game.contract
    assert not resumed.claim_contract()


def test_only_new_production_counts_not_cash_or_spending(game):
    game.packets = 10_000
    game.click(100, 100)
    goal = game.contract.target
    game.unlocked.add("hub")
    assert game.buy_upgrade_bulk("hub", 10)
    assert game.contract.progress == 1
    assert game.contract.target == goal
    game.update(1000)
    assert game.contract.progress == pytest.approx(6)


def test_autoresolver_and_handshake_count_without_extra_manual_clicks(game):
    game.rfc_upgrades["autoresolver"] = 2
    game.update(1000)
    assert game.contract.progress == pytest.approx(1.0)
    game._handshake_success(100, 100)
    assert game.contract.ready
    assert game.total_clicks == 0
    assert game.total_packets > game.contract.target
    assert game.claim_contract()
    assert game.contract.progress == 0


def test_minigame_pauses_contract(game):
    game.owned = {"hub": 10}
    game.start_minigame("hub")
    game.update(1000)
    assert game.contract.progress == 0


def test_next_target_uses_upgrades_without_temporary_buffs(game):
    game.owned = {"router": 5}
    game.rfc_unlocked = True
    game.rfc_upgrades = {"autoresolver": 2}
    game.research_done = {"subnet", "osi"}
    game._invalidate_fx()
    normal = game._new_contract(1)
    game.event = {"pps_m": 3.0, "clk_m": 5.0}
    game.click_buff_until = pc.pygame.time.get_ticks() + 5000
    game.contract.advance(game.contract.target)
    game.claim_contract()
    assert game.contract == normal
    assert 27 <= normal.target / (game.raw_pps() + game.base_click_power) <= 30
    game.event = None
    game.click_buff_until = 0
    game.update(36_000)
    assert game.contract.ready


def test_rfc_reward_paid_only_after_unlock_and_never_rolled_over(game):
    game.owned = {"hub": 1, "switch": 1, "router": 1, "firewall": 1}
    assert game._new_contract(4).rfc_reward == 0
    game.rfc_unlocked = True
    game.contract = game._new_contract(4)
    reward = game.contract.rfc_reward
    assert reward > 0
    game.contract.advance(game.contract.target)
    assert game.claim_contract()
    assert game.contract.completed == 5
    assert game.contract.progress == 0
    assert game.rfc_points == reward


def test_no_old_cargo_or_old_reward_after_prestige(game):
    game.owned = {"quantum": 1}
    game.contract = game._new_contract(10)
    game.contract.advance(game.contract.target)
    game.do_prestige()
    assert game.contract.completed == 10
    assert game.contract.progress == 0
    assert not game.claim_contract()
    assert game.contract.target <= 25 * game.click_power
    assert game.contract.reward < game.upgrade_price("hub")


def test_save_restores_in_flight_contract_and_offline_advance(game):
    game.owned = {"hub": 10}
    game.contract = game._new_contract(3)
    game.contract.advance(7.5)
    game.save()
    assert pc.Game().contract == game.contract
    with open(pc.SAVE_PATH, encoding="utf-8") as file:
        save = json.load(file)
    save["last_played"] = time.time() - 3600
    with open(pc.SAVE_PATH, "w", encoding="utf-8") as file:
        json.dump(save, file)
    resumed = pc.Game()
    assert resumed.show_offline
    assert resumed.contract.ready
    assert resumed.contract.completed == 3
    assert resumed.packets == pytest.approx(resumed.offline_gain)
    assert resumed.claim_contract()
    assert resumed.contract.completed == 4
    assert resumed.contract.progress == 0


@pytest.mark.parametrize("old_route", [None, "bad", {}, {"completed": -1}])
def test_old_or_invalid_contract_keeps_rest_of_save(game, old_route):
    data = {"packets": 77, "total": 1234, "owned": {"router": 2}}
    if old_route is not None:
        data["contract"] = old_route
    with open(pc.SAVE_PATH, "w", encoding="utf-8") as file:
        json.dump(data, file)
    resumed = pc.Game()
    assert resumed.packets == 77
    assert resumed.owned == {"router": 2}
    assert resumed.contract.target >= 30 * resumed.pps
    assert resumed.contract.progress == 0


def test_completion_is_frame_rate_independent_and_clips_excess():
    for fps in (30, 60, 120, 144):
        route = RouteContract.issue(2, 5, 1, 0)
        ticks = int(route.target / 5 * fps)
        assert sum(route.advance(5 / fps) for _ in range(ticks)) == 1
        assert route.ready and not route.advance(1000)
        assert route.progress == route.target


def test_tour_wraps_and_scales_to_endgame():
    stop = PORTS[0]
    for i in range(len(PORTS) * 2):
        rate = 7.2e8 * 2**i
        route = RouteContract.issue(i, rate, 1 + 0.1 * rate, 1.2)
        assert route.origin == stop
        assert route.origin != route.destination
        assert 27 <= route.target / rate <= 60
        assert 0.19 < route.reward / route.target < 0.41
        assert route.rfc_reward > 0
        assert RouteContract.from_dict(route.to_dict()) == route
        stop = route.destination
    assert stop == PORTS[0]


def test_short_post_prestige_legs_cannot_farm_full_rfc_premiums(game):
    game.research_done = {r["id"] for r in pc.RESEARCH}
    game.rfc_upgrades = {"overclock": 20}
    game.rfc_unlocked = True
    game._invalidate_fx()
    game.do_prestige()
    game.owned = {"hub": 1}
    for completed in range(10):
        route = game._new_contract(completed)
        assert route.target <= 24 * game.base_click_power
        assert route.rfc_reward == 0


@pytest.mark.parametrize(
    "key, value",
    [
        ("progress", float("nan")),
        ("progress", 200),
        ("target", 0),
        ("reward", True),
        ("rfc_reward", -1),
        ("completed", 2.5),
    ],
)
def test_corrupt_contract_numbers_are_rejected(key, value):
    data = RouteContract.issue(0, 0, 1, 0, starter=True).to_dict()
    data[key] = value
    assert RouteContract.from_dict(data) is None
