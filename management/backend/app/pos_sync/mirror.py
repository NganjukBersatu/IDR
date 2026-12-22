"""Menyalin aliran data POS ke tabel cermin satu usaha, satu pernyataan per halaman, dan melaporkan apa yang berubah.

Semua fungsi berjalan di usaha aktif sesi database (RLS) dan di transaksi pemanggil. Baris yang tidak lagi dikirim POS dalam rentang
yang ditarik diberi deleted_at (tidak dihapus), dan baris yang muncul lagi dipulihkan; dengan begitu satu rentang boleh ditarik
berulang kali dan hasilnya selalu sama dengan POS.
"""

import hashlib
import json
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.text_policy import folded, tidy

Row = dict[str, Any]
# Halaman POS paling banyak 1000 baris; batch tulis disamakan supaya satu pernyataan tetap kecil.
BATCH = 1000


@dataclass
class Changes:
    """Hasil satu tarikan: pengeluaran yang berubah dan hari (cabang, hari usaha) yang jurnal hariannya harus disusun ulang."""

    expense_ids: set[str] = field(default_factory=set[str])
    days: set[tuple[str, date]] = field(default_factory=set[tuple[str, date]])

    def add_day(self, outlet_id: str, day: date | str) -> None:
        self.days.add((outlet_id, day if isinstance(day, date) else date.fromisoformat(day)))


def _batches(rows: Iterable[Row]) -> Iterable[list[Row]]:
    batch: list[Row] = []
    for row in rows:
        batch.append(row)
        if len(batch) == BATCH:
            yield batch
            batch = []
    if batch:
        yield batch


def _json(rows: list[Row]) -> str:
    return json.dumps(rows, separators=(",", ":"))


UPSERT_OUTLETS = text(
    "INSERT INTO business_outlets (business_id, store_link_id, pos_outlet_external_id, name, archived_at) "
    "SELECT mgmt_business(), :link, r.id, r.name, CASE WHEN r.active THEN NULL ELSE now() END "
    "FROM jsonb_to_recordset(CAST(:rows AS jsonb)) AS r(id text, name text, active boolean) "
    "ON CONFLICT (store_link_id, pos_outlet_external_id) WHERE store_link_id IS NOT NULL DO UPDATE SET name = excluded.name, "
    "archived_at = CASE WHEN excluded.archived_at IS NULL THEN NULL ELSE coalesce(business_outlets.archived_at, excluded.archived_at) END"
)
OUTLET_MAP = text("SELECT pos_outlet_external_id, id FROM business_outlets WHERE business_id = mgmt_business() AND store_link_id = :link")


def outlets(db: Session, link_id: str, rows: Iterable[Row]) -> dict[str, str]:
    """Cabang POS menjadi cabang usaha; cabang yang ditutup di POS diarsipkan, tidak dihapus. Mengembalikan peta ID POS → ID cabang."""
    for batch in _batches(rows):
        db.execute(UPSERT_OUTLETS, {"link": link_id, "rows": _json(batch)})
    return outlet_map(db, link_id)


def outlet_map(db: Session, link_id: str) -> dict[str, str]:
    """Peta ID cabang POS → ID cabang usaha dari yang sudah tersimpan."""
    return {row.pos_outlet_external_id: str(row.id) for row in db.execute(OUTLET_MAP, {"link": link_id})}


UPSERT_USERS = text(
    "INSERT INTO pos_users (business_id, store_link_id, outlet_id, pos_user_external_id, name, active, management_access, joined_on, synced_at) "
    "SELECT mgmt_business(), :link, CAST(r.outlet AS uuid), r.id, r.name, r.active, r.management_access, r.joined_on, now() "
    "FROM jsonb_to_recordset(CAST(:rows AS jsonb)) AS r(id text, outlet text, name text, active boolean, management_access boolean, joined_on date) "
    "ON CONFLICT (store_link_id, pos_user_external_id) DO UPDATE SET outlet_id = excluded.outlet_id, name = excluded.name, "
    "active = excluded.active, management_access = excluded.management_access, joined_on = excluded.joined_on, synced_at = now()"
)
USER_MAP = text("SELECT pos_user_external_id, id FROM pos_users WHERE business_id = mgmt_business() AND store_link_id = :link")


def users(db: Session, link_id: str, outlet_map: dict[str, str], rows: Iterable[Row]) -> dict[str, str]:
    """Pengguna POS (nama, cabang, status, tanggal masuk saja); mengembalikan peta ID POS → ID pos_users."""
    for batch in _batches(rows):
        shaped = [
            {
                "id": row["id"],
                "outlet": outlet_map.get(row.get("outlet_id") or ""),
                "name": tidy(row["name"])[:255] or row["id"],
                "active": row["active"],
                "management_access": row.get("management_access") is True,
                "joined_on": row.get("joined_on"),
            }
            for row in batch
        ]
        db.execute(UPSERT_USERS, {"link": link_id, "rows": _json(shaped)})
    return {row.pos_user_external_id: str(row.id) for row in db.execute(USER_MAP, {"link": link_id})}


UPSERT_METHODS = text(
    "INSERT INTO pos_payment_methods (business_id, outlet_id, pos_payment_method_external_id, code, label, fee_percent, active, synced_at) "
    "SELECT mgmt_business(), CAST(r.outlet AS uuid), r.id, r.code, r.label, r.fee_percent, r.active, now() "
    "FROM jsonb_to_recordset(CAST(:rows AS jsonb)) AS r(id text, outlet text, code text, label text, fee_percent numeric, active boolean) "
    "WHERE r.outlet IS NOT NULL "
    "ON CONFLICT (outlet_id, pos_payment_method_external_id) DO UPDATE SET code = excluded.code, label = excluded.label, "
    "fee_percent = excluded.fee_percent, active = excluded.active, synced_at = now()"
)


def payment_methods(db: Session, outlet_map: dict[str, str], rows: Iterable[Row]) -> None:
    for batch in _batches(rows):
        shaped = [{**row, "outlet": outlet_map.get(row["outlet_id"])} for row in batch]
        db.execute(UPSERT_METHODS, {"rows": _json(shaped)})


UPSERT_EXPENSES = text(
    "INSERT INTO pos_expenses (business_id, outlet_id, pos_expense_external_id, business_day, spent_at, item_name, item_name_folded, amount, "
    "fund_source, ingredient_external_id, routine_item_external_id, deleted_at, synced_at) "
    "SELECT mgmt_business(), CAST(r.outlet AS uuid), r.id, r.business_day, r.spent_at, r.item_name, r.item_name_folded, r.amount, r.fund_source, "
    "r.ingredient_id, r.routine_item_id, NULL, now() "
    "FROM jsonb_to_recordset(CAST(:rows AS jsonb)) AS r(id text, outlet text, business_day date, spent_at timestamptz, item_name text, "
    "item_name_folded text, amount numeric, fund_source text, ingredient_id text, routine_item_id text) "
    "ON CONFLICT (outlet_id, pos_expense_external_id) DO UPDATE SET business_day = excluded.business_day, spent_at = excluded.spent_at, "
    "item_name = excluded.item_name, item_name_folded = excluded.item_name_folded, amount = excluded.amount, fund_source = excluded.fund_source, "
    "ingredient_external_id = excluded.ingredient_external_id, routine_item_external_id = excluded.routine_item_external_id, deleted_at = NULL, synced_at = now() "
    "WHERE (pos_expenses.business_day, pos_expenses.item_name, pos_expenses.amount, pos_expenses.fund_source, pos_expenses.ingredient_external_id, "
    "pos_expenses.deleted_at) IS DISTINCT FROM (excluded.business_day, excluded.item_name, excluded.amount, excluded.fund_source, "
    "excluded.ingredient_external_id, NULL::timestamptz) "
    "RETURNING id, outlet_id, business_day"
)
# Hari lama sebuah pengeluaran yang pindah hari ikut disusun ulang; dibaca sebelum ditimpa.
OLD_EXPENSE_DAYS = text(
    "SELECT e.outlet_id, e.business_day FROM pos_expenses e JOIN jsonb_to_recordset(CAST(:rows AS jsonb)) AS r(id text, outlet text, business_day date) "
    "ON e.outlet_id = CAST(r.outlet AS uuid) AND e.pos_expense_external_id = r.id WHERE e.business_id = mgmt_business() AND e.business_day <> r.business_day"
)
MARK_GONE_EXPENSES = text(
    "UPDATE pos_expenses SET deleted_at = now(), synced_at = now() WHERE business_id = mgmt_business() AND outlet_id = ANY(CAST(:outlets AS uuid[])) "
    "AND business_day >= :start AND business_day < :until AND deleted_at IS NULL AND NOT (pos_expense_external_id = ANY(CAST(:seen AS text[]))) "
    "RETURNING id, outlet_id, business_day"
)


def expenses(db: Session, outlet_map: dict[str, str], rows: Iterable[Row], start: date, until: date, changes: Changes) -> None:
    seen: list[str] = []
    for batch in _batches(rows):
        shaped = [
            {**row, "outlet": outlet_map.get(row["outlet_id"]), "item_name": tidy(row["item_name"])[:255], "item_name_folded": folded(row["item_name"])[:255]}
            for row in batch
            if outlet_map.get(row["outlet_id"])
        ]
        seen.extend(str(row["id"]) for row in shaped)
        payload = {"rows": _json(shaped)}
        for old in db.execute(OLD_EXPENSE_DAYS, payload):
            changes.add_day(str(old.outlet_id), old.business_day)
        for changed in db.execute(UPSERT_EXPENSES, payload):
            changes.expense_ids.add(str(changed.id))
            changes.add_day(str(changed.outlet_id), changed.business_day)
    for gone in db.execute(MARK_GONE_EXPENSES, {"outlets": list(outlet_map.values()), "start": start, "until": until, "seen": seen}):
        changes.expense_ids.add(str(gone.id))
        changes.add_day(str(gone.outlet_id), gone.business_day)


def _people_rows(rows: Iterable[Row], outlet_map: dict[str, str], user_map: dict[str, str]) -> Iterable[Row]:
    """Baris kehadiran yang cabang dan penggunanya sudah dikenal; yang lain menunggu tarikan referensi berikutnya."""
    for row in rows:
        user = user_map.get(row.get("user_id") or "")
        outlet = outlet_map.get(row.get("outlet_id") or "") if "outlet_id" in row else None
        if user is None or ("outlet_id" in row and outlet is None):
            continue
        yield {**row, "person": user, "outlet": outlet}


UPSERT_ATTENDANCE = text(
    "INSERT INTO pos_attendance (business_id, outlet_id, pos_user_id, pos_attendance_external_id, work_date, status, shift_code_external_id, "
    "schedule_external_id, clock_in_at, clock_out_at, late_minutes, late_penalty, deleted_at, synced_at) "
    "SELECT mgmt_business(), CAST(r.outlet AS uuid), CAST(r.person AS uuid), r.id, r.work_date, r.status, r.shift_code_id, r.schedule_id, "
    "r.clock_in_at, r.clock_out_at, COALESCE(r.late_minutes, 0), COALESCE(r.late_penalty, 0), NULL, now() "
    "FROM jsonb_to_recordset(CAST(:rows AS jsonb)) AS r(id text, outlet text, person text, work_date date, status text, shift_code_id text, "
    "schedule_id text, clock_in_at timestamptz, clock_out_at timestamptz, late_minutes integer, late_penalty numeric) "
    "ON CONFLICT (outlet_id, pos_attendance_external_id) DO UPDATE SET pos_user_id = excluded.pos_user_id, work_date = excluded.work_date, "
    "status = excluded.status, shift_code_external_id = excluded.shift_code_external_id, schedule_external_id = excluded.schedule_external_id, "
    "clock_in_at = excluded.clock_in_at, clock_out_at = excluded.clock_out_at, late_minutes = excluded.late_minutes, late_penalty = excluded.late_penalty, "
    "deleted_at = NULL, synced_at = now()"
)
UPSERT_OVERTIME = text(
    "INSERT INTO pos_overtime (business_id, outlet_id, pos_user_id, pos_overtime_external_id, work_date, start_at, end_at, deleted_at, synced_at) "
    "SELECT mgmt_business(), CAST(r.outlet AS uuid), CAST(r.person AS uuid), r.id, r.work_date, r.start_at, r.end_at, NULL, now() "
    "FROM jsonb_to_recordset(CAST(:rows AS jsonb)) AS r(id text, outlet text, person text, work_date date, start_at timestamptz, end_at timestamptz) "
    "ON CONFLICT (outlet_id, pos_overtime_external_id) DO UPDATE SET pos_user_id = excluded.pos_user_id, work_date = excluded.work_date, "
    "start_at = excluded.start_at, end_at = excluded.end_at, deleted_at = NULL, synced_at = now()"
)
UPSERT_DAY_OFFS = text(
    "INSERT INTO pos_day_offs (business_id, outlet_id, pos_user_id, pos_day_off_external_id, day_off_on, deleted_at, synced_at) "
    "SELECT mgmt_business(), CAST(r.outlet AS uuid), CAST(r.person AS uuid), r.id, r.day_off_on, NULL, now() "
    "FROM jsonb_to_recordset(CAST(:rows AS jsonb)) AS r(id text, outlet text, person text, day_off_on date) "
    "ON CONFLICT (outlet_id, pos_day_off_external_id) DO UPDATE SET pos_user_id = excluded.pos_user_id, day_off_on = excluded.day_off_on, "
    "deleted_at = NULL, synced_at = now()"
)
UPSERT_LEAVES = text(
    "INSERT INTO pos_leaves (business_id, pos_user_id, pos_leave_external_id, kind, status, start_on, end_on, deleted_at, synced_at) "
    "SELECT mgmt_business(), CAST(r.person AS uuid), r.id, r.kind, r.status, r.start_on, r.end_on, NULL, now() "
    "FROM jsonb_to_recordset(CAST(:rows AS jsonb)) AS r(id text, person text, kind text, status text, start_on date, end_on date) "
    "ON CONFLICT (pos_user_id, pos_leave_external_id) DO UPDATE SET kind = excluded.kind, status = excluded.status, start_on = excluded.start_on, "
    "end_on = excluded.end_on, deleted_at = NULL, synced_at = now()"
)
GONE = {
    "attendance": "UPDATE pos_attendance SET deleted_at = now() WHERE business_id = mgmt_business() AND work_date >= :start AND work_date < :until "
    "AND deleted_at IS NULL AND outlet_id = ANY(CAST(:outlets AS uuid[])) AND NOT (pos_attendance_external_id = ANY(CAST(:seen AS text[])))",
    "overtime": "UPDATE pos_overtime SET deleted_at = now() WHERE business_id = mgmt_business() AND work_date >= :start AND work_date < :until "
    "AND deleted_at IS NULL AND outlet_id = ANY(CAST(:outlets AS uuid[])) AND NOT (pos_overtime_external_id = ANY(CAST(:seen AS text[])))",
    "day_offs": "UPDATE pos_day_offs SET deleted_at = now() WHERE business_id = mgmt_business() AND day_off_on >= :start AND day_off_on < :until "
    "AND deleted_at IS NULL AND outlet_id = ANY(CAST(:outlets AS uuid[])) AND NOT (pos_day_off_external_id = ANY(CAST(:seen AS text[])))",
    "leaves": "UPDATE pos_leaves SET deleted_at = now() WHERE business_id = mgmt_business() AND start_on < :until AND end_on >= :start "
    "AND deleted_at IS NULL AND pos_user_id = ANY(CAST(:users AS uuid[])) AND NOT (pos_leave_external_id = ANY(CAST(:seen AS text[])))",
}
UPSERT_PEOPLE = {"attendance": UPSERT_ATTENDANCE, "overtime": UPSERT_OVERTIME, "day_offs": UPSERT_DAY_OFFS, "leaves": UPSERT_LEAVES}


def people(db: Session, stream: str, outlet_map: dict[str, str], user_map: dict[str, str], rows: Iterable[Row], start: date, until: date) -> None:
    """Kehadiran, lembur, libur, dan izin: bahan penggajian; tidak memicu jurnal."""
    seen: list[str] = []
    for batch in _batches(_people_rows(rows, outlet_map, user_map)):
        seen.extend(row["id"] for row in batch)
        db.execute(UPSERT_PEOPLE[stream], {"rows": _json(batch)})
    scope = {"outlets": list(outlet_map.values()), "users": list(user_map.values())}
    db.execute(text(GONE[stream]), {"start": start, "until": until, "seen": seen, **scope})


SUMMARIES = text(
    "SELECT id, outlet_id, business_day, fingerprint FROM pos_daily_summaries WHERE business_id = mgmt_business() "
    "AND outlet_id = ANY(CAST(:outlets AS uuid[])) AND business_day >= :start AND business_day < :until"
)
UPSERT_SUMMARY = text(
    "INSERT INTO pos_daily_summaries (business_id, outlet_id, business_day, fingerprint, synced_at) VALUES (mgmt_business(), :outlet, :day, :fingerprint, now()) "
    "ON CONFLICT (outlet_id, business_day) DO UPDATE SET fingerprint = excluded.fingerprint, synced_at = now() RETURNING id"
)
CLEAR_FIGURES = text("DELETE FROM pos_daily_figures WHERE summary_id = :summary")
INSERT_FIGURES = text(
    "INSERT INTO pos_daily_figures (summary_id, business_id, figure, ref_external_id, amount) "
    "SELECT :summary, mgmt_business(), r.figure, r.ref, r.amount FROM jsonb_to_recordset(CAST(:rows AS jsonb)) AS r(figure text, ref text, amount numeric)"
)


def _fingerprint(figures: list[Row]) -> str:
    ordered = sorted((row["figure"], row["ref"], row["amount"]) for row in figures)
    return hashlib.sha256(json.dumps(ordered, separators=(",", ":")).encode()).hexdigest()


def daily(db: Session, outlet_map: dict[str, str], rows: Iterable[Row], start: date, until: date, changes: Changes) -> None:
    """Angka harian per cabang: hanya hari yang sidiknya berubah yang ditulis ulang dan diminta disusun ulang jurnalnya."""
    grouped: dict[tuple[str, date], list[Row]] = {}
    for row in rows:
        outlet = outlet_map.get(row["outlet_id"])
        if outlet is None:
            continue
        grouped.setdefault((outlet, date.fromisoformat(row["business_day"])), []).append({"figure": row["figure"], "ref": row["ref"] or "", "amount": row["amount"]})
    existing = {(str(row.outlet_id), row.business_day): row.fingerprint for row in db.execute(SUMMARIES, {"outlets": list(outlet_map.values()), "start": start, "until": until})}
    for key in set(grouped) | set(existing):
        figures = grouped.get(key, [])
        fingerprint = _fingerprint(figures)
        if existing.get(key) == fingerprint:
            continue
        summary_id = db.execute(UPSERT_SUMMARY, {"outlet": key[0], "day": key[1], "fingerprint": fingerprint}).scalar_one()
        db.execute(CLEAR_FIGURES, {"summary": summary_id})
        if figures:
            db.execute(INSERT_FIGURES, {"summary": summary_id, "rows": _json(figures)})
        changes.add_day(*key)


CLEAR_CATEGORIES = text("DELETE FROM pos_category_daily WHERE business_id = mgmt_business() AND outlet_id = ANY(CAST(:outlets AS uuid[])) AND business_day >= :start AND business_day < :until")
INSERT_CATEGORIES = text(
    "INSERT INTO pos_category_daily (business_id, outlet_id, business_day, category_external_id, category_name, qty, sales, cost) "
    "SELECT mgmt_business(), CAST(r.outlet AS uuid), r.day, r.category, nullif(left(r.name, 100), ''), r.qty, r.sales, r.cost "
    "FROM jsonb_to_recordset(CAST(:rows AS jsonb)) AS r(outlet text, day date, category text, name text, qty integer, sales numeric, cost numeric)"
)


def category_daily(db: Session, outlet_map: dict[str, str], rows: Iterable[Row], start: date, until: date) -> None:
    """Angka per kategori menu untuk rentang itu ditulis ulang utuh; rentangnya kecil (hari x cabang x kategori)."""
    picked = [
        {
            "outlet": outlet_map[row["outlet_id"]],
            "day": row["business_day"],
            "category": row["category_id"] or "",
            "name": row["category_name"] or "",
            "qty": row["qty"],
            "sales": row["sales"],
            "cost": row["cost"],
        }
        for row in rows
        if row["outlet_id"] in outlet_map
    ]
    db.execute(CLEAR_CATEGORIES, {"outlets": list(outlet_map.values()), "start": start, "until": until})
    if picked:
        db.execute(INSERT_CATEGORIES, {"rows": _json(picked)})


UPSERT_CARDS = text(
    "INSERT INTO pos_ingredient_cards (business_id, outlet_id, pos_card_external_id, ingredient_external_id, ingredient_name, kind, qty, unit_price, "
    "expense_external_id, order_external_id, created_at, business_day, first_seen_master_price, deleted_at, synced_at) "
    "SELECT mgmt_business(), CAST(r.outlet AS uuid), r.id, r.ingredient_id, r.ingredient_name, r.kind, r.qty, r.unit_price, r.expense_id, r.order_id, "
    "r.created_at, r.business_day, r.master_price, NULL, now() FROM jsonb_to_recordset(CAST(:rows AS jsonb)) AS r(id text, outlet text, ingredient_id text, "
    "ingredient_name text, kind text, qty numeric, unit_price numeric, expense_id text, order_id text, created_at timestamptz, business_day date, "
    "master_price numeric) "
    "ON CONFLICT (outlet_id, pos_card_external_id) DO UPDATE SET ingredient_external_id = excluded.ingredient_external_id, "
    "ingredient_name = excluded.ingredient_name, kind = excluded.kind, qty = excluded.qty, unit_price = excluded.unit_price, "
    "expense_external_id = excluded.expense_external_id, order_external_id = excluded.order_external_id, created_at = excluded.created_at, "
    "business_day = excluded.business_day, deleted_at = NULL, synced_at = now() "
    "WHERE (pos_ingredient_cards.ingredient_external_id, pos_ingredient_cards.kind, pos_ingredient_cards.qty, pos_ingredient_cards.unit_price, "
    "pos_ingredient_cards.expense_external_id, pos_ingredient_cards.order_external_id, pos_ingredient_cards.created_at, pos_ingredient_cards.business_day, "
    "pos_ingredient_cards.deleted_at) IS DISTINCT FROM (excluded.ingredient_external_id, excluded.kind, excluded.qty, excluded.unit_price, "
    "excluded.expense_external_id, excluded.order_external_id, excluded.created_at, excluded.business_day, NULL::timestamptz) "
    "RETURNING outlet_id, ingredient_external_id, business_day"
)
# Posisi lama kartu yang berubah (bahan atau hari lain ikut dinilai ulang); dibaca sebelum ditimpa.
OLD_CARDS = text(
    "SELECT c.outlet_id, c.ingredient_external_id, c.business_day FROM pos_ingredient_cards c JOIN jsonb_to_recordset(CAST(:rows AS jsonb)) "
    "AS r(id text, outlet text, ingredient_id text, business_day date) ON c.outlet_id = CAST(r.outlet AS uuid) AND c.pos_card_external_id = r.id "
    "WHERE c.business_id = mgmt_business() AND (c.ingredient_external_id <> r.ingredient_id OR c.business_day <> r.business_day)"
)
MARK_GONE_CARDS = text(
    "UPDATE pos_ingredient_cards SET deleted_at = now(), synced_at = now() WHERE business_id = mgmt_business() AND outlet_id = ANY(CAST(:outlets AS uuid[])) "
    "AND business_day >= :start AND business_day < :until AND deleted_at IS NULL AND NOT (pos_card_external_id = ANY(CAST(:seen AS text[]))) "
    "RETURNING outlet_id, ingredient_external_id, business_day"
)


def ingredient_cards(db: Session, outlet_map: dict[str, str], rows: Iterable[Row], start: date, until: date) -> list[tuple[str, str, date]]:
    """Kartu bahan; mengembalikan (cabang, bahan, hari) paling awal yang harus dinilai ulang karena kartunya berubah atau hilang."""
    earliest: dict[tuple[str, str], date] = {}

    def touch(outlet: object, ingredient: str, day: date) -> None:
        key = (str(outlet), ingredient)
        earliest[key] = min(day, earliest.get(key, day))

    seen: list[str] = []
    for batch in _batches(rows):
        shaped = [
            {**row, "outlet": outlet_map.get(row["outlet_id"]), "ingredient_name": tidy(row["ingredient_name"])[:255] or row["ingredient_id"]} for row in batch if outlet_map.get(row["outlet_id"])
        ]
        seen.extend(str(row["id"]) for row in shaped)
        payload = {"rows": _json(shaped)}
        for old in db.execute(OLD_CARDS, payload):
            touch(old.outlet_id, old.ingredient_external_id, old.business_day)
        for changed in db.execute(UPSERT_CARDS, payload):
            touch(changed.outlet_id, changed.ingredient_external_id, changed.business_day)
    for gone in db.execute(MARK_GONE_CARDS, {"outlets": list(outlet_map.values()), "start": start, "until": until, "seen": seen}):
        touch(gone.outlet_id, gone.ingredient_external_id, gone.business_day)
    return [(outlet, ingredient, day) for (outlet, ingredient), day in earliest.items()]
