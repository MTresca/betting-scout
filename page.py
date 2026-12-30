"""Tell the results in one page: results.json -> report.html, plus social.png if a browser is installed."""
import html, json, os, pathlib, shutil, subprocess, tempfile

import evaluate

MIN_BIN = 30        # calibration points with fewer claims are left out of the chart, not of the table
COLORS = """
:root,.light{--bg:#f7f7f5;--card:#fff;--ink:#191919;--mute:#666;--line:#e4e4df;--data:#257de0;--other:#a9a9a3}
.dark{--bg:#161615;--card:#1f1f1d;--ink:#efefef;--mute:#a3a39d;--line:#383834;--data:#338ced;--other:#6f6f69}
@media(prefers-color-scheme:dark){.auto{--bg:#161615;--card:#1f1f1d;--ink:#efefef;--mute:#a3a39d;--line:#383834;--data:#338ced;--other:#6f6f69}}
"""
CSS = COLORS + """
*{box-sizing:border-box}
body{margin:0;padding:32px 16px;background:var(--bg);color:var(--ink);font:16px/1.55 system-ui,sans-serif}
main{max-width:860px;margin:auto}h1{font-size:clamp(28px,6vw,44px);line-height:1.12;margin:0 0 12px}
h2{margin:44px 0 8px;font-size:24px}h3{margin:0;font-size:17px}p{margin:8px 0 14px}small,.mute{color:var(--mute)}
.lead{font-size:19px}.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:16px;overflow-x:auto}
.hero b{display:block;font-size:64px;line-height:1.1}.plot{max-width:560px;margin:auto}svg{display:block;width:100%;height:auto}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,380px),1fr));gap:14px}
table{width:100%;border-collapse:collapse;font-size:14px}th,td{text-align:right;padding:5px 6px;border-top:1px solid var(--line);font-variant-numeric:tabular-nums}
th:first-child,td:first-child{text-align:left;white-space:nowrap}th{color:var(--mute);font-weight:500}summary{cursor:pointer;margin-top:10px}
@media(max-width:520px){.card{padding:12px}.split th:nth-child(2),.split td:nth-child(2){display:none}svg text{font-size:21px}th,td{padding:5px 4px}}
"""

def less_error(scores, alternative):
    """Relative reduction in Brier score against an alternative; negative if the method loses."""
    return 1 - scores["brier"] / scores[alternative]["brier"]

def verdict(scores, alternative):
    """Wording that follows the interval, whichever way it goes."""
    low, high = scores[alternative]["gain"]
    return "beats" if low > 0 else "loses to" if high < 0 else "is not clearly different from"

def example_bin(results):
    """The calibration point nearest to a 60-70% forecast, used to explain the chart in words."""
    return min((b for b in results["calibration"] if b["claims"] >= MIN_BIN), key=lambda b: abs(b["forecast"] - 0.65))

def chart(results):
    """Calibration plot as inline SVG, coloured by the CSS variables around it."""
    x, y = (lambda v: 70 + 470 * v), (lambda v: 490 - 470 * v)
    out = ["<svg viewBox='0 0 572 560' role=img aria-label='Forecast probability against observed frequency' "
           "font-family='system-ui,sans-serif' font-size=15 fill='var(--mute)'>"]
    for t in (0, .25, .5, .75, 1):
        out.append(f"<path d='M{x(0)} {y(t)}H{x(1)}' stroke='var(--line)'/>"
                   f"<text x=60 y={y(t) + 5} text-anchor=end>{t:.0%}</text>"
                   f"<text x={x(t)} y=514 text-anchor=middle>{t:.0%}</text>")
    out.append(f"<path d='M{x(0)} {y(0)}L{x(1)} {y(1)}' stroke='var(--mute)' stroke-width=1.5 stroke-dasharray='6 4'/>"
               f"<text x={x(.94)} y={y(.96)} text-anchor=end>perfect forecasts</text>"
               f"<text x={x(.5)} y=546 text-anchor=middle>What the forecast said</text>"
               f"<text transform='translate(14 {y(.5)}) rotate(-90)' text-anchor=middle>How often it happened</text>")
    for b in results["calibration"]:
        if b["claims"] >= MIN_BIN:
            at = f"cx={x(b['forecast']):.1f} cy={y(b['observed']):.1f}"
            out.append(f"<g><title>Said {b['forecast']:.0%}, happened {b['observed']:.0%} ({b['claims']:,} forecasts)</title>"
                       f"<circle {at} r=18 fill=transparent /><circle {at} r=8 fill='var(--data)' stroke='var(--card)' stroke-width=2 /></g>")
    return "".join(out) + "</svg>"

def bars(scores):
    """Brier score of the method and its alternatives; the method is the only coloured bar."""
    items = [("This method", scores["brier"], "var(--data)")]
    items += [(name, scores[alt]["brier"], "var(--other)") for alt, name in evaluate.ALTERNATIVES.items()]
    top = max(v for _, v, _ in items)
    out = ["<svg viewBox='0 0 560 192' role=img aria-label='Average error by method' "
           "font-family='system-ui,sans-serif' font-size=17 fill='var(--ink)'>"]
    for i, (name, value, color) in enumerate(items):
        y0, w = 64 * i + 26, 460 * value / top
        out.append(f"<text x=0 y={y0 - 7}>{name}</text>"
                   f"<path d='M0 {y0}h{w - 4:.1f}q4 0 4 4v14q0 4 -4 4H0z' fill='{color}'/>"
                   f"<text x={w + 10:.1f} y={y0 + 17}>{value:.3f}</text>")
    return "".join(out) + "</svg>"

def breakdown(title, groups):
    head = f"<table class=split><tr><th>{title}<th>Forecasts<th>This method" + "".join(f"<th>{n}" for n in evaluate.ALTERNATIVES.values())
    return head + "".join(
        f"<tr><td>{html.escape(name)}<td>{s['claims']:,}<td><b>{s['brier']:.3f}</b>"
        + "".join(f"<td>{s[a]['brier']:.3f}" for a in evaluate.ALTERNATIVES) for name, s in groups.items()) + "</table>"

def player_card(p):
    out = [f"<section class=card><h3>{html.escape(p['name'])}</h3><small>{evaluate.beta.ROLES[p['role']][:-1]} · about "
           f"{p['minutes'][0]:,} then {p['minutes'][1]:,} minutes</small><table><tr><th>Metric<th>Rank before<th>Forecast"
           "<th>Rank after<th>Top quarter?"]
    for r in p["rows"]:
        after = "–" if r["h2"] is None else f"{r['h2']:.0f}"
        out.append(f"<tr><td>{html.escape(r['metric'])}<td>{r['h1']:.0f}<td><b>{r['prob']:.0%}</b><td>{after}"
                   f"<td>{'✓ yes' if r['hit'] else '✗ no'}")
    return "".join(out) + "</table></section>"

def render(results):
    s, b = results["overall"], example_bin(results)
    alts = "".join(
        f"<li>It <b>{verdict(s, a)}</b> “{name.lower()}”: {abs(less_error(s, a)):.0%} {'less' if less_error(s, a) >= 0 else 'more'} "
        f"error (95% interval of the difference: {s[a]['gain'][0]:+.3f} to {s[a]['gain'][1]:+.3f}).</li>"
        for a, name in evaluate.ALTERNATIVES.items())
    table = "".join(f"<tr><td>{c['forecast']:.0%}<td>{c['observed']:.0%}<td>{c['claims']:,}" for c in results["calibration"])
    groups = "".join(f"<h3 style='margin:22px 0 10px'>{html.escape(t)}</h3><div class=grid>{''.join(map(player_card, people))}</div>"
                     for t, people in results["examples"].items())
    return f"""<!doctype html><html lang=en class=auto><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>
<title>The Betting Scout</title><style>{CSS}</style><main>
<p class=mute>The Betting Scout · a football data project</p>
<h1>Can a scout's judgement be checked like a bet?</h1>
<p class=lead>“He will be one of the best passers in his role” is an opinion. “There is a 60% chance” is a forecast:
wait, look, and score it. I did that for {results['players']:,} players, using the first half of the 2017/18 season to
forecast the second.</p>
<div class='card hero'><b>{s['claims']:,}</b>forecasts settled, across {results['leagues']} leagues and {results['clubs']} clubs.
When the forecast was about {b['forecast']:.0%}, it came true {b['observed']:.0%} of the time.</div>
<h2>Do the percentages mean what they say?</h2>
<p>Each dot groups forecasts of similar confidence. The closer to the dashed line, the more honest the percentages.</p>
<div class=card><div class=plot>{chart(results)}</div><details><summary>See the numbers</summary>
<table><tr><th>Forecast<th>Happened<th>Forecasts{table}</table></details></div>
<p class=mute><small>Groups with fewer than {MIN_BIN} forecasts are in the table but not in the chart.</small></p>
<h2>Is it better than something simpler?</h2>
<p>Average error (Brier score): 0 is perfect, lower is better.</p>
<div class=card><div class=plot>{bars(s)}</div></div><ul>{alts}</ul>
<div class=card>{breakdown('Role', {evaluate.beta.ROLES[k]: v for k, v in results['by_role'].items()})}</div><br>
<div class=card>{breakdown('Metric', results['by_metric'])}</div>
<h2>Ten players you know</h2>
<p>Picked by hand as illustrations; they do not drive the result above. Ranks go from 0 to 100 within the role.</p>{groups}
<h2>How it works</h2>
<p><b>The question.</b> Will this player be in the top quarter of his role, for this metric, from January to May 2018?
Every defender, midfielder and forward with at least {evaluate.beta.MIN_MINUTES} minutes before January is included.</p>
<p><b>The forecast.</b> Take players with the same role and a similar rank before January, and count how many ended in the
top quarter. Only players from the other four leagues are used, so a league never helps to forecast itself.</p>
<p><b>The uncertainty.</b> Forecasts about teammates are not independent, so the intervals resample whole clubs.</p>
<h2>What it does not prove</h2>
<ul><li>It covers one season. The method carries over between leagues; whether it carries over between years is untested.</li>
<li>Players who hardly played after January count as “no”. Leaving them out, the error is
{results['ranked_only']['brier']:.3f} against {results['ranked_only']['base']['brier']:.3f} and {results['ranked_only']['persist']['brier']:.3f}
for the two alternatives.</li>
<li>Ranks compare all five leagues together, and minutes are approximate.</li>
<li>No language model was tested. The code includes the prompt, the checks and the fallback for one, run only with a stand-in.</li>
<li>“Bet” means a forecast that can be checked. This is not betting advice.</li></ul>
<p class=mute><small>Data: Pappalardo et al., <i>A public data set of spatio-temporal match events in soccer competitions</i>,
Scientific Data 6, 236 (2019), Wyscout, CC BY 4.0; aggregated by this project.</small></p></main></html>"""

def social(results):
    """A 1200 x 627 picture for the post and the README."""
    return f"""<!doctype html><html lang=en><meta charset=utf-8><style>{COLORS}
body{{margin:0;width:1200px;height:627px;display:flex;align-items:center;gap:40px;padding:0 48px;box-sizing:border-box;
background:var(--card);color:var(--ink);font:24px/1.4 system-ui,sans-serif}}h1{{font-size:50px;line-height:1.1;margin:0 0 24px}}
svg{{width:560px;flex:none}}p{{margin:0;color:var(--mute)}}</style><div><h1>Can a scout's judgement be checked like a bet?</h1>
<p>{results['overall']['claims']:,} forecasts on {results['players']:,} footballers, settled on what happened next.</p></div>{chart(results)}</html>"""

def browser():
    """Path of an installed Chrome, Edge or Chromium, or None."""
    for name in ("chrome", "google-chrome", "chromium", "chromium-browser", "msedge"):
        if found := shutil.which(name):
            return found
    roots = [os.environ.get(k) for k in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA")]
    paths = [pathlib.Path(r, *p) for r in roots if r for p in (("Google", "Chrome", "Application", "chrome.exe"),
                                                             ("Microsoft", "Edge", "Application", "msedge.exe"))]
    paths += [pathlib.Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"),
              pathlib.Path("/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge")]
    return next((str(p) for p in paths if p.exists()), None)

def print_with_browser(document, target, *options):
    """Turn HTML into a PDF or PNG with a headless browser. Returns False, with a message, if it cannot."""
    exe, target = browser(), pathlib.Path(target).resolve()
    if exe is None:
        print(f"skipped {target.name}: no Chrome or Edge found")
        return False
    flag = "--print-to-pdf" if target.suffix == ".pdf" else "--screenshot"
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        source, made = pathlib.Path(tmp, "source.html"), pathlib.Path(tmp, target.name)
        source.write_text(document, encoding="utf-8")
        subprocess.run([exe, "--headless=new", "--disable-gpu", "--no-first-run", f"--user-data-dir={tmp}/profile",
                        *options, f"{flag}={made}", source.as_uri()], capture_output=True, timeout=120)
        if not made.exists():
            print(f"skipped {target.name}: the browser did not produce it")
            return False
        shutil.copyfile(made, target)
    print("wrote", target.name)
    return True

def load_results():
    return json.loads(pathlib.Path("results.json").read_text(encoding="utf-8"))

if __name__ == "__main__":
    results = load_results()
    pathlib.Path("report.html").write_text(render(results), encoding="utf-8", newline="\n")
    print("wrote report.html")
    print_with_browser(social(results), "social.png", "--window-size=1200,627", "--hide-scrollbars")
