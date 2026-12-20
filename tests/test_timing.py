"""Reproduzierbare Spielzeit, ohne echte Wartezeiten oder Bildschirmausgabe."""

import pytest

import packet_clicker as pc


@pytest.fixture
def simulation(tmp_path, monkeypatch):
    now = 5000
    monkeypatch.setattr(pc, "SAVE_PATH", str(tmp_path / "packet_save.json"))
    monkeypatch.setattr(pc.pygame.time, "get_ticks", lambda: now)
    monkeypatch.setattr(pc.time, "time", lambda: 10_000 + now / 1000)
    game = pc.Game()

    def step(ms, *, paused=False):
        nonlocal now
        now += ms
        if paused:
            game.pause_timers(ms)
        else:
            game.update(ms)
        return now

    return game, step


def test_menu_pause_freezes_timers_without_producing(simulation):
    game, step = simulation
    now = pc.pygame.time.get_ticks()
    game.owned = {"hub": 5}
    game.event = {"name": "Paketflut", "pps_m": 2}
    game.event_until = now + 800
    game.click_buff_until = now + 600
    game.challenge_cooldown["switch"] = now + 500
    game._hs_start_phase("syn", now - 400)
    game.ach_toasts.append({"born": now - 200})
    position = game._hs_packet_pos(now)
    now = step(90_000, paused=True)
    assert game._hs_packet_pos(now) == position
    assert game.next_event - now == 45_000
    assert game.event_until - now == 800
    assert game.click_buff_remaining == 600
    assert game.challenge_cd_left("switch") == 500
    assert now - game.ach_toasts[0]["born"] == 200
    assert game.packets == game.play_secs == game.contract.progress == 0


def test_autosave_after_active_time_only(simulation):
    game, step = simulation
    game.packets = 10
    step(100_000, paused=True)
    step(29_999)
    assert pc.Game().packets == 0
    step(1)
    assert pc.Game().packets == 10


@pytest.mark.parametrize("frames", [1, 30, 60, 120, 144])
def test_event_and_handshake_expire_within_frame(simulation, frames):
    game, step = simulation
    now = pc.pygame.time.get_ticks()
    game.owned = {"hub": 2}  # 1/s plus 1,1 pro Klick
    game.rfc_upgrades = {"autoresolver": 2}  # ein automatischer Klick/s
    game.event = {"name": "Test", "pps_m": 3.0, "clk_m": 2.0}
    game.event_until = now + 650
    game.click_buff_until = now + 325
    assert game.passive_rate == pytest.approx(3 + 4 * 1.1)
    for i in range(frames):
        step((i + 1) * 1000 // frames - i * 1000 // frames)
    hardware = 0.65 * 3 + 0.35
    clicks = (0.325 * 4 + 0.325 * 2 + 0.35) * 1.1
    assert game.packets == pytest.approx(hardware + clicks)
    assert game.contract.progress == pytest.approx(game.packets)
    assert game.total_packets == pytest.approx(game.packets)
    assert game.passive_rate == pytest.approx(2.1)
    assert game.play_secs == pytest.approx(1.0)
    assert not game.event and not game.click_buff_remaining


@pytest.mark.parametrize("fps", [30, 60, 120, 144])
def test_graph_keeps_fractional_sample_time(simulation, fps):
    game, step = simulation
    game.rfc_upgrades = {"autoresolver": 2}
    for i in range(fps * 9 // 2):
        step((i + 1) * 1000 // fps - i * 1000 // fps)
    assert game.pps_history == [0] * 38 + [1] * 10
    assert game._pps_sample_acc == 0


def test_zerotrust_reduces_theft_but_not_gross_production(simulation):
    game, step = simulation
    game.owned = {"hub": 2}
    game.research_done = {"zerotrust"}
    game._invalidate_fx()
    game.event = next(e for e in pc.EVENTS if e["id"] == "zeroday")
    game.event_until = pc.pygame.time.get_ticks() + 2000
    assert game.passive_rate == pytest.approx(0.98)
    step(1000)
    assert game.packets == pytest.approx(0.98)
    assert game.total_packets == game.contract.progress == 1


def test_challenge_tutorial_is_free_and_keeps_all_time(simulation):
    game, step = simulation
    game.packets = 50
    game.start_minigame("hub")
    assert game.minigame["tutorial"]
    step(60_000)
    game.abort_minigame()
    assert game.packets == 50 and game.challenge_cd_left("hub") == 0
    game.start_minigame("hub")
    step(90_000)
    assert game.play_secs == 0
    assert game.begin_challenge() and not game.begin_challenge()
    step(pc.MG_CP_TIME_MS - 1)
    assert game.minigame["result"] is None
    step(1)
    assert game.minigame["result"] == "lost"
    assert game.play_secs == pytest.approx(pc.MG_CP_TIME_MS / 1000)
    assert game.packets == pytest.approx(50 * (1 - pc.MG_FAIL_COST))
    game.abort_minigame()
    assert game.packets == pytest.approx(50 * (1 - pc.MG_FAIL_COST))
    assert game.challenge_cd_left("hub") == pc.MG_COOLDOWN_MS


def test_winning_is_immediate_and_escape_cannot_undo_it(simulation):
    game, _ = simulation
    game.packets = 50
    game.start_minigame("hub")
    game.begin_challenge()
    for cable in game.minigame["cables"]:
        game.cp_pickup(cable["start_pos"])
        game.cp_release(pc._cp_port_pos(cable["pc_idx"]))
    assert game.minigame["result"] == "won"
    assert "hub" in pc.Game().unlocked
    game.abort_minigame()
    assert game.minigame is None and game.minigames_won == 1
    assert game.packets == 50 and game.challenge_cd_left("hub") == 0


def test_cooldown_survives_restart_and_counts_wall_time(simulation):
    game, step = simulation
    game.start_minigame("hub")
    game.begin_challenge()
    game.abort_minigame()
    step(3000)
    resumed = pc.Game()
    assert resumed.challenge_cd_left("hub") == pc.MG_COOLDOWN_MS - 3000
    resumed.start_minigame("hub")
    assert resumed.minigame is None
    step(pc.MG_COOLDOWN_MS)
    assert pc.Game().challenge_cd_left("hub") == 0


@pytest.mark.parametrize(
    ("uid", "item"),
    [
        ("router", "packet_ip"),
        ("firewall", "packet"),
        ("dns", "query"),
        ("loadbal", "request"),
    ],
)
def test_feedback_does_not_consume_the_next_answer_window(simulation, uid, item):
    game, step = simulation
    game.unlocked = set(pc.TIER_CHALLENGE) - {uid}
    game.start_minigame(uid)
    assert game.begin_challenge()
    now = step(600)
    mg = game.minigame
    assert mg[item] is not None
    if uid == "router":
        game.rt_click(mg["correct"])
    elif uid == "firewall":
        game.pi_decide(mg["packet"]["expected"])
    elif uid == "dns":
        game.dns_pick(mg["query"]["correct"])
    else:
        game.lb_assign(0)
    assert mg["score"] == 1 and mg["feedback"]
    now = step(mg["next_spawn"] - now)
    if mg["feedback"]:
        assert mg[item] is None
        now = step(1000)
    assert mg[item] is not None and not mg["feedback"]
    if uid == "firewall":
        assert mg["deadline"] == now + mg["window_ms"]
    else:
        assert mg["timer_start"] == now


def test_minigame_suspends_handshake_and_can_itself_be_paused(simulation):
    game, step = simulation
    now = pc.pygame.time.get_ticks()
    game._hs_start_phase("ack", now - 100)
    before = game._hs_packet_pos(now)
    game.unlocked = {"hub", "switch", "router"}
    game.start_minigame("firewall")
    game.begin_challenge()
    now = step(600)
    mg = game.minigame
    window = mg["deadline"] - now
    now = step(20_000, paused=True)
    assert mg["deadline"] - now == window
    now = step(2000)
    assert game._hs_packet_pos(now) == before
    assert game.play_secs == pytest.approx(2.6)


def test_reduced_motion_removes_scroll_inertia(simulation):
    game, step = simulation
    game.reduced_motion = True
    game.shop_scroll_target = 100
    step(1)
    assert game.shop_scroll == 100


def test_slow_initial_frame_does_not_spend_the_fall_time(simulation):
    game, step = simulation
    game.unlocked = {"hub"}
    game.start_minigame("switch")
    game.begin_challenge()
    step(pc.MG_FF_FALL_BASE + 100)
    assert game.minigame["frame"]["y"] == 0
    assert game.minigame["lives"] == pc.MG_FF_LIVES


def test_input_after_deadline_counts_as_timeout_even_before_update(simulation, monkeypatch):
    game, step = simulation
    game.unlocked = {"hub", "switch", "router", "firewall"}
    game.start_minigame("dns")
    game.begin_challenge()
    now = step(600)
    mg = game.minigame
    correct = mg["query"]["correct"]
    monkeypatch.setattr(pc.pygame.time, "get_ticks", lambda: now + mg["timer_ms"])
    game.dns_pick(correct)
    assert mg["feedback"]["type"] == "timeout"
    assert mg["score"] == 0 and mg["lives"] == pc.MG_DNS_LIVES - 1
