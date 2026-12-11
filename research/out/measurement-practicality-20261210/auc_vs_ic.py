"""What hit_AUC does a given rank IC imply? (measurement practicality audit, 2026-12-10)

Gaussian score/return per date, 1,500 names x 200 dates, label = excess return above the per-date
median (factor_edge.py's hit_AUC definition), AUC pooled across dates as factor_edge.py does.
Output on 2026-12-10: IC 0.03 -> 0.512, 0.05 -> 0.524, 0.08 -> 0.540, 0.10 -> 0.546,
0.15 -> 0.571, 0.20 -> 0.596. So hit_AUC >= 0.55 needs a rank IC of about 0.11-0.12.

Live counterpart (read-only):
  SELECT count(*), count(*) FILTER (WHERE abs(rank_ic)>=0.03),
         count(*) FILTER (WHERE hit_auc>=0.55)
  FROM factor_edge_history WHERE eff_dates>=20 AND symbols>=50;
  -> 338 powered readings, 56 clear the IC half, 17 clear AUC; all 17 are stock_futures_oi_history.basis at h=1.
"""
import numpy as np
from sklearn.metrics import roc_auc_score

rng = np.random.default_rng(0)
for ic in (0.03, 0.05, 0.08, 0.10, 0.15, 0.20):
    r = 2 * np.sin(np.pi * ic / 6)  # Spearman -> Pearson for a Gaussian copula
    s = rng.standard_normal((200, 1500))
    e = r * s + np.sqrt(1 - r * r) * rng.standard_normal((200, 1500))
    y = (e > np.median(e, axis=1, keepdims=True)).ravel()
    print(f"IC {ic:.2f}  AUC {roc_auc_score(y, s.ravel()):.4f}")
