---
title: Small test runs on two larger qLDPC codes, [[144,12,12]] and [[150,30,8]]
author: "@MathysRennela"
---

# Small test runs on two larger qLDPC codes, `[[144,12,12]]` and `[[150,30,8]]`

Two larger codes are proposed for a later version of the challenge: the well-known Gross code,
`[[144,12,12]]` ([#284](https://github.com/unitaryfoundation/decoder-challenge/issues/284)), and
`[[150,30,8]]`, which stores 30 logical qubits
([#286](https://github.com/unitaryfoundation/decoder-challenge/issues/286)). The open question for both is
whether decoding is quick enough to collect useful statistics.

- **The Gross code is slow with the circuit we have.** It is not ruled out, but it needs a timing on a GitHub runner.
- **`[[150,30,8]]` is fast enough, but neither noise rate tested is right.** One gives too few
  failures and the other far too many. Something in between, about p = 0.0025, is worth testing.

These are small local runs, not official results. Times come from a shared laptop. BP+LSD-0 runs about
three times faster on the GitHub runners.

## `[[144,12,12]]`, the Gross code

40 shots at each noise rate, meant to measure time rather than accuracy:

| p | Decoder | Failures | Time per shot |
| ---: | --- | ---: | ---: |
| 0.003 | BP+LSD-0 | 5 of 40 | 26 s |
| 0.003 | Relay-BP, fast (`relay_nconv1`) | 28 of 40 | 194 s |
| 0.004 | BP+LSD-0 | 31 of 40 | 48 s |
| 0.004 | Relay-BP, fast (`relay_nconv1`) | 40 of 40 | 218 s |

- The code was set aside after a single shot that took 58 seconds. That shot was typical for p = 0.004.
  At 0.003 decoding takes about half as long.
- p = 0.004 is too noisy: BP+LSD-0 fails on most shots.
- Fast Relay-BP is not fast here. It is slower than BP+LSD-0 and fails more often, so it cannot
  replace it as the reference for time.

On a GitHub runner I would expect 8 to 9 seconds per shot at p = 0.003. That is an estimate, and an official
job would then have room for only a few hundred shots per basis. Our jobs time the reference
decoder on at least 300 shots first, which would use up most of that. This rule would have to change
for the task to work.

These numbers belong to our circuit, which uses extra flag qubits, 720 qubits in total. The usual
circuit for this code has 288 and may well decode faster. It would be a different task, and I did not test it.

## `[[150,30,8]]`

800 shots at each noise rate:

| p | Decoder | Failures | Failure rate (95% interval) | Relative time |
| ---: | --- | ---: | --- | ---: |
| 0.002 | Relay-BP, fast (`relay_nconv1`) | 9 | 1.1% (0.6% to 2.1%) | 0.38 |
| 0.002 | Relay-BP, faster (`relay_n1_g035_sf`) | 10 | 1.3% (0.7% to 2.3%) | 0.20 |
| 0.002 | BP+LSD-0 | 17 | 2.1% (1.3% to 3.4%) | 1 |
| 0.003 | Relay-BP, faster (`relay_n1_g035_sf`) | 97 | 12.1% (10.0% to 14.6%) | 2.6 |
| 0.003 | Relay-BP, fast (`relay_nconv1`) | 122 | 15.3% (12.9% to 17.9%) | 5.2 |
| 0.003 | BP+LSD-0 | 143 | 17.9% (15.4% to 20.7%) | 1 |

- **At p = 0.002** the decoders are fast, but the differences between them can be chance.
- **At p = 0.003** Relay-BP clearly beats BP+LSD-0, but it is too slow for the 1x time category, which allows
  1.05 times BP+LSD-0's time. The failure rates are also well above the 2% to 5% that suits a ranked task.

The pinned Relay-BP baseline ran on another 200 shots at p = 0.002. It failed twice, against six times for BP+LSD-0,
and took 5.4 times as long. That fits the 10x category, but is too few failures to compare them.

BP+LSD-0 needs about 4 seconds per shot here, about twice as long as on `[[72,12,6]]`. The issue assumed
they would be equal, so an official run would decode about half as many shots as planned there.

## What I would do next

1. Time the Gross code on a GitHub runner, with BP+LSD-0 at p = 0.003 only.
2. Test `[[150,30,8]]` at p = 0.0025, and include a slower decoder for the 10x category.
