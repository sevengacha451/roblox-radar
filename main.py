#!/usr/bin/env python3
"""Undervisited Radar: rank the next Roblox breakout.

Reads one snapshot ({"snapshot_date": ..., "games": [...]}) from each *.in file
in the input directory (default /input, overridable with argv[1] or the
MAKEFUN_INPUT_DIR environment variable) and writes {"ranked": [...]} to the
matching *.out file in the output directory (default /output, argv[2] or
MAKEFUN_OUTPUT_DIR).

Method (fitted on the 12 public practice snapshots, nothing else):
  * Week kind: the established games' (visits >= 25,000) total daily visits
    drift from day 0 to day 13. In weeks where nothing broke out that drift
    is ~0.81-0.82, while every week with breakouts is >= 0.93, so below 0.88
    we answer with an empty list.
  * Per eligible game (visits < 25,000): fit a log-linear trend to the last
    7 days of daily visits (only the days since release for young games).
    The fit gives a current daily level L and a daily growth rate r.
    One-day spikes are rejected (max/median of the last 7 days above 6),
    as are fits with R^2 below 0.5 and a collapsing last 3 days.
  * Staying power (favorites share and session length) scales r: games
    people favorite and play longer keep growing; games nobody favorites
    fade. In quiet weeks (platform drift below 1.10) games younger than
    6 days are skipped: a 3-4 day ramp is a flash as often as a launch.
  * Project the next 30 days as: daily visits keep growing at r for 14
    days, then stay flat at that level. Score = projected / (100,000 -
    visits). Rank by score, keep the top 10 with score >= 0.8.

Deterministic: no clock, no randomness, ties broken by game id.
Standard library only. Runs in well under a second per snapshot.
"""

import json
import math
import os
import sys

DRIFT_GATE = 0.88        # below this, established games are shrinking: no breakout
QUIET_DRIFT = 1.10       # below this, demand a longer track record
QUIET_MIN_AGE = 6        # ... at least this many days since release
MIN_SLOPE3 = -0.15       # last-3-days log slope must not collapse
MAX_SPIKE = 6.0          # max / median of last 7 days: above this is a one-day spike
MIN_R2 = 0.5             # log-linear fit must explain the last 7 days
R_MAX = 0.25             # cap on the daily growth rate used for projection
GROW_DAYS = 14           # days of growth before the projection levels off
THRESH = 0.8             # projected / needed must reach this to be picked
MAX_PICKS = 10
TARGET = 100000
ELIGIBLE = 25000


def loglin(days, vals):
    """Least-squares fit of vals ~ a + b*days. Returns (intercept, slope, r2)."""
    n = len(days)
    mx = sum(days) / n
    my = sum(vals) / n
    den = sum((x - mx) ** 2 for x in days)
    if den == 0:
        return my, 0.0, 0.0
    slope = sum((x - mx) * (y - my) for x, y in zip(days, vals)) / den
    inter = my - slope * mx
    ss_tot = sum((y - my) ** 2 for y in vals)
    ss_res = sum((y - (inter + slope * x)) ** 2 for x, y in zip(days, vals))
    r2 = 1.0 - ss_res / ss_tot if ss_tot > 0 else 0.0
    return inter, slope, r2


def platform_drift(games):
    """Day-13 / day-0 total daily visits of the established games."""
    est = [g for g in games if g["visits"] >= ELIGIBLE]
    if not est:
        return 1.0
    d0 = sum(g["daily_visits"][0] for g in est)
    d13 = sum(g["daily_visits"][-1] for g in est)
    return d13 / d0 if d0 > 0 else 1.0


def game_features(g):
    """Log-linear level/slope of the last 7 active days, plus quality signals."""
    dv = g["daily_visits"]
    age = g["days_since_release"]
    n = len(dv)
    start = max(0, n - age) if age < n else 0
    win = dv[start:]
    seg = win[-7:]
    pos = [(i, math.log(v)) for i, v in enumerate(seg) if v > 0]
    if len(pos) >= 3:
        xs = [p[0] for p in pos]
        ys = [p[1] for p in pos]
        inter, slope, r2 = loglin(xs, ys)
        level = math.exp(inter + slope * (len(seg) - 1))
    else:
        slope, r2 = 0.0, 0.0
        level = sum(seg) / len(seg) if seg else 0.0
    seg3 = win[-3:]
    pos3 = [(i, math.log(v)) for i, v in enumerate(seg3) if v > 0]
    slope3 = loglin([p[0] for p in pos3], [p[1] for p in pos3])[1] if len(pos3) >= 3 else 0.0
    s7 = sorted(seg)
    med = s7[len(s7) // 2] if s7 else 0
    spike = (max(seg) / med) if med > 0 else 0.0
    return {
        "slope": slope,
        "slope3": slope3,
        "r2": r2,
        "level": level,
        "spike": spike,
        "need": TARGET - g["visits"],
        "fav": g["favorites"] / g["visits"] if g["visits"] > 0 else 0.0,
        "sess": g["avg_session_min"],
        "age": age,
    }


def score_game(f):
    """Projected 30-day visits / visits still needed to reach 100,000."""
    r = f["slope"]
    # Staying power scales the growth rate: favorites and session length
    # are the noisy signals that a game's growth will last.
    qf = min(max(f["fav"] / 0.06, 0.3), 1.8)
    qs = min(max(f["sess"] / 14.0, 0.3), 1.8)
    r *= (0.5 + 0.5 * qf) * (0.7 + 0.3 * qs)
    r = min(max(r, 0.0), R_MAX)
    # Grow at r for GROW_DAYS, then flat for the rest of the 30 days.
    grow = 0.0
    lvl = 1.0
    for _ in range(GROW_DAYS):
        lvl *= 1.0 + r
        grow += lvl
    peak = lvl
    projected = f["level"] * (grow + (30 - GROW_DAYS) * peak)
    return projected / f["need"] if f["need"] > 0 else 0.0


def rank_snapshot(snap):
    games = snap["games"]
    drift = platform_drift(games)
    if drift < DRIFT_GATE:
        return []
    quiet = drift < QUIET_DRIFT
    cands = []
    for g in games:
        if g["visits"] >= ELIGIBLE:
            continue
        f = game_features(g)
        if f["slope3"] < MIN_SLOPE3:
            continue
        if f["spike"] > MAX_SPIKE:
            continue
        if f["r2"] < MIN_R2:
            continue
        if quiet and f["age"] < QUIET_MIN_AGE:
            continue
        s = score_game(f)
        if s >= THRESH:
            cands.append((s, g["id"]))
    cands.sort(key=lambda c: (-c[0], c[1]))
    return [gid for _, gid in cands[:MAX_PICKS]]


def main(argv):
    in_dir = argv[1] if len(argv) > 1 else os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    out_dir = argv[2] if len(argv) > 2 else os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    for name in sorted(os.listdir(in_dir)):
        if not name.endswith(".in"):
            continue
        with open(os.path.join(in_dir, name), "r", encoding="utf-8") as fh:
            snap = json.load(fh)
        ranked = rank_snapshot(snap)
        out_name = name[:-3] + ".out"
        with open(os.path.join(out_dir, out_name), "w", encoding="utf-8") as fh:
            fh.write(json.dumps({"ranked": ranked}) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
