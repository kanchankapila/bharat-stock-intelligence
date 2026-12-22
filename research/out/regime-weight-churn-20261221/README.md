# Label churn caused by regime weight switches (AF-20261103-07), 2026-12-21

Read-only. `recover_weights.py` solves for the confluence and technical weights behind each stored batch; `churn.py` counts how many
served names change Buy / Hold / Sell from one batch to the next. Output: `result.txt`. Batches 2026-11-12 to 2026-12-21.

- The recovered weights fit every batch exactly and match `REGIME_WEIGHTS` after `ml` is dropped: BULL 0.556/0.444, HIGH_VOL 0.333/0.667,
  BEAR 0.664/0.336, SIDEWAYS 0.615/0.385. They changed four times: 12-09, 12-11, 12-14, 12-20.
- On those four transitions 19.8% of served names changed label on average, against 11.1% on the other 25. With the weights held
  constant the four read 11.6%.
- 12-19 to 12-20: 19.3% changed; with constant weights 4.7%. `market_regimes` still said HIGH_VOL. India VIX closed at 13.39 on 12-18 (14.16
  on 12-17), under the 14.0 floor in `_effective_regime_for_weights`, and the ranker log prints the downgrade to SIDEWAYS.

Limits: four switches, chosen after seeing one of them. The relabelling uses the 70/30 lines only (no plan gate or veto) and reproduces
published churn to within about 1 point. "Constant" means the BULL weights, an arbitrary choice. Names are today's core list. This
measures stability. It says nothing about returns, and no weight was changed.
