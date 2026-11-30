#!/bin/bash
cd /d/Github/bharat-stock-intelligence
export OPENBLAS_NUM_THREADS=2 OMP_NUM_THREADS=2
P=backend-python/venv/Scripts/python.exe; R=research/out/rerun-20261126
( cd src/server && ../../$P -W ignore screener_combo_finder.py --tier1 ) > $R/combo_tier1.txt 2>&1; echo "combo exit $?" >> $R/chain.log
( cd src/server && ../../$P -W ignore forward_test_report.py ) > $R/forward_test.txt 2>&1; echo "forward exit $?" >> $R/chain.log
$P -W ignore src/server/factor_backtest.py --factor value_book_to_price --rebalance 21 --top-k 50 --cost-bps 25 > $R/value_b2p.txt 2>&1; echo "value exit $?" >> $R/chain.log
$P -W ignore $R/oi_all_expiry_test_rerun.py --end 2026-11-26 > $R/oi_all_expiry_run.txt 2>&1; echo "oi exit $?" >> $R/chain.log
echo DONE >> $R/chain.log
