# Six-month lock-in end

Rules: `docs/audits/2026-12-31-six-month-lockin-preregistration.md`. Result: `docs/audits/2026-12-31-six-month-lockin.md`.

`events.py` lists the companies and reads the locked share from their public filings; `study.py` runs the test. `events-output.txt`: counts. `placebo.txt`: random stocks, then a planted fall.
`output.txt`: the one real run.
