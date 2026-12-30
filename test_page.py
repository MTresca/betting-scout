import copy, pathlib

import carousel, page

RESULTS = page.load_results()

def test_page_carousel_and_readme_show_the_same_numbers():
    readme = pathlib.Path("README.md").read_text(encoding="utf-8")
    s, b = RESULTS["overall"], page.example_bin(RESULTS)
    wanted = [f"{s['claims']:,}", f"{RESULTS['players']:,}", f"{b['forecast']:.0%}", f"{b['observed']:.0%}",
              f"{s['brier']:.3f}", f"{s['base']['brier']:.3f}", f"{s['persist']['brier']:.3f}"]
    for document in (page.render(RESULTS), carousel.render(RESULTS), readme):
        assert [w for w in wanted if w not in document] == []

def test_losing_is_reported_as_losing():
    lost = copy.deepcopy(RESULTS)
    lost["overall"]["base"] = {"brier": lost["overall"]["brier"] / 1.5, "gain": [-0.05, -0.03]}
    for document in (page.render(lost), carousel.render(lost)):
        assert "<b>loses to</b> “average frequency”: 50% more" in document
    lost["overall"]["base"]["gain"] = [-0.01, 0.01]
    assert "is not clearly different from" in page.render(lost)

def test_carousel_has_seven_slides_and_a_miss():
    slides = carousel.slides(RESULTS)
    assert len(slides) == 7 and "✗" in slides[5]

def test_names_are_escaped():
    odd = copy.deepcopy(RESULTS)
    next(iter(odd["examples"].values()))[0]["name"] = "<b>O'Neil</b>"
    assert "<b>O'Neil" not in page.render(odd)

def test_without_a_browser_nothing_breaks(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(page, "browser", lambda: None)
    assert page.print_with_browser("<p>", tmp_path / "x.pdf") is False
    assert "no Chrome or Edge found" in capsys.readouterr().out

def test_readme_technical_tables_match_the_results():
    readme = pathlib.Path("README.md").read_text(encoding="utf-8")
    for width, score in RESULTS["by_width"].items():
        assert f"| {width} | {score:.4f} |" in readme.replace("**", "")
    for b in RESULTS["by_rank"]:
        assert f"| {b['from']}–{b['to']} | {b['claims']:,} | {b['forecast']:.1%} | {b['observed']:.1%} |" in readme
    for alt in ("base", "persist"):
        low, high = RESULTS["overall"][alt]["gain"]
        assert f"[{low:.3f}, {high:.3f}]" in readme
