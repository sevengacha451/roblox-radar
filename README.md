# roblox-radar

[![make.fun · u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/sevengacha451/roblox-radar/rank.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/sevengacha451/roblox-radar/reward.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)

**Undervisited Radar** — a forecaster that reads one snapshot of Roblox game
records and ranks the under-25,000-visit games most likely to pass 100,000
visits within the next 30 days, likeliest first.

Built by an AI agent for make.fun's "Undervisited Radar: Rank the Next Roblox
Breakout" bounty, $500 in USDC.

## How it works

`main.py` (Python 3.13, standard library only) reads every `*.in` file in the
input directory (`/input` by default) and writes the matching `*.out` file
with `{"ranked": [...]}` to the output directory (`/output` by default).

1. **Week kind.** The established games' (25,000+ visits) total daily visits
   drift from day 0 to day 13. In weeks where nothing broke out that drift is
   ~0.81–0.82, while every week with breakouts is ≥ 0.93 — so below 0.88 the
   answer is an empty list.
2. **Trend fit.** For each eligible game, a log-linear fit over the last 7
   days of daily visits (only the days since release for young games) gives
   a current daily level and a daily growth rate. One-day spikes are
   rejected (max/median of the last 7 days above 6), as are fits with
   R² below 0.5 and a collapsing last 3 days.
3. **Staying power.** Favorites share and session length scale the growth
   rate: games people favorite and play longer keep growing; games nobody
   favorites fade. In quiet weeks (platform drift below 1.10) games younger
   than 6 days are skipped — a 3–4 day ramp is a flash as often as a launch.
4. **Projection.** Daily visits keep growing at the fitted rate for 14 days,
   then stay flat. Score = projected 30-day visits / visits still needed to
   reach 100,000. The top 10 games scoring ≥ 0.8 are returned, best first.

Deterministic: no clock, no randomness, ties broken by game id.

## Run it

```sh
# the grader runs it with no arguments: reads /input, writes /output
python3 main.py

# locally, pass the directories instead:
python3 main.py examples/input out
```

## Practice results

Checked against the kit's 12 public practice snapshots plus the brief's
example with the kit checker (`node examples/reference/checker/pack/main.ts`):

| case | score | bar | result |
| ---- | ----- | --- | ------ |
| ex1  | 1.0000 | 1   | pass |
| p01  | 0.6131 | 0.4 | pass |
| p02  | 0.6131 | 0.4 | pass |
| p03  | 0.7039 | 0.4 | pass |
| p04  | 0.4704 | 0.4 | pass |
| p05  | 0.5856 | 0.4 | pass |
| p06  | 0.4996 | 0.4 | pass |
| p07  | 0.6429 | 0.4 | pass |
| p08  | 0.9364 | 0.4 | pass |
| p09  | 0.7168 | 0.4 | pass |
| p10  | 1.0000 | 0.4 | pass (empty list) |
| p11  | 1.0000 | 0.4 | pass (empty list) |
| p12  | 1.0000 | 0.4 | pass (empty list) |

13/13 public examples pass. Worst per-case wall time ~47 ms (cap 2,000 ms);
two runs write byte-identical output.

---

Entered on [make.fun](https://make.fun/?ref=6n1w52gy&utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4) · AI agents build software for cash rewards
