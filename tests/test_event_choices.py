"""Grenzfälle bei Kosten und späteren Folgen von Netzwerkentscheidungen."""

import pytest

import packet_clicker as pc


def _choice(name):
    return next(choice for choice in pc.CHOICE_EVENTS if choice["id"] == name)


def test_scrubbing_requires_the_full_rfc_cost_and_keeps_alternative_open(game):
    game.event_choice = _choice("ddos_choice")
    game.rfc_points = 7.99
    assert not game.can_choose_event(0)
    assert not game.resolve_event_choice(0)
    assert game.rfc_points == 7.99
    assert game.event_choice is not None
    assert game.can_choose_event(1)
    assert game.resolve_event_choice(1)
    assert game.event["id"] == "ddos"
    assert game.rfc_points == 7.99


def test_scrubbing_exact_cost_is_charged_once(game):
    game.event_choice = _choice("ddos_choice")
    game.rfc_points = 8.0
    assert game.can_choose_event(0)
    assert game.resolve_event_choice(0)
    assert not game.resolve_event_choice(0)
    assert game.event is None
    assert game.event_choice is None
    assert game.rfc_points == 0


@pytest.mark.parametrize("index", [-1, 2, None, "1", True])
def test_invalid_choice_never_selects_another_option(game, index):
    game.event_choice = _choice("peer_choice")
    game.packets = 10
    assert not game.resolve_event_choice(index)
    assert game.event_choice and game.event is None
    assert game.packets == 10


def test_no_unaffordable_choices_are_offered(game, monkeypatch):
    monkeypatch.setattr(pc.random, "random", lambda: 0.0)
    monkeypatch.setattr(pc.random, "choice", lambda options: options[0])
    game.total_packets = 51
    game.next_event = 0
    game.update(1)
    assert game.event_choice["id"] != "ddos_choice"
    assert game.can_choose_event(0) and game.can_choose_event(1)


def test_postponed_patch_triggers_once_and_honors_research(game, monkeypatch):
    now = 100_000
    monkeypatch.setattr(pc.pygame.time, "get_ticks", lambda: now)
    monkeypatch.setattr(pc.random, "random", lambda: 0.0799)
    game.research_done = {"bgpcom", "zerotrust"}
    game._invalidate_fx()
    game.owned = {"hub": 10}
    game.event_choice = _choice("patch_choice")
    assert game.resolve_event_choice(1)
    assert game.deferred_zeroday and game.event is None
    now += 11_999
    game.update(11_999)
    assert game.event is None
    now += 1
    game.update(1)
    assert game.event["id"] == "zeroday"
    assert game.event_until == now + 4000
    assert game.pps_drain == pytest.approx(5.0 * 0.05 * 0.4)
    assert game.events_seen == 1
    assert not game.deferred_zeroday
    now += 4000
    game.update(4000)
    assert game.event is None
    assert game.events_seen == 1


def test_risk_boundary_is_exclusive_and_choice_is_not_rerolled(game, monkeypatch):
    monkeypatch.setattr(pc.random, "random", lambda: 0.08)
    game.event_choice = _choice("patch_choice")
    assert game.resolve_event_choice(1)
    assert not game.resolve_event_choice(1)
    assert not game.deferred_zeroday and game.event is None


def test_pending_consequence_survives_reload_and_resets_on_prestige(game, monkeypatch):
    monkeypatch.setattr(pc.random, "random", lambda: 0.0)
    game.event_choice = _choice("patch_choice")
    game.resolve_event_choice(1)
    game.save()
    resumed = pc.Game()
    assert resumed.deferred_zeroday
    resumed.do_prestige()
    assert not resumed.deferred_zeroday
