import forecaster

ROWS = [{"metric": "Shots /90", "h1": 91.2, "prob": 0.7, "h2": 3.0, "hit": False}]

def test_prompt_has_no_second_half_data():
    prompt = forecaster.build_prompt("FW", 900, ROWS)
    assert "h2" not in prompt and "hit" not in prompt

def test_fake_model_roundtrip():
    assert forecaster.forecast(forecaster.fake_model, "FW", 900, ROWS) == ({"Shots /90": 0.7}, False)

def test_bad_answers_fall_back_to_baseline():
    for bad in ("nope", "{}", '{"Shots /90": 2}', "[1]", "3"):
        assert forecaster.forecast(lambda _: bad, "FW", 900, ROWS) == ({"Shots /90": 0.7}, True)
