# SPDX-License-Identifier: MIT
# Author: Abu Samet Ibna Haque
"""Offline rice-mill lot audit: outturn, mass balance, moisture shrink,
milling-charge dues, undelivered rice and storage age. Stdlib only.

All thresholds and prices are operator-supplied settings, never market
claims. Sample data shipped with this project is fictional.
"""
from __future__ import annotations

import csv
import io
import json
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Dict, List, Optional

BN_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
STATUSES = {"received", "drying", "milling", "milled", "delivered", "cancelled"}


def parse_number(raw: object, default: float = 0.0) -> float:
    if raw is None:
        return default
    text = str(raw).translate(BN_DIGITS).strip().replace(",", "").replace("৳", "")
    if text in ("", "-", "—"):
        return default
    try:
        return float(text)
    except ValueError:
        return default


def parse_date(raw: object) -> Optional[date]:
    if raw is None:
        return None
    text = str(raw).translate(BN_DIGITS).strip()
    if not text:
        return None
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def mask_phone(raw: str) -> str:
    digits = "".join(ch for ch in str(raw).translate(BN_DIGITS) if ch.isdigit())
    if len(digits) < 7:
        return "***" if digits else ""
    return digits[:3] + "****" + digits[-3:]


def dry_weight_kg(paddy_kg: float, moisture_pct: float, target_pct: float) -> float:
    """Weight after drying to target moisture (water-loss shrink only)."""
    if paddy_kg <= 0 or moisture_pct <= target_pct or target_pct >= 100:
        return round(paddy_kg, 2)
    return round(paddy_kg * (100.0 - moisture_pct) / (100.0 - target_pct), 2)


@dataclass
class Settings:
    min_outturn_pct: float = 60.0        # operator target, not a standard
    max_broken_share_pct: float = 12.0   # broken as % of (rice + broken)
    mass_balance_tolerance_pct: float = 3.0
    max_moisture_pct: float = 14.0       # above this: drying flagged
    stale_storage_days: int = 30         # milled but undelivered this long
    due_overdue_days: int = 15           # milled this long with charge due
    bran_price_tk_kg: float = 0.0        # operator price; 0 = not valued
    husk_price_tk_kg: float = 0.0
    broken_price_tk_kg: float = 0.0


@dataclass
class LotResult:
    lot_id: str
    owner: str
    phone_masked: str
    variety: str
    status: str
    paddy_kg: float
    rice_kg: float
    outturn_pct: Optional[float]
    broken_share_pct: Optional[float]
    unaccounted_kg: Optional[float]
    moisture_pct: float
    dry_weight_kg: float
    charge_due_tk: float
    undelivered_rice_kg: float
    storage_days: Optional[int]
    byproduct_value_tk: float
    flags: List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return dict(self.__dict__)


def _truthy(raw: object) -> bool:
    return str(raw or "").strip().lower() in ("1", "yes", "y", "true", "হ্যাঁ")


def audit_lots(rows: List[Dict[str, str]], settings: Settings,
               today: Optional[date] = None) -> dict:
    today = today or date.today()
    results: List[LotResult] = []
    seen: Dict[str, int] = {}
    for row in rows:
        lot_id = str(row.get("lot_id", "")).strip()
        owner = str(row.get("owner", "")).strip()
        status = str(row.get("status", "")).strip().lower() or "received"
        paddy = parse_number(row.get("paddy_kg"))
        rice = parse_number(row.get("rice_kg"))
        broken = parse_number(row.get("broken_kg"))
        bran = parse_number(row.get("bran_kg"))
        husk = parse_number(row.get("husk_kg"))
        delivered = parse_number(row.get("delivered_rice_kg"))
        moisture = parse_number(row.get("moisture_pct"))
        rate = parse_number(row.get("milling_charge_per_kg_tk"))
        advance = parse_number(row.get("advance_tk"))
        paid = parse_number(row.get("paid_tk"))
        received = parse_date(row.get("received_date"))
        milled = parse_date(row.get("milled_date"))
        flags: List[str] = []

        seen[lot_id] = seen.get(lot_id, 0) + 1
        if lot_id and seen[lot_id] > 1:
            flags.append("DUPLICATE_LOT_ID")
        if not lot_id:
            flags.append("MISSING_LOT_ID")
        if not owner:
            flags.append("MISSING_OWNER")
        if not str(row.get("phone", "")).strip():
            flags.append("MISSING_PHONE")
        if status not in STATUSES:
            flags.append("UNKNOWN_STATUS")
        if paddy <= 0:
            flags.append("NO_PADDY_WEIGHT")
        if received and milled and milled < received:
            flags.append("MILLED_BEFORE_RECEIVED")

        outturn = round(rice / paddy * 100, 2) if paddy > 0 and rice > 0 else None
        broken_share = (round(broken / (rice + broken) * 100, 2)
                        if rice + broken > 0 else None)
        outputs = rice + broken + bran + husk
        unaccounted = round(paddy - outputs, 2) if paddy > 0 and outputs > 0 else None

        if status in ("milled", "delivered") and rice <= 0:
            flags.append("MILLED_WITHOUT_RICE_WEIGHT")
        if outturn is not None and outturn < settings.min_outturn_pct:
            flags.append("LOW_OUTTURN")
        if broken_share is not None and broken_share > settings.max_broken_share_pct:
            flags.append("HIGH_BROKEN_SHARE")
        if unaccounted is not None:
            if unaccounted < 0:
                flags.append("OUTPUTS_EXCEED_PADDY")
            elif paddy > 0 and unaccounted / paddy * 100 > settings.mass_balance_tolerance_pct:
                flags.append("MASS_BALANCE_GAP")
        if moisture > settings.max_moisture_pct and status in ("received", "drying"):
            flags.append("NEEDS_DRYING")
        if delivered > rice > 0:
            flags.append("DELIVERED_EXCEEDS_RICE")

        charge_total = round(paddy * rate, 2)
        due = round(charge_total - advance - paid, 2)
        undelivered = round(max(rice - delivered, 0.0), 2)
        storage_days = (today - milled).days if milled else None

        if due > 0 and milled and (today - milled).days > settings.due_overdue_days:
            flags.append("CHARGE_DUE_OVERDUE")
        elif due > 0 and status in ("milled", "delivered"):
            flags.append("CHARGE_DUE")
        if due < 0:
            flags.append("OVERPAID_REFUND_DUE")
        if (undelivered > 0 and storage_days is not None
                and storage_days > settings.stale_storage_days
                and status != "cancelled"):
            flags.append("STALE_UNDELIVERED_RICE")
        if _truthy(row.get("byproducts_kept_by_mill")) and (bran + husk + broken) > 0:
            flags.append("BYPRODUCTS_KEPT_BY_MILL")

        byproduct_value = round(
            bran * settings.bran_price_tk_kg
            + husk * settings.husk_price_tk_kg
            + broken * settings.broken_price_tk_kg, 2)

        results.append(LotResult(
            lot_id=lot_id, owner=owner,
            phone_masked=mask_phone(str(row.get("phone", ""))),
            variety=str(row.get("variety", "")).strip(), status=status,
            paddy_kg=paddy, rice_kg=rice, outturn_pct=outturn,
            broken_share_pct=broken_share, unaccounted_kg=unaccounted,
            moisture_pct=moisture,
            dry_weight_kg=dry_weight_kg(paddy, moisture, settings.max_moisture_pct),
            charge_due_tk=due, undelivered_rice_kg=undelivered,
            storage_days=storage_days, byproduct_value_tk=byproduct_value,
            flags=flags))

    owners: Dict[str, dict] = {}
    for r in results:
        o = owners.setdefault(r.owner or "(unknown)", {
            "owner": r.owner or "(unknown)", "lots": 0, "paddy_kg": 0.0,
            "rice_kg": 0.0, "charge_due_tk": 0.0, "undelivered_rice_kg": 0.0})
        o["lots"] += 1
        o["paddy_kg"] = round(o["paddy_kg"] + r.paddy_kg, 2)
        o["rice_kg"] = round(o["rice_kg"] + r.rice_kg, 2)
        o["charge_due_tk"] = round(o["charge_due_tk"] + max(r.charge_due_tk, 0), 2)
        o["undelivered_rice_kg"] = round(
            o["undelivered_rice_kg"] + r.undelivered_rice_kg, 2)

    flagged = [r for r in results if r.flags]
    summary = {
        "lots": len(results),
        "flagged_lots": len(flagged),
        "total_paddy_kg": round(sum(r.paddy_kg for r in results), 2),
        "total_rice_kg": round(sum(r.rice_kg for r in results), 2),
        "charge_due_tk": round(sum(max(r.charge_due_tk, 0) for r in results), 2),
        "refund_due_tk": round(sum(-r.charge_due_tk for r in results
                                   if r.charge_due_tk < 0), 2),
        "undelivered_rice_kg": round(sum(r.undelivered_rice_kg for r in results), 2),
        "byproduct_value_tk": round(sum(r.byproduct_value_tk for r in results), 2),
        "flag_counts": _count_flags(results),
    }
    return {"summary": summary,
            "lots": [r.to_dict() for r in results],
            "owners": sorted(owners.values(), key=lambda o: -o["charge_due_tk"]),
            "drafts": _drafts(results)}


def _count_flags(results: List[LotResult]) -> Dict[str, int]:
    counts: Dict[str, int] = {}
    for r in results:
        for f in r.flags:
            counts[f] = counts.get(f, 0) + 1
    return dict(sorted(counts.items()))


def _drafts(results: List[LotResult]) -> List[dict]:
    drafts = []
    for r in results:
        if "CHARGE_DUE_OVERDUE" in r.flags or "CHARGE_DUE" in r.flags:
            drafts.append({
                "lot_id": r.lot_id, "kind": "charge_due",
                "en": (f"Assalamu alaikum {r.owner}, milling charge of "
                       f"Tk {r.charge_due_tk:,.0f} is due for lot {r.lot_id} "
                       f"({r.paddy_kg:,.0f} kg paddy). Please settle it when "
                       f"you collect your rice."),
                "bn": (f"আসসালামু আলাইকুম {r.owner}, {r.lot_id} লটের "
                       f"({r.paddy_kg:,.0f} কেজি ধান) ভাঙানি বাবদ "
                       f"{r.charge_due_tk:,.0f} টাকা বাকি আছে। চাল নেওয়ার "
                       f"সময় পরিশোধ করলে কৃতজ্ঞ থাকব।")})
        if "STALE_UNDELIVERED_RICE" in r.flags:
            drafts.append({
                "lot_id": r.lot_id, "kind": "collect_rice",
                "en": (f"Assalamu alaikum {r.owner}, {r.undelivered_rice_kg:,.0f} kg "
                       f"of your milled rice (lot {r.lot_id}) has been stored "
                       f"for {r.storage_days} days. Please collect it soon."),
                "bn": (f"আসসালামু আলাইকুম {r.owner}, আপনার {r.lot_id} লটের "
                       f"{r.undelivered_rice_kg:,.0f} কেজি চাল {r.storage_days} "
                       f"দিন ধরে গুদামে আছে। অনুগ্রহ করে শীঘ্রই নিয়ে যান।")})
        if "NEEDS_DRYING" in r.flags:
            drafts.append({
                "lot_id": r.lot_id, "kind": "needs_drying",
                "en": (f"Assalamu alaikum {r.owner}, lot {r.lot_id} paddy "
                       f"moisture is {r.moisture_pct:.1f}%, above the milling "
                       f"target. Drying first will protect your rice outturn."),
                "bn": (f"আসসালামু আলাইকুম {r.owner}, {r.lot_id} লটের ধানের "
                       f"আর্দ্রতা {r.moisture_pct:.1f}%, যা ভাঙানির উপযোগী "
                       f"মাত্রার বেশি। আগে শুকালে চালের ফলন ভালো থাকবে।")})
    return drafts


def read_csv_text(text: str) -> List[Dict[str, str]]:
    reader = csv.DictReader(io.StringIO(text))
    return [{(k or "").strip(): (v or "").strip() for k, v in row.items()}
            for row in reader]


def render_text(report: dict) -> str:
    s = report["summary"]
    lines = [
        "Rice Mill Guard — lot audit",
        f"Lots: {s['lots']}  Flagged: {s['flagged_lots']}  "
        f"Paddy: {s['total_paddy_kg']:,.0f} kg  Rice: {s['total_rice_kg']:,.0f} kg",
        f"Charge due: Tk {s['charge_due_tk']:,.0f}  "
        f"Refund due: Tk {s['refund_due_tk']:,.0f}  "
        f"Undelivered rice: {s['undelivered_rice_kg']:,.0f} kg",
    ]
    if s["byproduct_value_tk"]:
        lines.append(f"By-product value (operator prices): "
                     f"Tk {s['byproduct_value_tk']:,.0f}")
    lines.append("")
    for lot in report["lots"]:
        out = f"{lot['outturn_pct']:.1f}%" if lot["outturn_pct"] is not None else "-"
        lines.append(
            f"{lot['lot_id'] or '(no id)'}  {lot['owner']}  {lot['status']}  "
            f"paddy {lot['paddy_kg']:,.0f}kg rice {lot['rice_kg']:,.0f}kg "
            f"outturn {out} due Tk {lot['charge_due_tk']:,.0f}"
            + (f"  FLAGS: {', '.join(lot['flags'])}" if lot["flags"] else ""))
    if report["drafts"]:
        lines += ["", "Message drafts (review before sending):"]
        for d in report["drafts"]:
            lines.append(f"- [{d['kind']}] {d['en']}")
            lines.append(f"  {d['bn']}")
    return "\n".join(lines) + "\n"


def render_csv(report: dict) -> str:
    buf = io.StringIO()
    fields = ["lot_id", "owner", "phone_masked", "variety", "status",
              "paddy_kg", "rice_kg", "outturn_pct", "broken_share_pct",
              "unaccounted_kg", "moisture_pct", "dry_weight_kg",
              "charge_due_tk", "undelivered_rice_kg", "storage_days",
              "byproduct_value_tk", "flags"]
    writer = csv.DictWriter(buf, fieldnames=fields)
    writer.writeheader()
    for lot in report["lots"]:
        row = {k: lot.get(k, "") for k in fields}
        row["flags"] = ";".join(lot["flags"])
        writer.writerow(row)
    return buf.getvalue()


def render_json(report: dict) -> str:
    return json.dumps(report, ensure_ascii=False, indent=2) + "\n"
