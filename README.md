<p align="center"><img src="assets/banner.svg" alt="Rice Mill Guard banner" width="100%"></p>

# Rice Mill Guard

**Paddy in, rice out — every kilo and taka accounted for.**

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![CI](https://github.com/abusamet/rice-mill-guard/actions/workflows/ci.yml/badge.svg)](https://github.com/abusamet/rice-mill-guard/actions/workflows/ci.yml)
![Version](https://img.shields.io/badge/version-0.1.0-blue.svg)
![Python](https://img.shields.io/badge/python-3.9%2B-blue.svg)
![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)

## Why This Exists

A rice mill turns one farmer's paddy into head rice, broken rice, bran and
husk — and every one of those streams can quietly leak. Outturn drops a few
points, broken share climbs, wet paddy goes straight to the huller, milled
rice sits in the godown for months, and the milling charge stays half-paid
in a khata nobody totals. Studies of Bangladesh mills report whole-rice
recovery in the low-to-mid 60% range varying by mill type and machinery, so
a few points of unexplained loss on every lot is real money for farmer and
miller alike.

Rice Mill Guard audits the lot register you already keep. Export it to CSV,
run one offline command, and get explainable flags, exact kg/taka figures,
per-owner totals and ready-to-review English/Bangla message drafts. No
account, no internet, no dependencies — Python standard library only.

## Key Features

- **Outturn & broken share** — rice/paddy % and broken/(rice+broken) %
  against *your own* targets (`--min-outturn`, `--max-broken-share`).
- **Mass balance** — rice + broken + bran + husk vs paddy in; gaps beyond
  tolerance and impossible outputs are flagged.
- **Moisture & drying** — lots above your moisture target are flagged
  `NEEDS_DRYING` before milling, with dry-weight shrink estimate.
- **Milling-charge dues** — charge = paddy kg × your per-kg rate, minus
  advance and payments; overdue dues and overpaid refunds surfaced.
- **Storage age** — milled-but-undelivered rice older than your limit
  (`--stale-days`) with a collect-your-rice draft.
- **By-product value** — bran/husk/broken valued at *your* prices
  (`--bran-price`, `--husk-price`, `--broken-price`), plus a flag when
  by-products are kept by the mill so the arrangement stays explicit.
- **Register hygiene** — duplicate lot IDs, missing owner/phone, unknown
  status, milled-before-received, delivered-more-than-milled.
- **Bangla-friendly** — Bangla digits parse correctly; phones are masked in
  every report; drafts in English and Bangla.
- **Reports** — text, JSON or CSV; `--strict` exits 1 when any lot is
  flagged, for scripts and weekly routines.

## Architecture

<p align="center"><img src="assets/architecture.svg" alt="Architecture flow" width="100%"></p>

`lots.csv` → audit engine (`rice_mill_guard/core.py`, pure stdlib) → 15
explainable flags per lot → text/JSON/CSV report + EN/BN drafts. The CLI
(`rice_mill_guard/cli.py`) is a thin wrapper; import `audit_lots` to embed
the engine in your own tooling or agent.

## Quick Start

```bash
git clone https://github.com/abusamet/rice-mill-guard.git
cd rice-mill-guard
python -m rice_mill_guard examples/lots.csv --today 2026-12-31
```

Output (fictional sample data):

```text
Rice Mill Guard — lot audit
Lots: 4  Flagged: 3  Paddy: 9,500 kg  Rice: 4,880 kg
Charge due: Tk 14,500  Refund due: Tk 2,000  Undelivered rice: 1,900 kg

L-101  Demo Farmer One  delivered  paddy 2,000kg rice 1,320kg outturn 66.0% due Tk 0
L-102  Demo Farmer Two  received  paddy 1,500kg rice 0kg outturn - due Tk 4,500  FLAGS: NEEDS_DRYING
L-103  Demo Trader Three  milled  paddy 5,000kg rice 2,900kg outturn 58.0% due Tk 10,000  FLAGS: LOW_OUTTURN, HIGH_BROKEN_SHARE, CHARGE_DUE_OVERDUE, STALE_UNDELIVERED_RICE, BYPRODUCTS_KEPT_BY_MILL
L-104  Demo Farmer Four  milled  paddy 1,000kg rice 660kg outturn 66.0% due Tk -2,000  FLAGS: OVERPAID_REFUND_DUE
```

More options:

```bash
python -m rice_mill_guard lots.csv --format json --strict
python -m rice_mill_guard lots.csv --min-outturn 62 --max-moisture 14 --stale-days 21
python -m rice_mill_guard lots.csv --bran-price 20 --husk-price 5 --broken-price 30
python -m pytest -q   # 20 tests
```

CSV columns are documented by `examples/lots.csv`: `lot_id, owner, phone,
variety, paddy_kg, moisture_pct, received_date, milled_date, status,
rice_kg, broken_kg, bran_kg, husk_kg, delivered_rice_kg,
milling_charge_per_kg_tk, advance_tk, paid_tk, byproducts_kept_by_mill`.
Statuses: `received, drying, milling, milled, delivered, cancelled`.

## Agentic Prompts & Automation

- [`prompts/system_agent.md`](prompts/system_agent.md) — system prompt for
  an AI assistant that explains flags and drafts messages from the JSON
  report without inventing standards or prices.
- [`prompts/automation_workflow.md`](prompts/automation_workflow.md) — a
  weekly audit routine: export, run with `--strict`, act on flags, approve
  drafts before sending, archive the JSON.

## Honest Limitations

- Thresholds (outturn, broken share, moisture, storage days) are operator
  settings with sensible defaults, not official standards — set them for
  your mill type, variety and season.
- The charge is computed on paddy weight at your per-kg rate; mills that
  charge per maund or take rice in kind should convert before entry.
- Dry-weight is a water-loss shrink estimate only; it does not model
  handling loss or quality change.
- Flags are investigation prompts, not proof of wrongdoing. Check moisture,
  variety, scale calibration and weighing records first.
- This is an audit tool, not accounting software and not a substitute for
  your mill's books or any regulatory reporting.

## Roadmap

- Per-variety outturn baselines learned from your own history
- Maund/bag unit conversion helpers
- Season summary comparing Aman/Boro lots
- Optional storage-charge calculation at an operator rate

## Contributing

Issues and PRs welcome — see [CONTRIBUTING.md](CONTRIBUTING.md). Keep it
offline, stdlib-only, tested, and use fictional sample data only.

## License

MIT — see [LICENSE](LICENSE). Copyright (c) 2026 Abu Samet Ibna Haque.
