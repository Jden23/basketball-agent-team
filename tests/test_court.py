import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from agents import Memory, make_team, rule_based_choice  # noqa: E402
from court import QUARTERS, TURNS_PER_QUARTER, Game  # noqa: E402


def test_legal_actions_exclude_passing_to_self():
    game = Game(seed=1)
    game.holder = "SF"
    legal = game.legal_actions()
    assert "pass:SF" not in legal
    assert "pass:PG" in legal and "pass:C" in legal
    assert "shoot" in legal and "drive" in legal


def test_illegal_action_becomes_drive():
    game = Game(seed=1)
    game.step("fly")  # not a real action
    assert game.events[-1]  # game still moved on
    assert game.turn == 1


def test_game_ends_after_all_quarters():
    game = Game(seed=3)
    while not game.is_over:
        game.step("drive")
    assert game.quarter == QUARTERS + 1
    assert game.turn == 0
    assert len(game.events) == QUARTERS * TURNS_PER_QUARTER


def _values(*vals):
    it = iter(vals)
    return lambda: next(it)


def test_block_gives_ball_to_defense_and_no_points():
    game = Game(seed=0)
    game.rng.random = _values(0.0)  # the first roll is a block
    game.step("shoot")
    assert game.score == {"Red": 0, "Blue": 0}
    assert game.possession == "Blue"
    assert "BLOCKED" in game.events[-1]


def test_shot_scores_only_for_shooting_team():
    game = Game(seed=0)
    game.rng.random = _values(0.9, 0.0)  # no block, then the shot goes in
    game.step("shoot")
    assert game.score == {"Red": 2, "Blue": 0}
    assert game.possession == "Blue"


def test_missed_shot_scores_nothing():
    game = Game(seed=0)
    game.rng.random = _values(0.9, 0.99)  # no block, then the shot misses
    game.step("shoot")
    assert game.score == {"Red": 0, "Blue": 0}


def test_bad_pass_is_a_turnover():
    game = Game(seed=0)
    game.rng.random = lambda: 0.99  # pass fails
    game.step("pass:C")
    assert game.possession == "Blue"
    assert game.holder == "PG"


def test_rule_based_choice_is_always_legal():
    game = Game(seed=5)
    for holder in ["PG", "SF", "C"]:
        game.holder = holder
        assert rule_based_choice(game, game.legal_actions()) in game.legal_actions()


def test_memory_keeps_only_recent_items():
    memory = Memory()
    for i in range(20):
        memory.add(f"play {i}")
    assert len(memory.episodes) == 10
    assert "play 19" in memory.as_text()
    assert "play 0" not in memory.as_text()


def test_shot_clock_forces_a_shot():
    game = Game(seed=0)
    game.rng.random = lambda: 0.0  # passes always work
    for _ in range(4):
        game.step("pass:SF" if game.holder != "SF" else "pass:C")
    assert game.possession == "Red"
    game.step("pass:C")  # the shot clock is out, so this becomes a shot
    assert "pass" not in game.events[-1]


def test_make_team_has_five_positions():
    team = make_team("Red")
    assert set(team) == {"PG", "SG", "SF", "PF", "C"}
