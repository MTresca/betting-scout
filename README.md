# The Betting Scout

**[Read the report](https://mtresca.github.io/betting-scout/report.html)** · [Slides (PDF)](https://mtresca.github.io/betting-scout/carousel.pdf)

**Can a scout's judgement be checked like a bet?** "He will be one of the best passers in his role" is an
opinion. "There is a 60% chance" is a forecast that can be scored. This project turns 3 million raw match
events into 8,508 probability forecasts for 1,418 footballers, using the first half of the 2017/18 season,
then settles each one on the second half.

![Forecast probability against observed frequency](social.png)

| Method | Brier score (lower is better) | Gain of this method, 95% interval |
|---|---|---|
| **This method** | **0.120** | |
| Top players stay on top | 0.128 | [0.007, 0.010] |
| Average frequency | 0.168 | [0.041, 0.057] |

It is also well calibrated: when it said about 64%, it happened 63% of the time.

**Contents:** [pipeline](#pipeline) · [problem](#1-the-prediction-problem) · [features](#2-from-events-to-features) ·
[forecaster](#3-the-forecaster) · [evaluation](#4-evaluation) · [error analysis](#5-error-analysis) ·
[LLM interface](#6-llm-interface-designed-not-tested) · [engineering](#7-engineering-choices) · [limits](#8-limits) · [run](#run)

## Pipeline

```text
download.py    pinned open data
     |
beta.py        raw events -> percentiles by role and half
     |
evaluate.py    forecasts, scores, intervals
     |
results.json --+-- page.py        report.html, social.png
               +-- carousel.py    carousel.pdf
               +-- forecaster.py  LLM prompt demo
```

`results.json` is the only thing the presentation layer reads, so the report and the carousel cannot
disagree. Tests also compare this README with it.

## 1. The prediction problem

- **Input:** 1,826 matches and 3,071,395 events from the top divisions of England, France, Germany, Italy and Spain.
- **Split:** by time. Matches before 1 January 2018 build the forecast; later ones settle it.
- **Unit:** one (player, metric) pair. The target is binary: is the player at or above the 75th percentile of his
  role for that metric in the second half?
- **Pool:** every defender (566), midfielder (547) and forward (305) with at least 450 first-half minutes, times six
  metrics. Goalkeepers are excluded.
- **Dropouts count as failures.** A player without a second-half ranking (under 450 minutes, or no longer in the five
  leagues) is a "no". Removing him would select on the future. As a result the positive rate is 21%, not 25%.

## 2. From events to features

| Metric | Definition from the raw events |
|---|---|
| Shots /90 | `Shot` events per 90 minutes (shots from free kicks are a separate event type, not counted) |
| Key passes /90 | events with tag 302 |
| Passes /90 | `Pass` events |
| Interceptions /90 | events with tag 1401 |
| Pass accuracy | `Pass` events with tag 1801 (accurate) / all `Pass` events |
| Duels won | `Duel` events with tag 703 (won) / all `Duel` events |

- **Minutes** are rebuilt from line-ups and substitutions, on a 90-minute match.
- **Ratios** need at least 15 attempts in the half to be ranked.
- **Normalisation:** each value becomes a mid-rank percentile within its role and half, i.e. the share of players
  strictly below plus half of the ties. This makes metrics comparable and handles the many tied zeros.

## 3. The forecaster

A nearest-neighbour frequency estimate, chosen because every number can be explained by listing the players behind it.
For player *i* in league *L*, with first-half percentile *x<sub>i</sub>* in a given role and metric:

```math
\hat p_i = \frac{1}{|N_i|}\sum_{j \in N_i} y_j, \qquad N_i = \lbrace\, j : |x_j - x_i| \le 10,\ \text{league}(j) \ne L \,\rbrace
```

where *y<sub>j</sub>* is 1 if player *j* finished in the top quarter. Neighbours share the role and the metric.
Each forecast rests on 20 to 170 of them (median 84); with none, it would fall back to the base rate.

**Two alternatives to beat,** fitted on the same four leagues:
- **Average frequency:** the positive rate for that role and metric.
- **Top players stay on top:** two rates, one for players already in the top quarter and one for the rest. This is the
  demanding one, because it already captures most of the persistence in performance.

## 4. Evaluation

- **Leave-one-league-out.** The outcomes of a player's own league never enter his forecast. That excludes his own
  outcome and those of his teammates and domestic opponents, which are the most correlated with his. A test changes a
  league's outcomes and checks that its forecasts do not move.
- **Brier score,** the mean of (forecast − outcome)². It is a proper scoring rule: reporting your true
  probability is the best strategy, so it cannot be gamed by sounding confident.
- **Calibration:** forecasts are grouped in ten equal-width bins and compared with observed frequencies.
- **Cluster bootstrap.** The 8,508 forecasts are not independent: each player has six, and teammates share a style of
  play. Intervals therefore resample the 98 clubs (2,000 times, fixed seed) and use the paired difference between the
  two methods. Resampling single forecasts would ignore that dependence.

## 5. Error analysis

**Is the 10-point window a lucky choice?** It was fixed before this check and not tuned. The result is stable from 5 to 20:

| Window (± points) | Brier score |
|---|---|
| 2.5 | 0.1242 |
| 5 | 0.1209 |
| **10** | **0.1198** |
| 15 | 0.1196 |
| 20 | 0.1207 |
| 30 | 0.1250 |

This is the usual bias-variance trade-off: narrow windows are noisy, wide ones mix different players.

**Where is it wrong?** Forecast and observed frequency by first-half rank:

| First-half rank | Forecasts | Average forecast | Observed |
|---|---|---|---|
| 0–25 | 2,191 | 2.8% | 2.8% |
| 25–50 | 2,058 | 6.8% | 6.4% |
| 50–75 | 2,129 | 21.2% | 20.8% |
| 75–85 | 851 | 42.1% | 42.3% |
| 85–95 | 859 | 58.1% | 58.9% |
| 95–100 | 420 | 65.9% | 72.9% |

The method is well calibrated up to rank 95, then **too cautious with the very best**. The cause is a boundary effect:
at rank 99 there is almost nobody above, so almost all neighbours are weaker. A local regression would correct it.

**Raw frequencies can say 0%.** That happened 798 times, and 9 of those forecasts were wrong (Kai Havertz's pass accuracy is
one). Smoothing, for example a Beta prior centred on the base rate, would avoid such absolute claims.

Both fixes are left out on purpose: these errors were found on the same data used for scoring, so a correction would
need another season to be tested fairly.

## 6. LLM interface (designed, not tested)

`forecaster.py` prepares the same task for a language model. **No model was run and no result is claimed**: a stand-in
echoes the baseline so that the plumbing can be tested for free. It contains:
- **An anonymous prompt:** role, minutes and percentiles only. A model may remember what famous players did in 2018, so
  names, clubs, leagues and any second-half data are left out.
- **An output contract:** JSON with exactly the requested metrics and values between 0 and 1.
- **Retry and fallback:** a rejected answer is sent back with the reason, up to two retries, then the baseline is used
  and flagged.

## 7. Engineering choices

- **Standard library only** at runtime. The full evaluation, parsing about 900 MB of JSON included, took about 20 seconds
  on a laptop.
- **Reproducible:** the data mirror is pinned to a commit and the bootstrap is seeded.
- **Wording follows the numbers:** "beats", "loses to" or "is not clearly different from" is chosen from the interval,
  so the report cannot claim a win the data does not support.
- **Tests** cover leakage, scoring on hand-computed cases, model output validation, and consistent numbers everywhere.
- **Charts** are hand-written SVG, so the report is one file with no JavaScript.

## 8. Limits

- **One season.** Forecasts are tested across leagues, not across years.
- **Shared ranking.** Percentiles pool all five leagues, so the held-out league still affects the scale, though never
  through its outcomes in the neighbour counts.
- **Simple context.** Age, injuries, transfers, opponents and tactical role are ignored.
- **Approximate minutes:** stoppage time and red cards are ignored.
- **The ten players in the report** were picked by hand as illustrations; they do not drive the result.
- "Bet" means a forecast that can be checked. This is not betting advice.

## Run

```bash
python download.py    # open data into ./data (about 1 GB unpacked, not committed)
python evaluate.py    # scores every player, writes results.json
python page.py        # writes report.html and social.png
python carousel.py    # writes carousel.html and carousel.pdf
python forecaster.py  # shows the LLM prompt with the stand-in
pytest                # optional, the only dependency
```

Python 3.10+. The picture and the PDF need Chrome or Edge. `results.json` is included, so everything after
`evaluate.py` works without the download.

## Data and attribution

Pappalardo, L. et al. *A public data set of spatio-temporal match events in soccer competitions.*
Scientific Data 6, 236 (2019). Data by Wyscout, licensed CC BY 4.0, fetched from the
[koenvo mirror](https://github.com/koenvo/wyscout-soccer-match-event-dataset) (not verified as identical
to the original figshare files). Aggregated by this code.
