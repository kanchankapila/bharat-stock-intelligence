#!/usr/bin/env bash
# AF-20261203-07 / -13: bharat_alpha data repair + retrain, 2026-12-04 00:30 IST. Git Bash, repo root.
# Safe to run by hand inside the window. Nothing is written if it wakes late.
set -euo pipefail
cd /d/Github/bharat-stock-intelligence
OUT=research/out/af-20261203-07
start=$(date -d "2026-12-04 00:30" +%s); latest=$(date -d "2026-12-04 04:00" +%s)
while [ "$(date +%s)" -lt "$start" ]; do sleep 60; done
if [ "$(date +%s)" -gt "$latest" ]; then echo "ABORT: woke at $(date), after 04:00 - nothing written"; exit 3; fi

U="$(backend-python/venv/Scripts/python.exe -c "import sys; sys.path.insert(0,'src/server'); from db_compat import database_url; print(database_url().replace('postgresql+psycopg2://','postgresql://',1))")"
export BQA_DATABASE_URL="${U%/*}/bharat_alpha"
PGUSER_="$(echo "$U" | sed -E 's#^[a-z]+://([^:@]+).*#\1#')"
step() { echo; echo "=== $(date +%H:%M:%S) $*"; }

step "backup alpha.adjustment"
docker exec bharat_timescaledb pg_dump -U "$PGUSER_" -d bharat_alpha -t alpha.adjustment -Fc > "$OUT/alpha_adjustment_pre_20261204.dump"
head -c 5 "$OUT/alpha_adjustment_pre_20261204.dump" | grep -q PGDMP

cd bharat_alpha
P=.venv/Scripts/python.exe; C=src/bharat_alpha/cli.py
for d in 2022-08-08 2024-03-02 2026-09-15; do step "import-legacy $d"; $P $C import-legacy "$U" "$d" "$d"; done
step "ETF master"; $P $C ingest nse_etf_master
step "import-adjustments (dry run)"; $P $C import-adjustments "$U" --dry-run
step "import-adjustments (write)"; $P $C import-adjustments "$U"
step "verify before training"; $P ../$OUT/overnight_verify.py --after-etf
step "train h5";  $P $C train --horizon 5
step "train h21"; $P $C train --horizon 21
step "session train"; $P $C session train
step "verify after training"; $P ../$OUT/overnight_verify.py --after-etf
cd ..

step "full repo pytest"
export PGTEST_DB=bharat_pgtest
node scripts/test_database_preflight.mjs
backend-python/venv/Scripts/python.exe -m pytest src/server/__tests__/ src/server/tests/ tests/chatbot/ -q -p no:cacheprovider > "$OUT/repo_pytest_20261204.txt" 2>&1 || echo "pytest exit nonzero"
tail -25 "$OUT/repo_pytest_20261204.txt"
step "done"
