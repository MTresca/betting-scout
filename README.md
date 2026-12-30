# The Betting Scout

**Can a scout's judgement be checked like a bet?** "He will be one of the best passers in his role" is an
opinion. "There is a 60% chance" is a forecast that can be scored. This project makes that forecast for
1,418 footballers using the first half of the 2017/18 season, then settles it on the second half.

![Forecast probability against observed frequency](social.png)

## Result
Across 8,508 forecasts, when the method said about 64% it happened 63% of the time.

| Method | Average error (Brier score, lower is better) |
|---|---|
| **This method** | **0.120** |
| Top players stay on top | 0.128 |
| Average frequency | 0.168 |

Both improvements hold when whole clubs are resampled (95% intervals of the difference: 0.007 to 0.010
and 0.041 to 0.057). The full story is in `report.html`; `carousel.pdf` is the short version.

## How it works
- **Question:** will the player be in the top quarter of his role for a metric from January to May 2018?
  Six metrics, and every defender, midfielder and forward with at least 450 minutes before January.
- **Forecast:** the share of players with the same role and a similar first-half rank who made it, taken
  **only from the other four leagues**.
- **Alternatives:** the average frequency, and a rule where players already on top tend to stay there.
  Both are also estimated on the other four leagues.

## What it does not prove
- It covers one season: whether the method carries over between years is untested.
- Players who hardly played, or left the five leagues, after January count as "no".
- Ranks compare all five leagues together, and minutes are approximate.
- The ten players in the report were picked by hand as illustrations; they do not drive the result.
- **No language model was tested.** `forecaster.py` holds the prompt, output checks and fallback for one
  and runs with a stand-in, so the project costs nothing.
- "Bet" means a forecast that can be checked. This is not betting advice.

## Run
```bash
python download.py    # open data into ./data (about 1 GB unpacked, not committed)
python evaluate.py    # scores every player, writes results.json
python page.py        # writes report.html and social.png
python carousel.py    # writes carousel.html and carousel.pdf
python forecaster.py  # shows the language model prompt with the stand-in
pytest                # optional
```
Python 3.10+, standard library only (pytest for the tests). The picture and the PDF need Chrome or Edge.
`results.json` is included, so every step after `evaluate.py` works without the download.

## Data and attribution
Pappalardo, L. et al. *A public data set of spatio-temporal match events in soccer competitions.*
Scientific Data 6, 236 (2019). Data by Wyscout, licensed CC BY 4.0, fetched from the
[koenvo mirror](https://github.com/koenvo/wyscout-soccer-match-event-dataset) (not verified as identical
to the original figshare files). Aggregated by this code.
