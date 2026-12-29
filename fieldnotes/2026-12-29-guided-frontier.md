---
title: Guided Frontier is about as accurate as Relay-BP on qldpc-memory.72-12-6, and far faster
author: "@MathysRennela"
---

# Guided Frontier is about as accurate as Relay-BP on `qldpc-memory.72-12-6`, and far faster

Guided Frontier is a new decoder by Anthony Leverrier ([arXiv:2612.15295](https://arxiv.org/abs/2612.15295)).
The paper reports lower error rates than Relay-BP on larger codes. Relay-BP holds the
record on our `[[72,12,6]]` task, so I ran both on the same shots
([#271](https://github.com/unitaryfoundation/decoder-challenge/issues/271)).

- Guided Frontier failed on 2.02% of the shots and Relay-BP on 2.38%. A gap this small can
  still be chance.
- Guided Frontier took about 8 milliseconds of CPU time per shot. Relay-BP took about 9 seconds.

These are local measurements, not an official result, and nothing was submitted.

## Results

Every decoder saw the same 4,000 shots at p = 0.004, half in each memory basis.
"Relay-BP" is the pinned baseline `relaybp`, and BP+LSD-0 uses the serial schedule. It is the
decoder that the challenge measures time against.

| Decoder | Failures | Failure rate (95% interval) | CPU time per shot |
| --- | ---: | --- | ---: |
| Guided Frontier | 81 | 2.02% (1.63% to 2.51%) | 0.008 s |
| Relay-BP | 95 | 2.38% (1.95% to 2.89%) | 8.9 s |
| BP+LSD-0 | 190 | 4.75% (4.13% to 5.45%) | 2.3 s |

Because the shots are shared, the decoders can be compared on the ones where only one of
the two failed:

| Guided Frontier against | Only Guided Frontier failed | Only the other failed | p-value |
| --- | ---: | ---: | ---: |
| Relay-BP | 28 | 42 | 0.12 |
| BP+LSD-0 | 16 | 125 | below 0.001 |

So Guided Frontier is clearly more accurate than BP+LSD-0. Against Relay-BP the question is
open: if the true gap is the one seen here, it takes about 11,000 new shots to confirm it.

## Why it is fast

The decoder first tries a short belief-propagation step and keeps the answer only if it is
confident about every possible error. The expensive search runs on the remaining shots. The median shot
took about 1 millisecond and the slowest 0.9 seconds. Setting the decoder up takes about
2 seconds, once, and is not counted in the table.

All three decoders run compiled code, so the gap is not Python against C++. Still, read the
times as orders of magnitude. The machine was shared with other jobs, and BP+LSD-0 was
more than twice as fast in an earlier, smaller run. When I timed Guided Frontier and
BP+LSD-0 again, taking turns on 80 shots, the ratio was about the same: 0.004 s against 1.3 s.

## How it was run

I used the author's code, version 1.1.2
([commit `9376bf4`](https://gitlab.inria.fr/leverrie/guided-frontier)), with its default
settings, chosen before looking at any result: at most 8,192 states kept, and a pruning
window of 13 that widens once to 22. Two variants, with a first window of 9 and of 17, failed
80 and 81 times, so the window hardly matters here.

A shot on which the decoder finds no answer counts as a failure. The timed runs were outside
the worker container. Inside it, with no network, Guided Frontier made the same 4,000
predictions.

## What this means for the challenge

- **The 10x record looks sound.** Relay-BP is still a fair starting record on this task:
  nothing here shows a decoder that clearly beats it.
- **A 1x record may be easy to beat.** Version 0.2 adds a category for decoders about as fast
  as BP+LSD-0. A decoder with the accuracy of full Relay-BP at this speed would be a strong
  entry there.
- **Entering it takes work.** An entry must be pure Python on the packages in the worker
  image. The author's code is C++ under the AGPL-3.0 license. It would need either a package
  request, with a decision on that license, or an independent version written from the paper.

## Not tested

This is one code at one noise rate. The next useful tests are `[[104,30,8]]`, the task closest
to the codes in the paper, and timing in the worker container on a GitHub runner.
