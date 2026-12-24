#!/bin/bash
# SessionStart hook — make CLAUDE.md's "Definition of done" actually runnable.
#
# The four checks that gate a task here (`npx tsc --noEmit`, `npx vitest run`,
# `python -m pytest src/server/__tests__/ src/server/tests/`, `npm run schema:drift`)
# all need dependencies that a FRESH REMOTE CONTAINER DOES NOT HAVE. Measured
# 2026-08-13 on a running Claude-Code-on-the-web session for this repo: no
# node_modules, no backend-python/venv, no pytest/pandas/numpy. Every cloud session
# was therefore structurally incapable of running any of them — which, given that
# `recurring-bugs.md`'s single most-repeated failure is claiming "done" without the
# check having run, is the worst possible environment for this codebase.
#
# Two branches, deliberately doing different things:
#
#   remote (CLAUDE_CODE_REMOTE=true) — INSTALL. Mirrors .github/workflows/ci.yml's
#     python-tests job exactly (backend-python/requirements.txt minus the CUDA torch
#     line, plus CPU torch from PyTorch's own index) so that a green local run means
#     the same thing CI means. Container state is cached after the hook completes,
#     so this is a once-per-container cost, not once-per-session.
#
#   local — CHECK ONLY, never install. A dev box already has its venv, pm2, Postgres
#     on :5433 and Redis. What it can silently lack is the .env wiring, and this
#     repo has a documented bug class for exactly that: a hand-run script without
#     `import 'dotenv/config'` talks to SQLite instead of production Postgres "and
#     will happily print convincing numbers" (recurring-bugs.md, Environment & deploy).
#     So the local branch asserts, reports, and touches nothing.
#
# Never exits non-zero. A hook that bricks the session on a transient network failure
# is worse than the problem it solves. But it also never claims success it did not
# achieve — on failure it prints an explicit DO-NOT-TRUST banner, because a silent
# skip path stamped as success is this repo's most-recurring bug class (5 instances
# in one file), and a dependency installer is not exempt from its own rule.

set -uo pipefail

cd "${CLAUDE_PROJECT_DIR:-$(dirname "$0")/../..}" || exit 0

MARKER_DIR=".claude/.session-start"
mkdir -p "$MARKER_DIR" 2>/dev/null || true

say() { printf '%s\n' "$*"; }

# ─── local: assert, don't install ─────────────────────────────────────────────
if [ "${CLAUDE_CODE_REMOTE:-}" != "true" ]; then
  say "[session-start] local environment — checking, not installing."
  problems=0

  # pm2 starts bharat-server and engine-worker from tsx/dist/cli.mjs (ecosystem.config.cjs). A
  # half-wiped node_modules keeps the directory but not the file: on 2026-12-16 both apps crashed
  # at import for ~10 h while pm2 listed them online (AF-20261217-01).
  [ -f node_modules/tsx/dist/cli.mjs ] || { say "  ! node_modules incomplete (no tsx/dist/cli.mjs) — run: npm ci, then pm2 restart bharat-server engine-worker"; problems=$((problems+1)); }

  # Not a verification problem, but the closing line must not read "wired correctly" while it is down.
  app_down=0
  app_port="${PORT:-$(grep -E '^[[:space:]]*PORT[[:space:]]*=' .env 2>/dev/null | head -1 | cut -d= -f2- | tr -d "[:space:]\"'")}"
  app_port="${app_port:-3000}"
  if node -e '
    const req = require("node:http").get({ host: "127.0.0.1", port: Number(process.argv[1]), path: "/api/health", timeout: 3000 },
      res => { res.resume(); process.exit(res.statusCode === 200 ? 0 : 1); });
    req.on("error", () => process.exit(1));
    req.on("timeout", () => { req.destroy(); process.exit(1); });
  ' "$app_port" 2>/dev/null; then
    say "  ✓ bharat-server answers on 127.0.0.1:$app_port/api/health"
  else
    say "  ! bharat-server NOT answering on 127.0.0.1:$app_port/api/health — no scheduled job runs; read logs/pm2-err.log (pm2 'online' is not proof)"
    app_down=1
  fi


  if [ -d backend-python/venv ]; then
    say "  ✓ backend-python/venv present (PYTHON_PATH production uses)"
  else
    say "  ! backend-python/venv missing — the Python engines will run under the wrong interpreter."
    problems=$((problems+1))
  fi

  # USE_POSTGRES steers nothing since the 2026-08-19 SQLite decommission; the only thing a
  # missing .env can do now is fail to connect, so check the URL and the socket instead.
  if [ -f .env ] && grep -qE '^\s*POSTGRES_URL\s*=' .env; then
    say "  ✓ .env sets POSTGRES_URL"
  else
    say "  ! no POSTGRES_URL in .env — hand-run scripts will fall back to db_compat's default credentials."
    problems=$((problems+1))
  fi

  # pg_isready/coreutils are optional; Node bounds the probe on every supported platform.
  pg_port="${POSTGRES_PORT:-$(grep -E '^[[:space:]]*POSTGRES_PORT[[:space:]]*=' .env 2>/dev/null | head -1 | cut -d= -f2- | tr -d "[:space:]\"'")}"
  if [ -z "$pg_port" ]; then
    pg_url="${POSTGRES_URL:-$(grep -E '^[[:space:]]*POSTGRES_URL[[:space:]]*=' .env 2>/dev/null | head -1 | cut -d= -f2-)}"
    if [ -n "$pg_url" ]; then
      pg_port="$(printf '%s' "$pg_url" | node -e '
        try {
          const input = require("node:fs").readFileSync(0, "utf8").trim().replace(/^["\x27]|["\x27]$/g, "");
          const url = new URL(input);
          if (!["postgres:", "postgresql:"].includes(url.protocol)) process.exit(1);
          process.stdout.write(url.port || "5432");
        } catch { process.exit(1); }
      ' 2>/dev/null)" || pg_port="invalid-config"
    fi
  fi
  pg_port="${pg_port:-$(node -p "process.platform === 'darwin' ? '5432' : '5433'")}"
  if node -e '
    const socket = require("node:net").createConnection({ host: "127.0.0.1", port: Number(process.argv[1]) });
    socket.setTimeout(3000);
    socket.on("connect", () => { socket.destroy(); process.exit(0); });
    socket.on("error", () => { socket.destroy(); process.exit(1); });
    socket.on("timeout", () => { socket.destroy(); process.exit(1); });
  ' "$pg_port" 2>/dev/null; then
    say "  ✓ Postgres reachable on 127.0.0.1:$pg_port — read-only queries: backend-python/venv/Scripts/python.exe scripts/sql.py \"<SQL>\""
  else
    say "  ! Postgres NOT reachable on 127.0.0.1:$pg_port — start it: docker compose up -d timescaledb (Windows) / brew services start postgresql@18 (macOS)"
    problems=$((problems+1))
  fi

  # ── token-reduction surfaces (print-only): memory + knowledge-graph freshness ─────────
  # A session that re-derives repo state from scratch burns its context budget on
  # re-discovery. Point at the memory journal and the graphify graph BEFORE any tool
  # call; report graph staleness, never auto-update here (`graphify update .` stays an
  # explicit post-change step). Everything below must be unable to fail the session.
  if [ -f .agents/memory/MEMORY.md ] && [ -f .agents/memory/session_journal.md ]; then
    say "  ✓ memory: read .agents/memory/MEMORY.md (index) + tail of session_journal.md before researching anything"
  else
    say "  ! memory index/journal missing (.agents/memory/) — sessions will re-discover state from scratch"
  fi
  if [ -f graphify-out/graph.json ]; then
    graph_commit="$(grep -m1 'Built from commit' graphify-out/GRAPH_REPORT.md 2>/dev/null | grep -oE '[0-9a-f]{8,40}' || true)"
    head_commit="$(git rev-parse HEAD 2>/dev/null || true)"
    if [ -n "$graph_commit" ] && [ -n "$head_commit" ] && [ "${head_commit:0:8}" != "${graph_commit:0:8}" ]; then
      say "  ! graphify graph built from ${graph_commit:0:8}, HEAD is ${head_commit:0:8} — stale; run \`graphify update .\` after changes (queries still fine for stable areas)"
    else
      say "  ✓ graphify graph fresh${graph_commit:+ (${graph_commit:0:8})} — query/explain/path before reading source files (PreToolUse hooks will remind you)"
    fi
  else
    say "  ! no graphify-out/graph.json — the query-first rule has nothing to orient against"
  fi

  if [ "$problems" -gt 0 ]; then
    say "[session-start] $problems issue(s) above. Verification commands may not measure what you think."
  elif [ "$app_down" -eq 1 ]; then
    say "[session-start] tooling is wired, but bharat-server is DOWN: production jobs are not running."
  else
    say "[session-start] local environment looks wired correctly."
  fi
  exit 0
fi

# ─── remote: install ──────────────────────────────────────────────────────────
say "[session-start] remote container — installing dependencies so the Definition of done can run."

node_ok=0
py_ok=0

# Node ------------------------------------------------------------------------
# `npm install`, not `npm ci`: the container image is cached after this hook
# completes, and install reuses that cache where ci would wipe node_modules first.
if [ -d node_modules ] && [ -f "$MARKER_DIR/npm.ok" ] \
   && [ "$MARKER_DIR/npm.ok" -nt package-lock.json ]; then
  say "  ✓ node_modules present and newer than package-lock.json — skipping npm install"
  node_ok=1
else
  say "  … npm install"
  if npm install --no-audit --no-fund >/dev/null 2>&1; then
    touch "$MARKER_DIR/npm.ok"; node_ok=1
    say "  ✓ npm install complete"
  else
    say "  ✗ npm install FAILED"
  fi
fi

# Python ----------------------------------------------------------------------
# Pinned backend-python/requirements.txt is the file CI installs, so a green run
# here means what a green CI run means. The root requirements.txt is unpinned and
# is NOT used for this reason.
REQ="backend-python/requirements.txt"
req_hash="$( (sha256sum "$REQ" 2>/dev/null || shasum -a 256 "$REQ" 2>/dev/null) | cut -c1-16)"

if [ -f "$MARKER_DIR/py-$req_hash.ok" ]; then
  say "  ✓ python deps already installed for this requirements hash — skipping"
  py_ok=1
else
  # uv resolves and installs this dependency set far faster than pip; fall back
  # cleanly if it is unavailable rather than making it a hard requirement.
  PIP_INSTALL="python3 -m pip install --quiet"
  if python3 -m pip install --quiet uv >/dev/null 2>&1 && python3 -m uv --version >/dev/null 2>&1; then
    PIP_INSTALL="python3 -m uv pip install --system --quiet"
    say "  … using uv"
  fi

  # Prefer the CPU torch wheel so a GPU-less container doesn't carry several GB of
  # unusable nvidia-* libraries.
  #
  # ORDER MATTERS: installing the requirements file before CPU torch does NOT
  # produce a CPU build. `transformers` and `sentence-transformers` both depend
  # on torch, so the requirements install would already resolve the default
  # (CUDA) build, and a CPU install that followed would find the requirement
  # satisfied and do nothing. Measured 2026-08-13 with `uv pip install
  # --dry-run`: the CPU index resolves 0 nvidia/cuda packages,
  # `sentence-transformers==5.5.1` off the default index resolves 18.
  # Installing CPU torch FIRST is what makes it the build everything else
  # resolves against — same fix, and same reasoning, as ci.yml's
  # python-tests job.
  #
  # But treat the CPU index as OPTIONAL, not required. Some sandboxes reach PyPI
  # (pypi.org and files.pythonhosted.org are on the agent proxy's noProxy list)
  # while download.pytorch.org is a policy denial — measured here as a 403 on
  # CONNECT. Making CPU torch a hard prerequisite would turn a disk optimisation
  # into a total install failure in exactly that environment.
  tmp_req="$(mktemp)"
  grep -v '^torch' "$REQ" > "$tmp_req"

  $PIP_INSTALL torch --index-url https://download.pytorch.org/whl/cpu >/dev/null 2>&1 || true

  # Report what is actually installed, not what the command above intended. That
  # step exits 0 in two very different situations — it really fetched the CPU
  # wheel, or torch was already present (from a previous run, or as a transitive
  # dependency) so the requirement was satisfied without the index being touched
  # at all. Trusting its exit code prints "CPU build" over a CUDA install. A step
  # that reports success without checking what it produced is the failure mode
  # recurring-bugs.md records more often than any other; an installer gets no
  # exemption from it.
  torch_ver="$(python3 -c 'import torch; print(torch.__version__)' 2>/dev/null)"
  case "${torch_ver:-none}" in
    none)   say "  … torch not yet present; it will resolve as a dependency below" ;;
    *+cpu)  say "  ✓ torch $torch_ver — CPU build, no CUDA libraries" ;;
    *)      say "  ! torch $torch_ver — CUDA build (CPU index unreachable or torch pre-existing)."
            say "    Functionally fine, but carries ~16 nvidia-* packages this container cannot use." ;;
  esac

  if $PIP_INSTALL -r "$tmp_req" >/dev/null 2>&1; then
    touch "$MARKER_DIR/py-$req_hash.ok"; py_ok=1
    say "  ✓ python deps installed from $REQ (the pinned file CI uses)"
  else
    say "  ✗ python dependency install FAILED"
  fi
  rm -f "$tmp_req"
fi

# Knowledge graph --------------------------------------------------------------
# graphify-out/ is gitignored, so a fresh container has no graph and CLAUDE.md's query-first rule
# has nothing to query. Own venv: its pins must not touch the ones the test suites use.
GRAPHIFY_VENV="$HOME/.graphify-venv"
if [ -f graphify-out/graph.json ]; then
  say "  ✓ graphify graph present"
elif { [ -x "$GRAPHIFY_VENV/bin/python" ] || python3 -m venv "$GRAPHIFY_VENV"; } >/dev/null 2>&1 \
  && "$GRAPHIFY_VENV/bin/python" -m pip install --quiet 'graphifyy[sql]==0.9.133' >/dev/null 2>&1 \
  && "$GRAPHIFY_VENV/bin/python" -m graphify update . >/dev/null 2>&1 && [ -f graphify-out/graph.json ]; then
  printf '%s' "$GRAPHIFY_VENV/bin/python" > graphify-out/.graphify_python
  say "  ✓ graphify graph built: \"\$(cat graphify-out/.graphify_python)\" -m graphify query \"<question>\""
else
  say "  ! graphify graph not built — use grep instead"
fi

# Report ----------------------------------------------------------------------
if [ "$node_ok" = 1 ] && [ "$py_ok" = 1 ]; then
  say ""
  say "[session-start] ready. Definition-of-done commands available:"
  say "    npx tsc --noEmit"
  say "    npx vitest run"
  say "    python -m pytest src/server/__tests__/ src/server/tests/ tests/chatbot/"
  say "    npm run schema:drift          (needs a reachable POSTGRES_URL)"
  say ""
  say "  vitest and the database-backed pytest files also need PGTEST_DB (CLAUDE.md, Definition of done)."
  say ""
  say "  No Postgres/Redis/Ollama runs in this container. Anything needing a live DB —"
  say "  schema:drift, the live_datasource tests, any 'query the result back' verification"
  say "  CLAUDE.md asks for — cannot run here. Say so rather than reporting it as done."
else
  say ""
  say "  ============================================================"
  say "  DEPENDENCY INSTALL INCOMPLETE — node_ok=$node_ok py_ok=$py_ok"
  say "  The Definition-of-done checks CANNOT be run in this session."
  say "  Do not report a task as done, and do not describe any check as"
  say "  passing, on the basis of a suite that never executed."
  say "  ============================================================"
fi

exit 0
