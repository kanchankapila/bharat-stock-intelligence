# Peer Sympathy and Echo on our own prices: results (AF-20270102-08)

Rules: `2027-01-02-peer-sympathy-echo-preregistration.md`, committed first (bebf6c8c). Run once on 2 January 2027. Output: `research/out/swingedge-ideas-20270102/output.txt`.

## Verdict under the rules

| Test | Less 20 similar shares, before costs | To 2018 / from 2019 | p (Holm needs) | Similar shares do as well | Less the average share, after 0.50% | Verdict |
|---|---|---|---|---|---|---|
| **P2** Peer Sympathy, 2 sessions | +0.048% (t 2.09) | +0.034% / +0.053% | 0.047 (0.017) | 6.2% of draws | -0.41% (t -20.7) | **FAIL, not proven** |
| **P5** Peer Sympathy, 5 sessions | +0.045% (t 1.29) | +0.036% / +0.048% | 0.240 | 16.5% | -0.40% (t -12.9) | **FAIL, not proven** |
| **E5** Echo, 5 sessions | +0.070% (t 1.21) | +0.107% / +0.036% | 0.227 | 24.1% | -0.47% (t -10.7) | **FAIL, not proven** |

Peer Sympathy: 174,213 signals on 2,353 days, 2011-10 to 2026-11, 88,978 of them with 20 fairly matched shares. Echo: 32,170 signals on 738 separate five-session windows, 23,466 matched.

**In plain words:** a share that lags after another share in its sector jumps does not go on to catch up by an amount anyone could trade. If there is a pull it is about 5 paise on Rs 100, and a round
trip costs about 50 paise. A share whose last ten days look like an earlier stretch of its own past does not repeat what followed then.

## What the reference lines add (they carry no verdict)

- **Peer Sympathy** reads +0.046% (t 2.98) after one session and adds almost nothing afterwards. It is the strongest line on the page and still a tenth of the cost. Without a sector label, using a correlation of 0.50
  instead, it is +0.009% (t 0.44).
- **Echo's pattern matching adds nothing.** Eight random stretches of the share's own past do as well as the eight closest ones (+0.078% against +0.070% at five sessions). Its rank correlation with what followed is 0.007.
- Shares trading Rs 50 crore a day or more: +0.08% and +0.11% over the average such share for Peer Sympathy, +0.08% for Echo at five sessions, before costs.

## Limits

- The thresholds are ours. SwingEdge does not publish its own, so this tests the ideas and not its two lists.
- About half the Peer Sympathy signals had no 20 fairly similar shares and count only in the cost line. Sector labels are today's, and cover 68% of liquid share-days in 2011 and 99% in 2025.
- The sample would detect 0.06% (P2), 0.08% (P5) and 0.14% (E5) half the time. A smaller effect cannot be ruled out; one large enough to pay the cost can.

Do not rerun with other thresholds. No score, label or stored data changed. The Signals page's sympathy claims are removed separately (PR 355).
