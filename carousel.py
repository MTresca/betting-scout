"""Seven portrait slides for LinkedIn: results.json -> carousel.html and carousel.pdf."""
import html, pathlib

import evaluate, page

PICKS = (("L. Messi", "Passes /90"), ("K. Mbappé", "Passes /90"), ("K. Havertz", "Pass accuracy"))
CSS = page.COLORS + """
@page{size:1080px 1350px;margin:0}*{box-sizing:border-box}body{margin:0;-webkit-print-color-adjust:exact;print-color-adjust:exact}
.slide{width:1080px;height:1350px;padding:90px 84px;background:var(--card);color:var(--ink);font:43px/1.4 system-ui,sans-serif;
display:flex;flex-direction:column;justify-content:center;gap:36px;position:relative;break-after:page;overflow:hidden}
.slide:last-child{break-after:auto}h1{font-size:104px;line-height:1.06;margin:0}h2{font-size:66px;line-height:1.12;margin:0}
p{margin:0}.mute{color:var(--mute)}.n{position:absolute;right:84px;bottom:56px;font-size:28px;color:var(--mute)}
.big{font-size:150px;font-weight:650;line-height:1}.row{border-top:2px solid var(--line);padding-top:26px}svg{display:block;width:100%}svg text{font-size:20px}
ul{margin:0;padding-left:44px}li{margin-bottom:16px}
"""

def pick(results, name, metric):
    row = next(r for people in results["examples"].values() for p in people if p["name"] == name
               for r in p["rows"] if r["metric"] == metric)
    return (f"<div class=row><b>{html.escape(name)}</b>, {metric.replace(' /90', ' per 90 minutes').lower()}<br>"
            f"Forecast <b>{row['prob']:.0%}</b> → {'✓ it happened' if row['hit'] else '✗ it did not happen'}</div>")

def slides(results):
    s, b = results["overall"], page.example_bin(results)
    lines = "".join(f"<p>It <b>{page.verdict(s, a)}</b> “{name.lower()}”: {abs(page.less_error(s, a)):.0%} "
                    f"{'less' if page.less_error(s, a) >= 0 else 'more'} error.</p>" for a, name in evaluate.ALTERNATIVES.items())
    return [
        "<h1>Can a scout's judgement be checked like a bet?</h1>"
        "<p class=mute>I turned football opinions into forecasts, then checked every one.</p>",
        "<h2>An opinion can't be wrong.<br>A forecast can.</h2>"
        "<p>“He'll be one of the best passers in his role” is an opinion.</p><p>“There is a 60% chance” can be scored.</p>"
        "<p class=row><b>Forecast</b> with August to December 2017.<br><b>Check</b> with January to May 2018.</p>",
        f"<h2>Not ten famous names. Everyone who played enough.</h2><div><div class=big>{results['players']:,}</div>players</div>"
        f"<div><div class=big>{s['claims']:,}</div>forecasts</div>"
        f"<p class=mute>{results['leagues']} leagues, {results['clubs']} clubs, six metrics. Open data.</p>",
        f"<h2>Does it beat simpler ideas?</h2>{page.bars(s)}<p class=mute>Average error (Brier score). Lower is better.</p>{lines}",
        f"<h2>When it says {b['forecast']:.0%}, it happens {b['observed']:.0%} of the time</h2>{page.chart(results)}",
        "<h2>Single players still surprise</h2><p class=mute>Will he be in the top quarter of his role?</p>"
        + "".join(pick(results, *p) for p in PICKS) + "<p>Good odds are not certainties, and that is the point.</p>",
        "<h2>What I built, and what it doesn't prove</h2><ul><li>Raw match events to forecasts, in plain Python</li>"
        "<li>Each league forecast only from the other four</li><li>Uncertainty measured by club</li></ul>"
        "<ul class=mute><li>One season only: other years are untested</li><li>No language model was tested</li>"
        "<li>Not betting advice</li></ul><p class=row><b>Code and full report: link in the post.</b></p>"
        "<p class=mute style='font-size:26px'>Data: Pappalardo et al., Scientific Data 6, 236 (2019), Wyscout, CC BY 4.0. Aggregated.</p>"]

def render(results):
    pages = slides(results)
    body = "".join(f"<section class='slide {'dark' if i == 1 else 'light'}'>{s}<span class=n>{i} / {len(pages)}</span></section>"
                   for i, s in enumerate(pages, 1))
    return f"<!doctype html><html lang=en><meta charset=utf-8><title>The Betting Scout</title><style>{CSS}</style>{body}</html>"

if __name__ == "__main__":
    document = render(page.load_results())
    pathlib.Path("carousel.html").write_text(document, encoding="utf-8", newline="\n")
    print("wrote carousel.html")
    page.print_with_browser(document, "carousel.pdf", "--no-pdf-header-footer")
