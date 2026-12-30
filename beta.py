"""Turn the raw events into percentiles by role: first half of 2017/18 and second half."""
import collections, json, pathlib

DATA = pathlib.Path("data")
LEAGUES = ("England", "France", "Germany", "Italy", "Spain")
CUTOFF = "2018-01-01"
MIN_MINUTES = 450
SHOWCASE = {
    "Young prospects (21 or younger on 1 Jan 2018)": (353833, 425925, 397178, 346101, 388267),
    "Established stars": (3359, 3322, 38021, 120353, 3306),
}
ROLES = {"DF": "Defenders", "MD": "Midfielders", "FW": "Forwards"}
METRICS = {
    "shots": "Shots /90", "key_passes": "Key passes /90", "passes": "Passes /90",
    "interceptions": "Interceptions /90", "pass_acc": "Pass accuracy", "duel_win": "Duels won",
}
RATIOS = {"pass_acc": ("pass_ok", "passes"), "duel_win": ("duel_ok", "duels")}

def load(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))

def text(s):
    """The source stores some names with literal \\uXXXX sequences."""
    return s.encode().decode("unicode_escape") if "\\u" in s else s

def aggregate():
    """Per half (0 = before cutoff): approximate minutes, event counts; last first-half club and league."""
    mins = [collections.Counter(), collections.Counter()]
    counts = [collections.defaultdict(collections.Counter) for _ in range(2)]
    team, league_of = {}, {}
    for league in LEAGUES:
        half_of = {}
        for m in sorted(load(f"matches_{league}.json"), key=lambda m: m["dateutc"]):
            h = half_of[m["wyId"]] = int(m["dateutc"][:10] >= CUTOFF)
            for tid, t in m["teamsData"].items():
                f = t["formation"]
                subs = f.get("substitutions")
                subs = subs if isinstance(subs, list) else []
                off = {s["playerOut"]: s["minute"] for s in subs}
                played = {p["playerId"]: off.get(p["playerId"], 90) for p in f["lineup"]}
                played |= {s["playerIn"]: max(0, 90 - s["minute"]) for s in subs}
                for pid, n in played.items():
                    mins[h][pid] += n
                    if h == 0:
                        team[pid], league_of[pid] = tid, league
        for e in load(f"events_{league}.json"):
            if not e["playerId"]:
                continue
            c = counts[half_of[e["matchId"]]][e["playerId"]]
            tags, kind = {t["id"] for t in e["tags"]}, e["eventName"]
            if kind == "Pass":
                c["passes"] += 1
                c["pass_ok"] += 1801 in tags
            elif kind == "Duel":
                c["duels"] += 1
                c["duel_ok"] += 703 in tags
            c["shots"] += kind == "Shot"
            c["key_passes"] += 302 in tags
            c["interceptions"] += 1401 in tags
    return mins, counts, team, league_of

def percentiles(values):
    """Share of the group strictly below plus half of the ties, 0-100."""
    ordered = collections.Counter(values.values())
    below, rank = 0, {}
    for v in sorted(ordered):
        rank[v] = 100 * (below + ordered[v] / 2) / len(values)
        below += ordered[v]
    return {k: rank[v] for k, v in values.items()}

def rank_half(h, mins, counts, roles):
    """{(role, metric): {player: percentile}} among players with enough minutes in that half."""
    out = {}
    for role in ROLES:
        group = [p for p, r in roles.items() if r == role and mins[h][p] >= MIN_MINUTES]
        for m in METRICS:
            if m in RATIOS:
                num, den = RATIOS[m]
                vals = {p: counts[h][p][num] / counts[h][p][den] for p in group if counts[h][p][den] >= 15}
            else:
                vals = {p: counts[h][p][m] * 90 / mins[h][p] for p in group}
            out[role, m] = percentiles(vals)
    return out
