"""LLM forecaster: prompt, output contract and fallback. No API is called and nothing costs money.

`ask` is any function str -> str. The repo ships only a fake one, so the pipeline runs offline.
"""
import json
from collections.abc import Callable

def build_prompt(role: str, minutes: int, rows: list[dict]) -> str:
    """Anonymous on purpose: no name, club or league, and nothing from the second half."""
    facts = [{"metric": r["metric"], "first_half_pct": round(r["h1"]), "baseline": round(r["prob"], 2)}
             for r in rows]
    return ("A player is described by first-half percentiles within his role. For each metric give the "
            "probability that he finishes in the top quarter in the second half. Answer only with JSON "
            '{"<metric>": <probability 0-1>}.\n' + json.dumps({"role": role, "minutes": minutes, "facts": facts}))

def forecast(ask: Callable[[str], str], role: str, minutes: int, rows: list[dict], retries: int = 2):
    """Return ({metric: probability}, used_fallback). Invalid answers fall back to the baseline."""
    prompt = build_prompt(role, minutes, rows)
    wanted = {r["metric"] for r in rows}
    for _ in range(retries + 1):
        try:
            out = json.loads(ask(prompt))
            if set(out) == wanted and all(type(v) in (int, float) and 0 <= v <= 1 for v in out.values()):
                return out, False
            error = "keys must match the metrics and values must be between 0 and 1"
        except (ValueError, TypeError) as exc:
            error = str(exc)
        prompt += f"\nYour previous answer was rejected: {error}"
    return {r["metric"]: r["prob"] for r in rows}, True

def fake_model(prompt: str) -> str:
    """Stand-in that echoes the baseline. It shows the plumbing, not any LLM skill."""
    payload = json.loads(prompt.split("\n")[1])
    return json.dumps({f["metric"]: f["baseline"] for f in payload["facts"]})

if __name__ == "__main__":
    import page
    player = next(iter(page.load_results()["examples"].values()))[0]
    args = player["role"], player["minutes"][0], player["rows"]
    print(build_prompt(*args), forecast(fake_model, *args), sep="\n\n")
