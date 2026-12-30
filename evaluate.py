"""Score the forecasts on every eligible player and write results.json.

Each league is forecast using only the outcomes of the other four.
"""
import collections, json, pathlib, random

import beta

WIDTH = 10          # peers are players within 10 first-half percentile points
WIDTHS = (2.5, 5, 10, 15, 20, 30)          # sensitivity check only, the result uses WIDTH
RANKS = (0, 25, 50, 75, 85, 95, 100)        # first-half rank bands for the error analysis
TOP = 75            # percentile that marks the top quarter
RESAMPLES = 2000
ALTERNATIVES = {"base": "Average frequency", "persist": "Top players stay on top"}

def share(players, outcomes, default=0.0):
    """Share of players in the second-half top quarter; not being ranked counts as a miss."""
    return sum(outcomes.get(p, 0) >= TOP for p in players) / len(players) if players else default

def claims(first, second, team, league, width=WIDTH):
    """One row per player and metric: three forecasts from the other leagues, and the outcome."""
    rows = []
    for (role, metric), ranks in first.items():
        outcomes = second[role, metric]
        for held_out in sorted({league[p] for p in ranks}):
            train = {p: pct for p, pct in ranks.items() if league[p] != held_out}
            base = share(train, outcomes)
            stay = {top: share([p for p, pct in train.items() if (pct >= TOP) == top], outcomes, base)
                    for top in (True, False)}
            for pid, pct in ranks.items():
                if league[pid] != held_out:
                    continue
                peers = [p for p, other in train.items() if abs(other - pct) <= width]
                rows.append({"player": pid, "role": role, "metric": metric, "club": team[pid],
                             "h1": pct, "h2": outcomes.get(pid), "prob": share(peers, outcomes, base),
                             "base": base, "persist": stay[pct >= TOP],
                             "hit": outcomes.get(pid, 0) >= TOP, "ranked": pid in outcomes})
    return rows

def brier(rows, field):
    """Mean squared distance between forecast and outcome: 0 is perfect, lower is better."""
    return sum((r[field] - r["hit"]) ** 2 for r in rows) / len(rows)

def interval(rows, alternative, seed=0):
    """95% interval of brier(alternative) - brier(prob), resampling whole clubs."""
    clubs = collections.defaultdict(lambda: [0.0, 0])
    for r in rows:
        clubs[r["club"]][0] += (r[alternative] - r["hit"]) ** 2 - (r["prob"] - r["hit"]) ** 2
        clubs[r["club"]][1] += 1
    totals, rng, gains = list(clubs.values()), random.Random(seed), []
    for _ in range(RESAMPLES):
        sample = rng.choices(totals, k=len(totals))
        gains.append(sum(g for g, _ in sample) / sum(n for _, n in sample))
    gains.sort()
    return gains[int(0.025 * RESAMPLES)], gains[int(0.975 * RESAMPLES) - 1]

def calibration(rows):
    """Average forecast and observed frequency in ten equal-width bins, skipping empty ones."""
    bins = collections.defaultdict(list)
    for r in rows:
        bins[min(int(r["prob"] * 10), 9)].append(r)
    return [{"forecast": sum(r["prob"] for r in b) / len(b), "observed": sum(r["hit"] for r in b) / len(b),
             "claims": len(b)} for _, b in sorted(bins.items())]

def by_rank(rows):
    """Average forecast and observed frequency by first-half rank: where is the method biased?"""
    out = []
    for low, high in zip(RANKS, RANKS[1:]):
        band = [r for r in rows if low <= r["h1"] < high]
        if band:
            out.append({"from": low, "to": high, "claims": len(band),
                        "forecast": sum(r["prob"] for r in band) / len(band),
                        "observed": sum(r["hit"] for r in band) / len(band)})
    return out

def scores(rows):
    out = {"claims": len(rows), "hits": sum(r["hit"] for r in rows), "brier": brier(rows, "prob")}
    for alt in ALTERNATIVES:
        out[alt] = {"brier": brier(rows, alt), "gain": interval(rows, alt)}
    return out

def summarise(rows, players, minutes, by_width):
    """Everything the page and the carousel show."""
    examples = {}
    for title, ids in beta.SHOWCASE.items():
        examples[title] = [
            {"name": beta.text(players[pid]["shortName"]), "role": mine[0]["role"],
             "minutes": [minutes[0][pid], minutes[1][pid]],
             "rows": [{"metric": beta.METRICS[r["metric"]], **{k: r[k] for k in ("h1", "h2", "prob", "hit")}}
                      for r in mine]}
            for pid in ids if (mine := [r for r in rows if r["player"] == pid])]
    return {"players": len({r["player"] for r in rows}), "clubs": len({r["club"] for r in rows}),
            "leagues": len(beta.LEAGUES), "overall": scores(rows),
            "ranked_only": scores([r for r in rows if r["ranked"]]),
            "by_role": {k: scores([r for r in rows if r["role"] == k]) for k in beta.ROLES},
            "by_metric": {v: scores([r for r in rows if r["metric"] == k]) for k, v in beta.METRICS.items()},
            "calibration": calibration(rows), "by_rank": by_rank(rows), "by_width": by_width,
            "examples": examples}

def main():
    players = {p["wyId"]: p for p in beta.load("players.json")}
    roles = {pid: p["role"]["code2"] for pid, p in players.items()}
    minutes, counts, team, league = beta.aggregate()
    first, second = (beta.rank_half(h, minutes, counts, roles) for h in (0, 1))
    data = first, second, team, league
    by_width = {str(w): brier(claims(*data, width=w), "prob") for w in WIDTHS}
    results = summarise(claims(*data), players, minutes, by_width)
    pathlib.Path("results.json").write_text(json.dumps(results, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: results[k] for k in ("players", "clubs", "overall", "ranked_only")}, indent=1))

if __name__ == "__main__":
    main()
