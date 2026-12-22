#!/usr/bin/env bash
# Scheduled 2026-12-18 16:10 IST (owner approved 2026-12-17). Runs once: skips if run.log exists.
cd /d/Github/bharat-stock-intelligence/research/out/niftytrader-timing-close-20261218 || exit 1
[ -f run.log ] && exit 0
PY=../../../backend-python/venv/Scripts/python.exe
echo "extract start $(date '+%F %T')" > run.log
$PY study.py extract >> run.log 2>&1 && { echo "extract done $(date '+%T')" >> run.log; $PY study.py analyse > result.txt 2>> run.log; }
echo "exit $? $(date '+%F %T')" >> run.log
