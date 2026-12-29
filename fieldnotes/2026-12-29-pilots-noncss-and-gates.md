---
title: Small test runs on a non-CSS code and a transversal CNOT
author: "@MathysRennela"
---

# Small test runs on a non-CSS code and a transversal CNOT

Every ranked task stores a CSS code, whose checks are purely X-type or purely Z-type. Two tasks that
are only reported today go beyond that: a non-CSS code
([#280](https://github.com/unitaryfoundation/decoder-challenge/issues/280)) and a logical gate between
two surface codes ([#281](https://github.com/unitaryfoundation/decoder-challenge/issues/281)). Both are
proposed as ranked tasks, so I checked how well they separate the baselines.

- **The non-CSS code looks ready for the 1x time category.** For 10x it needs slightly more noise.
- **The transversal CNOT is not ready.** Nothing I tried both beats the reference decoder and is
  fast enough.

These are small local runs, not official results. Times are relative to serial BP+LSD-0, measured on
a shared laptop, so they are only a guide. In v0.2 a decoder must stay within 1.05 at 1x and within 10 at 10x.

## Chamon's `[[108,12,6]]` code

Memory experiment at p = 0.003, 400 shots. The three Relay-BP rows are the same method, from the longest search
to the shortest:

| Decoder | Failures | Failure rate (95% interval) | Relative time |
| --- | ---: | --- | ---: |
| Relay-BP, pinned baseline (`relaybp`) | 4 | 1.0% (0.4% to 2.5%) | 4.8 |
| Relay-BP, fast (`relay_nconv1`) | 11 | 2.8% (1.5% to 4.9%) | 0.25 |
| Relay-BP, faster (`relay_n1_g035_sf`) | 14 | 3.5% (2.1% to 5.8%) | 0.12 |
| BP+LSD-0 | 25 | 6.3% (4.3% to 9.1%) | 1 |

All three Relay-BP settings beat BP+LSD-0 on the same shots.

- **At 1x**, `relay_nconv1` is a natural first record. It is fast, and it fails often enough that
  an improvement of about 7% should be detectable.
- **At 10x**, the pinned baseline fails so rarely that only an improvement of about 30% would be. A test at
  p = 0.0035 would show whether a little more noise fixes that.

Both percentages rest on the shot budgets estimated in the issue, which have not been measured.
One shot took 56 seconds, so the slowest shots also need a look in the worker container.

## Transversal CNOT between two surface codes

A CNOT applied qubit by qubit between two distance-5 surface codes (`transversal-cnot.50-2-5`), p = 0.003,
800 shots:

| Decoder | Failures | Failure rate (95% interval) | Relative time |
| --- | ---: | --- | ---: |
| Relay-BP, pinned baseline (`relaybp`) | 84 | 10.5% (8.6% to 12.8%) | 19 |
| BP+LSD-0 | 102 | 12.8% (10.6% to 15.2%) | 1 |
| Relay-BP, fast (`relay_nconv1`) | 110 | 13.8% (11.5% to 16.3%) | 1.6 |
| PyMatching | 174 | 21.8% (19.0% to 24.7%) | 0.0005 |

- The most accurate decoder is far over the 10x limit, so it would not finish an official run.
- Fast Relay-BP finishes, but it is no better than BP+LSD-0 (p = 0.40).
- PyMatching is fast and much less accurate. The gate creates errors that trigger more than two
  detectors, and PyMatching ignores those.

The first record would therefore be the reference decoder itself. The task is still promising: it is
quick to run and fails often, so small improvements would show.

Matching decoders made for transversal gates were not tested. The repository has none, and PyMatching's
correlated mode cannot read this task's error model.

## What I would do next

1. Time the non-CSS task in the worker container on a GitHub runner, and test it at p = 0.0035.
2. Look for a Relay-BP setting on the CNOT task that stays under 10x and beats BP+LSD-0.
3. Decide which track each task belongs to. These runs do not settle that.
