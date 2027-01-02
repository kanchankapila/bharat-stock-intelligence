# What a share does when its futures are banned or close to it: nothing you can use over a week (AF-20270101-07)

1 January 2027. Rules, written and pushed first (commit 897d7114): `2027-01-01-position-limit-preregistration.md`. Run once: `research/out/position-limit-20270101/output.txt`.

**Verdict: all three tests FAIL.** A futures ban is no reason to buy a share or to avoid it when it is held for a week. Nothing in the app changes.

## Result
Return from the next open to the open five sessions later, less the average futures stock, before costs. October 2010 to December 2026.

| Test | Events | Against the average futures stock | t | 95% range | Against 5 similar stocks | Before 2019 / from 2019 | Verdict |
|---|---|---|---|---|---|---|---|
| T1 a ban starts | 1,071 in 181 months | -0.01% | -0.05 | -0.52% to +0.49% | +0.03% | +0.05% / -0.06% | **FAIL** |
| T2 a ban ends | 1,775 in 187 months | -0.03% | -0.16 | -0.42% to +0.35% | +0.01% | +0.03% / -0.08% | **FAIL** |
| T3 nearest the limit, not banned | 13,274 in 193 months | -0.17% | -2.10 | -0.32% to -0.01% | -0.18% | -0.25% / -0.09% | **FAIL** |

- **T1 and T2 are zero, not just unproven.** The range leaves room for about half a percent either way, which is the cost of one trade.
- **T3 leans down but fails the rules:** with three tests counted its p is 0.11, only 53% of the years are negative, and 0.17% is below the 0.30% set beforehand as worth a warning.
- The 8 crashes kept by hand make no difference: without them T1 is -0.03%, T2 -0.03% and T3 -0.16%.

## Seen in the reference lines (not a verdict)
These lines were printed for context and cannot pass.

- **The first day after a ban starts is weak: -0.72% (t -5.5), and it is gone by the fifth day** (-0.40% after three sessions, -0.01% after five).
- **The first day after a ban ends is firm: +0.38% (t 3.4), and it is gone by the third.** That is less than the 0.50% a round trip costs.
- Ten and twenty sessions show nothing. Stocks trading Rs 50 crore a day or more give the same answer as the rest.

My reading, as judgement: forced closing seems to push the price for a day and the push is then given back. The t of -5.5 is too large to put down to the number of lines printed. It still earns nothing on its own: a cash share cannot be
sold short overnight, and a ban stops new futures positions. The one use left is to wait a day before buying a share that was banned the evening before. That is a new idea, chosen after seeing this data, on about six shares a month. It would
need its own rules and dates not used here, and it is **not started**.

## What it means
1. Keep the ban list as a fact about futures trading. Do not add it to a score, a label or a "do not buy" rule.
2. Position limits no longer need testing for shares held for a week. They were item 4 of the untested data in `docs/data-source-options.md`.

## Limits
- About 200 stocks have futures, so this says nothing about the others.
- From October 2025 the exchange counts positions in a new way. Only 25 bans have started since; too few to judge that period alone.
- 22 sessions have no usable file at the exchange (damaged, wrong or absent); the day before is used for two sessions at most. The prices end on 24 December 2026.

## To run it again
`fetch.py <folder> <limits.csv>` downloads the daily files, then `study.py <shares.pkl> <limits.csv>` makes the random-stock run and adds the real one with `--real <commit>`. `shares.pkl` is the price table of the 31 December 20-session study, built from NSE's daily
files; neither table is in the repository.
