"""Klangbank, getrennte Pegel und Titelwechsel mit dem SDL-Dummytreiber."""

import random
from array import array
from unittest.mock import Mock

import pygame
import pytest

import packet_audio as audio
import packet_clicker as pc


@pytest.fixture
def mixer(game):
    pygame.mixer.stop()
    yield game
    pygame.mixer.stop()
    pygame.mixer.music.set_endevent(0)
    pygame.mixer.music.stop()
    pygame.mixer.music.unload()


def test_peak_budget_and_silent_edges():
    """Selbst bei gleichzeitigen Maximalpegeln kein Übersteuern."""
    levels = {}
    channels = pygame.mixer.get_init()[2]
    assert {
        "click",
        "boost",
        "buy",
        "bulk",
        "syn",
        "synack",
        "perfect",
        "win",
        "lose",
        "route_ready",
        "route_claim",
    } <= pc._audio.bank.keys()
    for indices, variants in pc._audio.bank.values():
        for sound in variants:
            data = array("h", sound.get_raw())
            assert not any(data[:channels]) and not any(data[-channels:])
            peak = max(max(data), -min(data))
            assert peak > 0
            for idx in indices:
                levels[idx] = max(levels.get(idx, 0), peak)
    assert sum(levels.values()) / 32767 + max(audio.INTRO_GAIN, audio.LOOP_GAIN) < 1


def test_click_variants_do_not_affect_gameplay_randomness(mixer, monkeypatch):
    state = random.getstate()
    # Ohne Zeitannahme über den Abstand zwischen Klick und Abfrage.
    output = Mock()
    output.get_busy.return_value = False
    monkeypatch.setattr(pygame.mixer, "Channel", lambda idx: output)
    for _ in range(6):
        pc.play_sfx("click")
    played = [call.args[0].get_raw() for call in output.play.call_args_list]
    assert len(played) == 6
    assert len(set(played)) > 1
    assert random.getstate() == state
    assert audio._note(22050, "tap", 54) == audio._note(22050, "tap", 54)
    assert random.getstate() == state


def test_click_burst_leaves_reward_channel_and_mute_stops_it(mixer):
    mixer.sfx_volume = 40
    pc.apply_audio_settings(mixer)
    for _ in range(40):
        pc.play_sfx("click")
    pc.play_sfx("prestige")
    reward = pc._audio.bank["prestige"][1][0]
    assert reward.get_num_channels() == 1
    assert reward.get_volume() == pytest.approx(0.4, abs=1 / 128)
    mixer.sfx_muted = True
    pc.apply_audio_settings(mixer)
    pc.play_sfx("prestige")
    assert not pygame.mixer.get_busy()
    mixer.sfx_muted = False
    pc.apply_audio_settings(mixer)
    pc.play_sfx("prestige")
    assert reward.get_num_channels() == 1
    assert reward.get_volume() == pytest.approx(0.4, abs=1 / 128)


def test_music_uses_current_track_gain_across_mute_and_transition(mixer):
    music = pygame.mixer.music
    mixer.music_volume = 50
    mixer.music_muted = True
    pc.apply_audio_settings(mixer)
    pc.start_bgm()
    assert music.get_busy() and music.get_volume() == 0
    assert music.get_endevent() == pc.MUSIC_END
    mixer.music_muted = False
    pc.apply_audio_settings(mixer)
    assert music.get_volume() == pytest.approx(audio.INTRO_GAIN / 2, abs=1 / 128)
    mixer.music_muted = True
    pc.apply_audio_settings(mixer)
    pc._start_bgm_loop()
    assert music.get_endevent() == 0 and music.get_volume() == 0
    mixer.music_muted = False
    mixer.sfx_muted = True
    pc.apply_audio_settings(mixer)
    assert music.get_busy()
    assert music.get_volume() == pytest.approx(audio.LOOP_GAIN / 2, abs=1 / 128)


def test_missing_intro_falls_back_to_loop(mixer, monkeypatch, tmp_path):
    monkeypatch.setattr(pc, "INTRO_PATH", str(tmp_path / "missing.mp3"))
    pc.start_bgm()
    assert pygame.mixer.music.get_busy()
    assert pygame.mixer.music.get_endevent() == 0


def test_silent_without_game_or_audio_device(monkeypatch):
    monkeypatch.setattr(pc, "CURRENT_GAME", None)
    pc.play_sfx("click")
    monkeypatch.setattr(pygame.mixer, "get_init", lambda: None)
    silent = audio.PacketAudio()
    assert not silent.bank
    silent.set_effects(80)
    silent.set_music(60)
    silent.start(pc.INTRO_PATH, pc.BGM_PATH, pc.MUSIC_END)
    silent.play("click")


def test_quiet_music_stays_audible_on_both_tracks(mixer):
    mixer.music_volume = 1
    pc.apply_audio_settings(mixer)
    pc.start_bgm()
    assert pygame.mixer.music.get_volume() > 0
    pc._start_bgm_loop()
    assert pygame.mixer.music.get_volume() > 0
    mixer.music_volume = 0
    pc.apply_audio_settings(mixer)
    assert pygame.mixer.music.get_volume() == 0


def test_start_and_reward_can_play_together(mixer):
    pc.play_sfx("start")
    pc.play_sfx("route_claim")
    assert pc._audio.bank["start"][1][0].get_num_channels() == 1
    assert pc._audio.bank["route_claim"][1][0].get_num_channels() == 1
    pc.play_sfx("research")
    assert pygame.mixer.Channel(audio.REWARD[0][0]).get_queue() is not None
    mixer.sfx_muted = True
    pc.apply_audio_settings(mixer)
    assert not pygame.mixer.get_busy()
    assert pygame.mixer.Channel(audio.REWARD[0][0]).get_queue() is None
