#!/bin/bash
cd /d/Github/bharat-stock-intelligence
export OPENBLAS_NUM_THREADS=2 OMP_NUM_THREADS=2 PYTHONIOENCODING=utf-8
P=backend-python/venv/Scripts/python.exe; R=research/out/retest-20261202
$P -W ignore $R/r1_intraday_open_study.py > $R/r1_result.txt 2> $R/r1.err; echo "r1 exit $? $(date +%H:%M)" >> $R/chain.log
$P -W ignore $R/r2_oi_all_expiry.py --end 2026-12-01 > $R/r2_result.txt 2> $R/r2.err; echo "r2 exit $? $(date +%H:%M)" >> $R/chain.log
$P -W ignore $R/r3_grade_shadow.py > $R/r3_result.txt 2> $R/r3.err; echo "r3 exit $? $(date +%H:%M)" >> $R/chain.log
$P -W ignore scripts/measure_screener_semantic_repair_episodes.py --manifest research/out/screener-bias-review-20261106-v3.json --report $R/r4_semantic_replay.json --until 2026-12-01 > $R/r4_result.txt 2> $R/r4.err; echo "r4 exit $? $(date +%H:%M)" >> $R/chain.log
echo DONE >> $R/chain.log
