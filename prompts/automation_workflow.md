# Automation workflow — weekly mill audit

1. Export the week's lots to `lots.csv` (columns in `examples/lots.csv`).
2. Run: `python -m rice_mill_guard lots.csv --today <YYYY-MM-DD> --strict`
   (add `--bran-price/--husk-price/--broken-price` with your own rates).
3. If exit code is 1, review flagged lots: drying queue first, then stale
   undelivered rice, then overdue milling charges.
4. Approve the EN/BN drafts before sending any of them.
5. Archive the JSON report (`--format json`) with the week's date so
   outturn and dues can be compared week to week.
