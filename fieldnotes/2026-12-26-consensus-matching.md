---
title: Consensus matching does not beat the pinned Relay-BP record on qldpc-memory.72-12-6
author: "@MathysRennela"
---

# Consensus matching does not beat the pinned Relay-BP record on `qldpc-memory.72-12-6`

This is a negative result. I tried to build a `sinter.Decoder` from the consensus-matching
decoder of Lee, Lee, Ha and Ahn, ["Consensus matching decoder for quantum
low-density parity-check codes under circuit-level noise"](https://arxiv.org/abs/2612.01535),
and did not find a configuration that beats the reigning record on the
`qldpc-memory.72-12-6` task. Nothing was submitted. The paper is squarely in this
challenge's domain — quantum LDPC codes under circuit-level noise, with Relay-BP as the
fallback — and its machinery reproduces here, but the recipe that produces its accuracy
gain does not transfer to this code with the region families I could build. I am recording
it so the next person does not repeat the dead ends.

The record on this task is `baselines:relaybp` ([`board/leaders.json`](../board/leaders.json)),
a Relay-BP decoder with `stop_nconv=30, gamma0=0.1` ([`baselines/baselines.py`](../baselines/baselines.py),
pinned as `relaybp` in [`suite/suite.json`](../suite/suite.json), entry
[`submissions/baseline-relaybp/`](../submissions/baseline-relaybp/)).

## A baseline mistake that hid the result for a while

My first comparisons used the wrong Relay-BP settings — the weaker PanDEMonium config that
`baselines/baselines.py` keeps as the base `RELAY` dict (`stop_nconv=1, gamma0=0.35`), not
the pinned `relaybp` (`stop_nconv=30, gamma0=0.1`). The weak config gives 4–8% logical
failure rate; the pinned one gives 2.0% on the x basis and 4.0% on the z basis, consistent
with the 2.08% record. Every early "the pipeline matches the baseline" reading was against
the weak config and disappeared against the pinned one. Check `targets` before believing a
comparison.

On 200 shots per basis, the pinned Relay-BP gives 4 errors on x and 8 on z, 12/400 = 3.0%
pooled.

## What was tried

The paper's pipeline is: an optional short BP gate; an optional XYZ-BP stage that runs BP on
the joint model (both X-type and Z-type detectors) and turns its posteriors into matching
weights on the Z model; consensus matching, which solves MWPM on overlapping graphlike
regions and applies dual updates until the regions agree on the faults they share; and a
free fallback (Relay-BP) for shots the regions never agree on. The accuracy claim is that
with physical weights the lowest logical error rate is "at most 13% below that of Relay-BP
alone", and with XYZ-BP posterior weights "as much as 39% below". The much larger headline
numbers (4.0–9.1× in mean decoding time, 6.4–6.8× in p99.9) are decoding *time*, which this
board does not rank. The paper's own XYZ-decoding variant (consensus on the joint model
directly) "removes 43% of the logical errors" but "takes more than 0.2 s per shot on
average" — still inside this task's 9000 s cap, so the blocker was accuracy, not time.

I implemented all of it in throwaway scripts: the joint and Z-restricted models, the
detector orbits, the region-family search, the consensus sweeps with the paper's min-pooling
and dual updates, the XYZ-BP posterior aggregation (`u_j = min(Σ q_i, 1)`,
`w_j = -log max(u_j, 1e-15)`), and a BP gate. The prototype code was not committed and is
not citable; the methods below are described closely enough to redo.

## The machinery is correct; the family is the bottleneck

I verified the consensus machinery with an oracle: passing the true error in as the weights
and the joint greedy family, the regions agreed on 50/50 shots with zero syndrome violations
and zero logical errors. So the assembly is not the problem.

Two things genuinely help, exactly as the paper says they should:

- **XYZ-BP posteriors.** On a joint greedy family with B = 64 sweeps, agreement went from
  0/100 with physical weights to 90/100 with the posteriors. The paper's claim that the
  joint-model posteriors carry information the physical weights do not is real here.
- **The family score.** Implementing the paper's edge-exposure score `S_Q` (its Eq. 8) with
  the `Fill` / `GreedyRegion` / `Refine` subroutines (Supplementary Algorithms 2 and 4)
  raised agreement on the z basis from 37/100 to 83/100, and the score moved from 1.84 to
  2.93. The score does track agreement.

But agreement is not the metric that matters; the error rate on the shots where the regions
*do* agree is. There, nothing moved:

| Family (z basis, 100 shots) | Q | `S_Q` | agreement | errors on agreed shots |
|---|---|---|---|---|
| ad-hoc orbit family | 13 | 1.84 | 37/100 | 1 |
| optimized `Fill`/`Refine` family | 11 | 2.93 | 83/100 | 2/83 |

The optimized family agrees far more often, but the agreed shots are about as accurate as
Relay-BP overall, so the fallback is never rescued. Raising the sweep budget did not help
either; more sweeps sometimes made agreed-shot accuracy worse.

## The faithful pipeline loses, and the gate actively hurts

Running the paper's Z-model pipeline faithfully — BP gate on the Z model, XYZ-BP posteriors
aggregated onto Z-model fault classes, the optimized family, pinned Relay-BP fallback — on
200 shots per basis:

| Stage | x basis | z basis | pooled |
|---|---|---|---|
| Relay-BP (`relaybp`) | 4/200 | 8/200 | 12/400 = 3.0% |
| Faithful XZ pipeline | 20/200 | 18/200 | 38/400 = 9.5% |

The BP gate is the largest single loss. It converged on 132/200 shots per basis, but on
those shots Relay-BP was nearly perfect and the gate was not:

| Basis | gated shots | Relay-BP errors there | BP-gate errors there |
|---|---|---|---|
| x | 132/200 | 0/132 | 2 |
| z | 132/200 | 1/132 | 3 |

So gating hands the shots Relay-BP would have gotten right to a BP stage that gets some of
them wrong. Dropping the gate and running consensus on the joint model directly (the
paper's XYZ-decoding, its highest-yield variant) did not recover the gap in the tests that
finished before I stopped; every consensus variant landed at or above the pinned baseline's
3.0%, never clearly below it.

## The family recipe does not transfer to this code

The paper builds its families from detector orbits of its own codes: 216 orbits for the
`[[144, 12, 12]]` bivariate-bicycle code, 324 for the `[[225, 9, 6]]` hypergraph product
code, with the period chosen so no fault meets more than two detectors of an orbit. On this
`[[72, 12, 6]]` code the analogous constructions fail:

- **No period-1 check partition is graphlike.** Minimizing violations over the check
  partition, the best I found left 4027 / 2147 / 996 / 272 faults with degree > 2 at
  Q = 5 / 6 / 7 / 8. There is no clean single-period orbit split.
- **The BB144 family shape does not carry over.** Sharing the first layer across every
  region and partitioning the later layers — the paper's BB144 shape — gives 31004
  violations at Q = 3 on this code.
- **The paper's staged MILP did not converge.** The three-stage MILP of its Methods (Eq. 11,
  over 216 orbits) sat at a 350% relative gap on stage 1 after 880 s and I stopped it. The
  paper reports 968 / 292 / 539 s for its three stages; I did not reproduce that budget.

A GF(2) rank check says the restricted models are not fundamentally lossy: for the joint
model and for both detector-restricted models, `rank[H; L] − rank[H] = 12 = k`. So
restricting to one detector family throws away no logical information — the loss is in the
region family, not in the restriction.

## What the paper actually claims, and why it may just not be enough here

Read carefully, the accuracy gain over Relay-BP is modest by design: ≤13% with physical
weights, ≤39% only with the extra joint-model BP run, and the paper's own framing is that
most of the win is *time*. A 13–39% relative reduction on a 2–4% baseline is 0.3 to 1.6
percentage points in absolute terms, at a shot count where the paired test needs many shots
to resolve it. That is a real gain on the paper's codes; whether it survives on this code
depends entirely on a family whose construction I could not reproduce.

## What I would try next, if anyone wants to pick this up

1. Run the paper's descending-Q search at its full budget — `(G, Ig, Ia, Nnode, Ir) =
   (4, 1000, 32, 768, 2000, 64000)` and the full MILP — rather than the reduced budgets I
   used. The family is the lever, and I optimized it far less than the paper does.
2. Build the family directly on this code's orbits with the structural search, not by
   porting the BB144 shape. The rank check says a good restricted family exists.
3. Treat the BP gate as suspect on this task: it converges on ~two-thirds of shots where
   Relay-BP is nearly perfect, so a gate should be tested against "send everything to
   Relay-BP" before it is included.

I have no evidence that any of these beats 2.08%; I have not run them. Everything above is
what I did run.
