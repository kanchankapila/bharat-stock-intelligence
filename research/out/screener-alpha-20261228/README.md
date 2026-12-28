# Screener alpha term: result (AF-20261213-05), 2026-12-28

**LOW-DATA. Nothing is wired in.** Four score dates, 2026-07-09 to 2026-09-23; the pre-registration asks for 20.

| Arm | Mean change in rank correlation against `live` | Better on | t |
|---|---|---|---|
| `rows` (the approved proposal) | +0.0000 | 1 of 4 | 1.00 |
| `signed` | +0.0222 | 3 of 4 | 1.76 |

- `rows` changes nothing in the point-in-time score, because almost every graded appearance now carries a Nifty value (1,500 of 1,567 stored scores have an alpha).
- The live score's own rank correlation is 0.175, -0.084, -0.075 and -0.070: no sign that it picks better screeners.
- Today's formula gives a bearish screener `-stock - nifty`. The Nifty part should take the sign too. That is an error in the
  definition whatever the replay says, but fixing it moves live scores, so it waits for the evidence.

Rerun: `python research/out/screener-alpha-20261228/replay.py` (read-only). 20 dates need about 400 sessions of appearances.
