import copy

import evaluate

KEY = ("FW", "shots")

def world():
    """Two leagues of four forwards; in league B the two best stay in the top quarter."""
    first = {KEY: {1: 10, 2: 40, 3: 80, 4: 90, 5: 10, 6: 40, 7: 80, 8: 90}}
    second = {KEY: {1: 10, 2: 40, 3: 80, 4: 20, 5: 10, 6: 40, 7: 80, 8: 90}}
    team = {p: "a" if p < 5 else "b" for p in range(1, 9)}
    league = {p: "A" if p < 5 else "B" for p in range(1, 9)}
    return first, second, team, league

def by_player(rows):
    return {r["player"]: r for r in rows}

def test_forecasts_use_only_the_other_leagues():
    rows = by_player(evaluate.claims(*world()))
    assert rows[4]["prob"] == 1.0            # peers 7 and 8 both made it
    assert rows[8]["prob"] == 0.5            # of peers 3 and 4, one made it
    assert rows[4]["base"] == 0.5 and rows[4]["persist"] == 1.0 and rows[1]["persist"] == 0.0

def test_own_league_outcomes_cannot_change_a_forecast():
    first, second, team, league = world()
    before = by_player(evaluate.claims(first, second, team, league))
    changed = copy.deepcopy(second)
    changed[KEY].update({1: 99, 2: 99, 3: 0, 4: 99})
    after = by_player(evaluate.claims(first, changed, team, league))
    for p in (1, 2, 3, 4):
        assert all(before[p][k] == after[p][k] for k in ("prob", "base", "persist"))

def test_missing_second_half_is_a_miss_and_flagged():
    first, second, team, league = world()
    del second[KEY][8]
    row = by_player(evaluate.claims(first, second, team, league))[8]
    assert row["hit"] is False and row["ranked"] is False

def test_no_similar_peer_falls_back_to_base_rate():
    first, second, team, league = world()
    first[KEY][1] = 60
    row = by_player(evaluate.claims(first, second, team, league))[1]
    assert row["prob"] == row["base"] == 0.5

def test_brier():
    rows = [{"prob": 0.5, "hit": True}, {"prob": 1.0, "hit": False}]
    assert evaluate.brier(rows, "prob") == 0.625

def test_interval_is_reproducible_and_contains_a_constant_gain():
    rows = [{"prob": 1.0, "base": 0.5, "hit": True, "club": c} for c in "abc"]
    assert evaluate.interval(rows, "base") == (0.25, 0.25)
    mixed = rows + [{"prob": 0.0, "base": 0.5, "hit": True, "club": "d"}]
    low, high = evaluate.interval(mixed, "base")
    assert (low, high) == evaluate.interval(mixed, "base") and low < 0.0 < high

def test_calibration_bins_include_both_ends():
    rows = [{"prob": p, "hit": h} for p, h in ((0.0, False), (0.05, True), (1.0, True))]
    assert evaluate.calibration(rows) == [
        {"forecast": 0.025, "observed": 0.5, "claims": 2}, {"forecast": 1.0, "observed": 1.0, "claims": 1}]

def test_wider_window_includes_more_peers():
    rows = by_player(evaluate.claims(*world(), width=45))
    assert rows[4]["prob"] == 1.0 and rows[3]["prob"] == 2 / 3     # player 3 now also sees peer 6

def test_by_rank_bands_do_not_overlap():
    rows = [{"h1": h, "prob": 0.5, "hit": True} for h in (0, 24.9, 25, 99.9)]
    assert [(b["from"], b["claims"]) for b in evaluate.by_rank(rows)] == [(0, 2), (25, 1), (95, 1)]
