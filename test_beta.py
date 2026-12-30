import beta

def test_percentiles_handles_ties():
    assert beta.percentiles({1: 0, 2: 0, 3: 5, 4: 9}) == {1: 25.0, 2: 25.0, 3: 62.5, 4: 87.5}

def test_first_half_ranking_ignores_second_half():
    roles = {1: "FW", 2: "FW"}
    mins = [{1: 900, 2: 900}, {1: 900, 2: 900}]
    empty = lambda: __import__("collections").Counter()
    counts = [{1: empty(), 2: empty()}, {1: empty(), 2: empty()}]
    counts[0][1]["shots"], counts[0][2]["shots"] = 10, 20
    before = beta.rank_half(0, mins, counts, roles)
    counts[1][1]["shots"], mins[1][1] = 999, 0
    assert beta.rank_half(0, mins, counts, roles) == before
