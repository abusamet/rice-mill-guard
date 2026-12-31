# SPDX-License-Identifier: MIT
# Author: Abu Samet Ibna Haque
"""Command-line entry point."""
from __future__ import annotations
import argparse, sys
from datetime import date
from .core import Settings, audit_lots, parse_date, read_csv_text, render_csv, render_json, render_text

def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="rice-mill-guard",
        description="Offline rice-mill lot audit: outturn, mass balance, dues, storage.")
    p.add_argument("lots_csv", help="CSV of paddy lots (see examples/lots.csv)")
    p.add_argument("--format", choices=["text","json","csv"], default="text")
    p.add_argument("--today", help="Audit date YYYY-MM-DD (default: today)")
    p.add_argument("--min-outturn", type=float, default=60.0)
    p.add_argument("--max-broken-share", type=float, default=12.0)
    p.add_argument("--max-moisture", type=float, default=14.0)
    p.add_argument("--stale-days", type=int, default=30)
    p.add_argument("--bran-price", type=float, default=0.0, help="Tk/kg, operator price")
    p.add_argument("--husk-price", type=float, default=0.0, help="Tk/kg, operator price")
    p.add_argument("--broken-price", type=float, default=0.0, help="Tk/kg, operator price")
    p.add_argument("--strict", action="store_true", help="Exit 1 if any lot is flagged")
    a = p.parse_args(argv)
    try:
        text = open(a.lots_csv, encoding="utf-8-sig").read()
    except OSError as e:
        print(f"error: cannot read {a.lots_csv}: {e}", file=sys.stderr); return 2
    today = parse_date(a.today) if a.today else date.today()
    if a.today and today is None:
        print("error: --today must be YYYY-MM-DD", file=sys.stderr); return 2
    settings = Settings(min_outturn_pct=a.min_outturn,
        max_broken_share_pct=a.max_broken_share, max_moisture_pct=a.max_moisture,
        stale_storage_days=a.stale_days, bran_price_tk_kg=a.bran_price,
        husk_price_tk_kg=a.husk_price, broken_price_tk_kg=a.broken_price)
    report = audit_lots(read_csv_text(text), settings, today=today)
    print({"text":render_text,"json":render_json,"csv":render_csv}[a.format](report), end="")
    return 1 if (a.strict and report["summary"]["flagged_lots"]) else 0
