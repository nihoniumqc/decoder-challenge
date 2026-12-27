"""What the early stop of a claim costs and saves (evaluator/early_stop.py; RULES.md, "Early stop").

    uv run python freeze/early_stop_sim.py

Seeded, and one to two minutes long. Failures are rare, so the shots of one seed on which only the leader fails (wins), only
the entry fails (losses) or both do are Poisson counts. F is the number of failures expected of the leader on one
seed. r is the discordance ratio, (wins + losses) / F. The known rate comes from one more run of F expected failures,
as a baseline's own official run gives it. A record must meet the three conditions of RULES.md and the per-basis one.

It prints:

1. for a decoder exactly as good as the leader, the chance of a false record: per try, per author with three
   attempts and no early stop, and per author who claims with the early stop until no attempt is left, which is
   after six claims at most. Then the last figure for decoders 5% and 10% worse;
2. for a better decoder, how much chance of a record the early stop costs. Then the same against a record that
   itself won by a small margin: its own winning run, the known rate, was lucky on average;
3. for a worse decoder, how often its claim is stopped, and what that saves at the times of the official v0.1 runs.

It is for information. No verdict reads it.
"""

import json
import pathlib
import sys

import numpy as np
from scipy.stats import binom, poisson

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "evaluator"))
import early_stop  # noqa: E402

SEED = 20261227
FAILURES = (146, 305, 1053)  # the expected F of [[56,6,7]], [[48,4,7]] and [[49,1,7]] in RULES.md, "Shot budgets"
DISCORDANCE = (0.3, 1.0, 1.8)
FAMILY = 7  # ranked names of the 10x category in v0.2: a single claimed task is tested at 0.01 / 7
MARGIN = early_stop.MARGIN[0] / early_stop.MARGIN[1]


def wins_needed(upto, alpha):
    """For each number of losses, the fewest wins at which the exact paired test (stats.mcnemar_one_sided) rejects."""
    out, w = [], 0
    for losses in range(upto + 1):
        while binom.sf(w - 1, w + losses, 0.5) > alpha:
            w += 1
        out.append(w)
    return np.array(out)


def seed_counts(rng, n, F, r, reduction):
    """(wins, losses, both) of n seeds, per basis: arrays of shape (2, n)."""
    wins, losses = F * (r + reduction) / 2, F * (r - reduction) / 2
    return [rng.poisson(m / 2, (2, n)) for m in (wins, losses, F - wins)]


def records(rng, n, F, r, reduction, alpha):
    """n claims: the entry's seed-A failures in each, whether each becomes a record if nothing stops it, and the
    failures of those records on seeds A and B together."""
    # Seed A first, pooled over the bases. The rest is drawn only for the few claims that pass it.
    lw, ll = F * (r + reduction) / 2, F * (r - reduction) / 2
    w, l_, b = (rng.poisson(m, n) for m in (lw, ll, F - lw))
    need = wins_needed(int(l_.max()), alpha)
    ok = np.flatnonzero((w >= need[l_]) & (w - l_ >= 0.05 * (w + b)))
    split = [np.stack([x, y[ok] - x]) for y in (w, l_, b) for x in [rng.binomial(y[ok], 0.5)]]
    wb, lb, bb = seed_counts(rng, len(ok), F, r, reduction)
    tl = lb.sum(0)
    passes = wb.sum(0) >= wins_needed(int(tl.max(initial=0)), 0.05)[tl]
    W, L, B = split[0] + wb, split[1] + lb, split[2] + bb
    passes &= (W - L).sum(0) >= 0.05 * (W + B).sum(0)
    passes &= ((L - W) <= 0.05 * (W + B)).all(0)
    won = np.zeros(n, bool)
    won[ok[passes]] = True
    return l_ + b, won, (L + B).sum(0)[passes]


def limit(known):
    """The most failures an entry may have and go on, when the leader failed `known` times on as many shots."""
    return np.floor(MARGIN * known + 1e-9)


def per_author(record, stop, full=0, stops=0):
    """The chance of a record for an author who claims until three attempts are used, as early_stop.attempts_used
    counts them. record, stop: the chances of each per claim, for each known rate."""
    if full + max(0, stops - early_stop.FREE_STOPS) >= 3:
        return np.zeros_like(record)
    return (record + stop * per_author(record, stop, full, stops + 1)
            + (1 - record - stop) * per_author(record, stop, full + 1, stops))


def false_records(rng, F, r, alpha, n, reduction=0.0):
    """(per try, per author without the early stop, per author with it, the last when the known rate is two standard
    errors too low, the chance of a stop)."""
    failed, won, _ = records(rng, n, F, r, reduction, alpha)
    of_winners = np.sort(failed[won])
    known = np.arange(int(F - 5 * F ** 0.5), int(F + 5 * F ** 0.5) + 1)
    weight = poisson.pmf(known, F) / poisson.pmf(known, F).sum()
    go_on = poisson.cdf(limit(known), F * (1 - reduction))
    # A claim ends in a record, in a stop or in a full test without a record.
    author = per_author(np.searchsorted(of_winners, limit(known), side="right") / n, 1 - go_on)
    low = np.searchsorted(known, round(F - 2 * F ** 0.5))
    return won.mean(), 1 - (1 - won.mean()) ** 3, (author * weight).sum(), author[low], (weight * (1 - go_on)).sum()


def power(rng, F, r, reduction, alpha, n):
    """(the chance of a record without the early stop, how much of it the early stop costs)."""
    failed, won, _ = records(rng, n, F, r, reduction, alpha)
    lost = won & (failed > limit(rng.poisson(F, n)))
    return won.mean(), lost.mean()


def after_a_win(rng, F, r, reduction, n):
    """(the chance that a decoder this much better than an older leader became the record, by how much its winning run
    then understates its own rate, and the largest loss of a decoder better than it, at a discordance of 0.3)."""
    _, won, pooled = records(rng, n, F, r, reduction, 0.01 / FAMILY)
    known, G, m = pooled / 2, F * (1 - reduction), 300_000
    losses = []
    for d in (0.1, 0.15, 0.2, 0.25):
        failed, wins, _ = records(rng, m, G, 0.3, d, 0.01 / FAMILY)
        losses.append((wins & (failed > limit(rng.choice(known, m)))).mean())
    return won.mean(), 1 - known.mean() / G, max(losses)


def hours(decode):
    """The wall-clock of one decoder over its shards, each with the calibration of its job, in hours."""
    return sum(d["wall_seconds"] + d["cap_calibration"]["wall_seconds"] for d in decode["shards"]) / 3600


def costs():
    """{task: (hours of serial BP+LSD-0, hours of the record)} on 16 shards, from the official v0.1 run of BP+LSD-0."""
    env = json.loads((ROOT / "board" / "results" / "baseline-bplsd0.json").read_text())["envelope"]
    return {t: (hours(e["claimant"]), hours(e["leader"])) for t, e in env["tasks"].items()}


def main():
    rng = np.random.default_rng(SEED)
    print("1. A decoder exactly as good as the leader, tested at 0.01, the loosest level Holm allows")
    print("   F     r    per try    three attempts   with early stop   known rate 2 s.e. low   chance of a stop")
    for F in FAILURES:
        for r in DISCORDANCE:
            one, three, stop, low, chance = false_records(rng, F, r, 0.01, 5_000_000)
            print(f"{F:5d}  {r:.1f}   {one:.1e}    {three:.1e}          {stop:.1e}           {low:.1e}                 {chance:.0%}")
    print(f"   Guaranteed, whatever the known rate: at most {3 + early_stop.FREE_STOPS} claims of 5e-04 each, "
          f"{(3 + early_stop.FREE_STOPS) * 5e-4:.1e}.")
    for x in (0.05, 0.1):
        worst = max(false_records(rng, F, r, 0.01, 2_000_000, -x)[2] for F in FAILURES for r in DISCORDANCE)
        print(f"   For a decoder {x:.0%} worse than the leader, the largest figure with the early stop is {worst:.1e}.")
    print()
    print(f"2. A better decoder, one task claimed at 0.01 / {FAMILY}: the largest loss over all true reductions")
    print("   F     r    loss, in points   at a true reduction of   chance of a record there")
    for F in FAILURES:
        for r in DISCORDANCE:
            rows = [(lost, d, p) for d in np.arange(0.05, min(r, 2.001 - r, 0.6), 0.05)
                    for p, lost in [power(rng, F, r, d, 0.01 / FAMILY, 300_000)]]
            lost, d, p = max(rows)
            print(f"{F:5d}  {r:.1f}   {100 * lost:5.2f}             {d:.0%}                      {p:.0%}")
    print("\n   Against a record that won its place by a true reduction of 10%, its own two seeds being the known rate")
    print("   F     r    chance of that win   its rate understated by   largest loss, in points")
    for F in FAILURES:
        for r in DISCORDANCE[:2]:
            p, low, lost = after_a_win(rng, F, r, 0.1, 1_000_000)
            print(f"{F:5d}  {r:.1f}   {p:4.0%}                 {low:.1%}                      {100 * lost:.2f}")
    print("\n3. How often the claim of a worse decoder is stopped")
    worse = (0.05, 0.1, 0.2, 0.5)
    print("   F    " + "".join(f"{f'{x:.0%} worse':>12}" for x in worse))
    for F in FAILURES:
        n = 200_000
        known = limit(rng.poisson(F, n))
        print(f"{F:5d}   " + "".join(f"{(rng.poisson(F * (1 + x), n) > known).mean():>12.0%}" for x in worse))
    print("\n   The share of a stopped claim's decoding time that is saved, by how long the entry itself takes")
    print(f"   {'task':<24}{'as BP+LSD-0':>14}{'as the record':>16}{'9x BP+LSD-0':>14}")
    for task, (serial, record) in costs().items():
        # An entry's jobs also calibrate, for about the time the record's do. 9x is close to the 10x cap.
        env = json.loads((ROOT / "board" / "results" / "baseline-bplsd0.json").read_text())["envelope"]["tasks"][task]
        cal = sum(d["cap_calibration"]["wall_seconds"] for d in env["claimant"]["shards"]) / 3600
        print(f"   {task:<24}" + "".join(f"{record / (record + e):>{w}.0%}" for e, w in (
            (serial, 14), (record, 16), (cal + 9 * (serial - cal), 14))))


if __name__ == "__main__":
    main()
