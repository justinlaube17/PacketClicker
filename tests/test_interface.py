"""Tests über die gleichen Fenster-, Eingabe- und Zeichenpfade wie im Spiel."""

from pathlib import Path

import pygame as pg
import pytest

import packet_challenges as challenges
import packet_clicker as pc
import packet_hud as hud
import packet_panels as panels


@pytest.mark.parametrize("index", range(len(pc.RESOLUTIONS)))
def test_first_hub_from_visible_targets_in_every_resolution(ui, index):
    g = ui.g
    g.res_idx = index
    pc.apply_display_settings(g)
    assert pc.screen.get_size() == pc.RESOLUTIONS[index]
    for button in [*panels.MENU.values(), *hud.TOP.values(), hud.SEND, challenges.START]:
        pixels = pc.ui.rect(button)
        assert button.collidepoint(pc.ui.logical(pixels.topleft))
        assert not button.collidepoint(pc.ui.logical(pixels.midright))
        assert not button.collidepoint(pc.ui.logical(pixels.midbottom))
    ui.draw()
    ui.click(panels.MENU["start"])
    ui.draw()
    ui.click(hud.TARGET)
    ui.key(pg.K_SPACE)
    ui.step(80_000)
    assert g.packets == g.play_secs == 0
    ui.click(panels.INTRO_OK)
    for i in range(12):
        ui.click(hud.SEND if i % 2 else hud.TARGET)
        ui.step(55)
    assert g.contract.ready and g.packets == 12
    assert len(g.floats) == 4 and len(g.click_shockwaves) <= 8
    ui.draw()
    ui.key(pg.K_e)
    ui.key(pg.K_e)
    assert g.packets == 50 and "abgeschlossen" in g.notice["title"]
    ui.click(hud.shop_rect(g, 0))
    ui.draw()
    ui.click(challenges.START)
    ui.step(50)
    ui.draw()
    for cable in g.minigame["cables"]:
        ui.drag(cable["end_pos"], challenges._cp_port_pos(cable["pc_idx"]))
    assert g.minigame["result"] == "won"
    ui.step(pc.MG_RESULT_DELAY + 1)
    ui.click(hud.shop_rect(g, 0))
    ui.step(1000)
    assert g.owned == {"hub": 1}
    assert g.packets == 0.5 and g.minigames_won == 1
    assert pc.Game().owned == g.owned


def test_settings_drag_does_not_unmute_silently_across_sessions(ui):
    ui.click(panels.MENU["settings"])
    ui.draw()
    slider = panels.SETTINGS["music_volume"]
    ui.click(slider.midright)
    assert ui.g.music_volume == 100
    ui.drag(slider.midright, slider.midleft)
    ui.click(panels.SETTINGS["sfx"])
    ui.click(panels.SETTINGS["motion"])
    assert not ui.g.music_volume and ui.g.sfx_muted
    ui.key(pg.K_ESCAPE)
    g = ui.play()
    ui.click(hud.TARGET)
    ui.draw()
    assert g.reduced_motion and not g.click_shockwaves and not g.net_packets
    for _ in range(30):
        ui.click(hud.TARGET)
    assert len(g.floats) == 1
    resumed = pc.Game()
    assert resumed.reduced_motion and resumed.sfx_muted and not resumed.music_volume


def test_help_and_tabs_kept_separate_from_shop_and_keyboard_input(ui):
    g = ui.play()
    ui.key(pg.K_F1)
    ui.click(hud.shop_rect(g, 0))
    ui.key(pg.K_SPACE)
    ui.key(pg.K_TAB)
    ui.step(5500)
    assert g.play_secs == g.packets == 0 and not g.minigame
    ui.key(pg.K_ESCAPE)
    ui.key(pg.K_TAB)
    assert g.tab == "stats"
    ui.click(hud.STATS_MORE)
    assert g.state == "stats"
    ui.key(pg.K_ESCAPE)
    assert g.state == "playing"
    ui.click(hud.TABS["upgrades"])
    ui.event(pg.MOUSEWHEEL, x=0, y=-999)
    ui.step(1000)
    assert g.shop_scroll == pytest.approx(hud.shop_limit())
    assert hud.SHOP.contains(hud.shop_rect(g, len(pc.UPGRADES) - 1))
    ui.drag(hud.thumb(g.shop_scroll), hud.SCROLLBAR.midtop)
    assert g.shop_scroll == 0


def test_event_choice_must_be_visible_and_consumes_second_click(ui):
    g = ui.play()
    g.unlocked = set(pc.TIER_CHALLENGE)
    g.packets = g.total_packets = 50_000
    g.event_choice = next(e for e in pc.CHOICE_EVENTS if e["id"] == "peer_choice")
    ui.click((389, 405))
    ui.key(pg.K_1)
    assert g.packets == 50_000 and g.event_choice
    ui.draw()
    ui.step(60)
    ui.click((389, 405))
    assert g.packets == 50_000 and g.event_choice
    ui.step(400)
    # Diese Stelle liegt nach der Entscheidung auf der Firewall.
    for _ in range(4):
        ui.click((857, 468))
        ui.step(40)
    assert g.packets == 50_000 and not g.event_choice and not g.owned
    ui.step(300)
    ui.click((857, 468))
    assert g.owned == {"firewall": 1}


def test_choice_keeps_hardware_online_and_waits_for_the_player(ui):
    g = ui.play()
    g.owned = {"hub": 2}
    g.rfc_unlocked = True
    g.event_choice = next(e for e in pc.CHOICE_EVENTS if e["id"] == "peer_choice")
    ui.draw()
    for _ in range(10):
        ui.step(30_000)
    ui.draw()
    ui.key(pg.K_SPACE)
    assert g.packets == g.total_packets == 300
    assert g.rfc_points == pytest.approx(24) and g.contract.ready
    assert not g.hs_state and g.event_choice and not g.event
    assert g.next_event - ui.now == 45_000 and g.hs_next - ui.now == 60_000
    assert "60 Pakete" in panels.option_description(g, g.event_choice["options"][0])
    ui.key(pg.K_1)
    assert g.packets == 240 and g.event["id"] == "peering"


@pytest.mark.parametrize("reduced", [True, False])
def test_attack_filter_takes_number_and_mouse_without_moving_targets_in_quiet_mode(ui, reduced):
    g = ui.play()
    g.reduced_motion = reduced
    g._activate_event(next(ev for ev in pc.EVENTS if ev["id"] == "ddos"), ui.now)
    ui.step(10)
    pkt = g.ddos_packets[0]
    origin = pkt.x, pkt.y
    ui.step(820)
    assert ((pkt.x, pkt.y) == origin) == reduced
    assert len(g.ddos_packets) == 2
    other = g.ddos_packets[1]
    assert pkt.key != other.key
    ui.draw()
    end = g.event_until
    ui.key(pg.K_1 + pkt.key - 1)
    ui.key(pg.K_1 + pkt.key - 1)
    assert g.ddos_packets == [other] and g.event_until == end - 1500
    ui.click((other.x, other.y))
    assert not g.ddos_packets and g.event_until == end - 3000
    ui.step(900)
    g.event_until = ui.now + 200
    ui.key(pg.K_1 + g.ddos_packets[0].key - 1)
    assert g.event_until == ui.now and not g.ddos_packets
    ui.step(1)
    assert not g.event and g.total_clicks == 0


def test_storage_conflict_requires_visible_distinct_confirmation(ui):
    g = ui.play()
    slot = Path(pc.SAVE_PATH)
    slot.write_bytes(b'{"packets": 77}')
    ui.event(pg.QUIT)
    ui.draw()
    ui.click(panels.CONFIRM_OK)
    assert g.exit_failed
    ui.click(panels.CONFIRM_OK)
    ui.click(panels.CONFIRM_CANCEL)
    ui.key(pg.K_RETURN)
    assert g.running
    ui.draw()
    ui.step(300)
    ui.click(panels.confirm_buttons(g)[0])
    assert g.running
    ui.step(300)
    assert panels.confirm_buttons(g)[0] != panels.CONFIRM_OK
    ui.click(panels.confirm_buttons(g)[0])
    assert not g.running
    assert slot.read_bytes() == b'{"packets": 77}'


def test_quit_releases_cable_and_confirms_loss_exactly_once(ui):
    g = ui.play()
    g.packets = 100
    ui.click(hud.shop_rect(g, 0))
    ui.key(pg.K_RETURN)
    cable = g.minigame["cables"][0]
    ui.point(pg.MOUSEBUTTONDOWN, cable["end_pos"])
    ui.event(pg.QUIT)
    ui.point(pg.MOUSEBUTTONUP, (1150, 600))
    ui.key(pg.K_ESCAPE)
    assert cable["end_pos"] == cable["start_pos"]
    assert g.minigame["dragging_idx"] is None and g.packets == 100
    ui.event(pg.QUIT)
    ui.draw()
    ui.key(pg.K_RETURN)
    assert g.running
    ui.click(panels.CONFIRM_OK)
    assert not g.running
    after = pc.Game()
    assert after.packets == 75
    assert after.challenge_cd_left("hub") == pc.MG_COOLDOWN_MS


def test_cancelling_a_failed_quit_restores_the_minigame(ui, monkeypatch):
    g = ui.play()
    g.packets = 100
    g.start_minigame("hub")
    g.begin_challenge()
    monkeypatch.setattr(g, "save", lambda: False)
    ui.event(pg.QUIT)
    ui.draw()
    ui.click(panels.CONFIRM_OK)
    ui.key(pg.K_ESCAPE)
    assert g.packets == 100 and not g.challenge_cooldown
    assert g.would_forfeit and g.running


def test_keyboard_handshake_freezes_but_idle_production_continues(ui):
    g = ui.play()
    g.owned["hub"] = 2
    g._hs_start_phase("syn", ui.now)
    ui.key(pg.K_f)
    assert g.hs_state == "syn"
    ui.event(pg.WINDOWFOCUSLOST)
    ui.step(2500)
    ui.event(pg.WINDOWFOCUSGAINED)
    assert g.hs_state == "syn" and g.packets == 2.5
    for _ in range(3):
        ui.step(pc.HS_TRAVEL_MS // 2)
        ui.draw()
        ui.key(pg.K_f)
    assert g.hs_success == 1 and g.hs_perfects == 3
    assert g.click_buff_remaining == pc.HS_PERFECT_BUFF_MS
    assert "perfekt" in g.notice["title"] and not g.floats


def test_standby_gap_uses_offline_cap(ui):
    g = ui.play()
    g.owned["hub"] = 10
    ui.step(12 * 3600 * 1000)
    assert g.show_offline and g.play_secs == 0
    assert g.packets == 5 * pc.OFFLINE_CAP_SECS


def test_training_best_and_retry_never_change_campaign(ui):
    g = ui.g
    g.packets = g.total_packets = 100
    g.challenge_cooldown["hub"] = ui.now + 12_000
    ui.click(panels.MENU["training"])
    ui.draw()
    ui.key(pg.K_1)
    ui.key(pg.K_RETURN)
    ui.step(630)
    ui.event(pg.WINDOWFOCUSLOST)
    ui.step(90_000)
    ui.event(pg.WINDOWFOCUSGAINED)
    for cable in g.minigame["cables"]:
        ui.drag(cable["end_pos"], challenges._cp_port_pos(cable["pc_idx"]))
    ui.draw()
    ui.step(pc.MG_RESULT_DELAY + 500)
    assert g.minigame["record"] and g.training_best == {"hub": 630}
    ui.key(pg.K_RETURN)
    ui.step(pc.MG_CP_TIME_MS)
    assert g.minigame["result"] == "lost"
    ui.click(challenges.OVERVIEW)
    ui.key(pg.K_ESCAPE)
    assert g.state == "menu" and g.show_intro
    assert not g.unlocked and not g.mg_tutorials_seen
    assert g.packets == g.total_packets == 100
    assert g.play_secs == g.minigames_won == 0
    assert g.challenge_cd_left("hub") == 12_000
    assert pc.Game().training_best == {"hub": 630}


def test_frame_quick_send_uses_port_and_drops_only_once(ui):
    g = ui.g
    ui.click(panels.MENU["training"])
    ui.click(challenges.TRAIN_CARDS["switch"])
    ui.key(pg.K_RETURN)
    ui.step(10)
    mg = g.minigame
    ui.key(pg.K_SPACE)
    ui.key(pg.K_1 + mg["frame"]["col"])
    assert mg["frame"] and mg["lives"] == pc.MG_FF_LIVES
    for index in range(pc.MG_FF_GOAL):
        ui.step(390)
        ui.step(100)
        frame = mg["frame"]
        port = pc.MG_FF_PORTS.index(frame["port"])
        ui.key(pg.K_1 + port)
        ui.key((pg.K_DOWN, pg.K_SPACE, pg.K_1 + port)[index % 3])
        ui.key(pg.K_DOWN)
        assert mg["score"] == index + 1 and not mg["frame"]
        ui.draw()
    assert mg["result"] == "won" and g.training_best["switch"] < 6_000
    assert not g.unlocked and not g.minigames_won


def test_first_hub_can_be_obtained_entirely_by_keyboard(ui):
    g = ui.play()
    for _ in range(12):
        ui.key(pg.K_SPACE)
    ui.key(pg.K_e)
    ui.key(pg.K_DOWN)
    assert hud.focus_rect(g) == hud.shop_rect(g, 0)
    ui.key(pg.K_RETURN)
    ui.key(pg.K_RETURN)
    c = g.minigame["cables"]
    for row in range(3):
        ui.key(pg.K_1 + row)
        ui.draw()
        plug = next(item for item in c if item["slot_idx"] == row)
        ui.key(pg.K_a + plug["pc_idx"])
        ui.step(130)
    assert g.minigame["result"] == "won"
    ui.key(pg.K_RETURN)
    ui.key(pg.K_RETURN)
    assert g.owned == {"hub": 1}
    ui.key(pg.K_LEFT)
    assert g.buy_mode == "max"
    for _ in range(len(pc.UPGRADES) - 1):
        ui.key(pg.K_DOWN)
        assert hud.SHOP.contains(hud.focus_rect(g))
    ui.draw()
    assert g.key_focus == len(pc.UPGRADES) - 1


def test_settings_and_research_by_keyboard(ui):
    g = ui.g
    ui.click(panels.MENU["settings"])
    for _ in range(list(panels.SETTINGS).index("music_volume") + 1):
        ui.key(pg.K_DOWN)
    ui.draw()
    previous = g.music_volume
    ui.key(pg.K_LEFT)
    assert g.music_volume == previous - 5
    ui.key(pg.K_ESCAPE)
    ui.play()
    g.rfc_unlocked, g.rfc_points = True, 300
    ui.key(pg.K_TAB)
    ui.key(pg.K_RIGHT)
    ui.key(pg.K_RETURN)
    ui.key(pg.K_DOWN)
    ui.draw()
    ui.key(pg.K_RETURN)
    assert g.research_done == {"subnet", "ospf"}
    ui.key(pg.K_TAB)
    ui.key(pg.K_RETURN)
    assert g.rfc_upgrades == {"overclock": 1}
    ui.key(pg.K_F1)
    ui.draw()
    ui.click(panels.HELP_OK)
    assert pc._overlay(g) is None


def test_credits_and_font_licenses_can_be_read_without_leaving_game(ui):
    ui.click(panels.MENU["settings"])
    ui.click(panels.SETTINGS["credits"])
    assert ui.g.state == "credits" and ui.g.credit_page == 0
    ui.draw()
    pages = panels.credit_pages()
    assert any("Tomasz Kucza" in line for line in pages[0])
    assert any("Bitstream" in line for line in pages[1])
    ui.click(panels.CREDITS_NEXT)
    for i in range(1, len(pages)):
        assert ui.g.credit_page == i
        ui.draw()
        ui.key(pg.K_RIGHT)
    assert ui.g.credit_page == len(pages) - 1
    ui.event(pg.MOUSEWHEEL, y=1)
    assert ui.g.credit_page == len(pages) - 2
    ui.key(pg.K_ESCAPE)
    assert ui.g.state == "settings"
    ui.click(panels.SETTINGS["back"])
    assert ui.g.state == "menu"


@pytest.mark.parametrize("reduced", [True, False])
def test_prestige_feedback_never_blocks_play_or_changes_the_reward(ui, reduced):
    g = ui.play()
    g.reduced_motion = reduced
    g.total_packets = g.packets = g.prestige_target
    ui.key(pg.K_p)
    ui.draw()
    ui.event(pg.KEYDOWN, key=pg.K_RETURN, mod=pg.KMOD_CTRL)
    assert g.ascension_ms == pc.ASCENSION_MS and g.prestige == 1
    for dt in (200, 150, 300, 330, 350):
        ui.step(dt)
        ui.draw()
        ui.click(hud.TARGET)
    assert g.packets == 10 and g.total_clicks == 5
    ui.step(pc.ASCENSION_MS)
    ui.draw()
    assert not g.ascension_ms
