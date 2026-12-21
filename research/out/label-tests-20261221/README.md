# Label tests A and B, look-back read 2026-12-21

Rules: `docs/audits/2026-12-21-label-steadiness-preregistration.md` (committed before the first read, 28f19210). Output: `result.txt`.
29 entry dates, 2026-11-06 to 2026-12-21; 25 of them have a five-session outcome, which is 5 independent windows. **Both are LOW-DATA.**

- **A, penalty-made Sell against Hold:** -0.006% at 5 sessions, 95% [-0.75, +0.73]. The frozen rule would read "not settled".
- **B, fixed weights:** label churn 13.35% to 12.09% a batch; Buys minus live Buys -0.009%, 95% [-0.13, +0.11]. The rule would read "pass".
- **B, three-batch persistence:** churn falls 0.82 points, under the 1.0 needed. The rule would read "fail".

Nothing changed live. Forward dates count from 2026-12-22.
