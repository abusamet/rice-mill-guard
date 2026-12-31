# SPDX-License-Identifier: MIT
from datetime import date
from rice_mill_guard.core import (Settings, audit_lots, dry_weight_kg,
    mask_phone, parse_number, read_csv_text, render_csv, render_json, render_text)

TODAY = date(2026, 12, 31)
def lot(**kw):
    base = dict(lot_id="L-1", owner="Demo", phone="01700000001", variety="dhan29",
        paddy_kg="2000", moisture_pct="13", received_date="2026-12-10",
        milled_date="2026-12-12", status="milled", rice_kg="1320",
        broken_kg="60", bran_kg="160", husk_kg="440", delivered_rice_kg="1320",
        milling_charge_per_kg_tk="3", advance_tk="6000", paid_tk="0",
        byproducts_kept_by_mill="no")
    base.update(kw); return base
def run(rows, **kw): return audit_lots(rows, Settings(**kw), today=TODAY)
def flags(report, i=0): return report["lots"][i]["flags"]

def test_clean_lot_no_flags():
    r = run([lot()]); assert flags(r) == []
    assert r["lots"][0]["outturn_pct"] == 66.0
def test_low_outturn_flagged():
    assert "LOW_OUTTURN" in flags(run([lot(rice_kg="1000")]))
def test_high_broken_share():
    assert "HIGH_BROKEN_SHARE" in flags(run([lot(broken_kg="400")]))
def test_mass_balance_gap():
    assert "MASS_BALANCE_GAP" in flags(run([lot(husk_kg="100")]))
def test_outputs_exceed_paddy():
    assert "OUTPUTS_EXCEED_PADDY" in flags(run([lot(rice_kg="1900")]))
def test_needs_drying_only_before_milling():
    wet = lot(status="received", moisture_pct="17", rice_kg="0", broken_kg="0",
              bran_kg="0", husk_kg="0", delivered_rice_kg="0", milled_date="")
    assert "NEEDS_DRYING" in flags(run([wet]))
    assert "NEEDS_DRYING" not in flags(run([lot(moisture_pct="17")]))
def test_dry_weight_shrink():
    assert dry_weight_kg(1000, 20, 14) == round(1000*80/86, 2)
    assert dry_weight_kg(1000, 13, 14) == 1000
def test_charge_due_and_overdue():
    r = run([lot(advance_tk="0")])
    assert r["lots"][0]["charge_due_tk"] == 6000
    assert "CHARGE_DUE_OVERDUE" in flags(r)
def test_overpaid_refund():
    r = run([lot(advance_tk="9000")])
    assert "OVERPAID_REFUND_DUE" in flags(r)
    assert r["summary"]["refund_due_tk"] == 3000
def test_stale_undelivered():
    r = run([lot(milled_date="2026-11-01", delivered_rice_kg="100")])
    assert "STALE_UNDELIVERED_RICE" in flags(r)
    assert r["lots"][0]["undelivered_rice_kg"] == 1220
def test_delivered_exceeds_rice():
    assert "DELIVERED_EXCEEDS_RICE" in flags(run([lot(delivered_rice_kg="2000")]))
def test_duplicate_and_missing():
    r = run([lot(), lot(owner="", phone="")])
    assert "DUPLICATE_LOT_ID" in flags(r, 1)
    assert "MISSING_OWNER" in flags(r, 1) and "MISSING_PHONE" in flags(r, 1)
def test_milled_before_received():
    assert "MILLED_BEFORE_RECEIVED" in flags(run([lot(milled_date="2026-12-01")]))
def test_byproducts_kept_and_value():
    r = run([lot(byproducts_kept_by_mill="yes")], bran_price_tk_kg=20,
            husk_price_tk_kg=5, broken_price_tk_kg=30)
    assert "BYPRODUCTS_KEPT_BY_MILL" in flags(r)
    assert r["lots"][0]["byproduct_value_tk"] == 160*20 + 440*5 + 60*30
def test_bangla_digits_and_masking():
    assert parse_number("২,০০০") == 2000
    assert mask_phone("01712345678") == "017****678"
def test_owner_summary_and_drafts():
    r = run([lot(advance_tk="0"), lot(lot_id="L-2", advance_tk="0")])
    assert r["owners"][0]["charge_due_tk"] == 12000
    assert any(d["kind"] == "charge_due" and "বাকি" in d["bn"] for d in r["drafts"])
def test_renders():
    r = run([lot(advance_tk="0")])
    assert "Rice Mill Guard" in render_text(r)
    assert '"charge_due_tk": 6000' in render_json(r)
    assert "CHARGE_DUE_OVERDUE" in render_csv(r)
def test_csv_roundtrip():
    rows = read_csv_text("lot_id,owner\nL-9,Demo\n")
    assert rows[0]["lot_id"] == "L-9"
def test_unknown_status_and_no_paddy():
    f = flags(run([lot(status="lost", paddy_kg="0")]))
    assert "UNKNOWN_STATUS" in f and "NO_PADDY_WEIGHT" in f
def test_milled_without_rice():
    assert "MILLED_WITHOUT_RICE_WEIGHT" in flags(run([lot(rice_kg="0")]))
