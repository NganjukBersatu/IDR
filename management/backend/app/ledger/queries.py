"""Pintu baca buku besar untuk laporan: saldo per akun per rentang, mutasi satu akun, dan daftar jurnal.

Semua bacaan di usaha aktif (RLS) dan memakai indeks (business_id, account_id, entry_date, id) atau (business_id, entry_date, id).
Rentang ditulis [start, end) supaya hari di batas tidak terhitung dua kali (aturan 4.8.7).
"""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.money import ZERO
from app.ledger import balance_cache

ACCOUNTS = text("SELECT id, code, name, kind, system_key, archived_at IS NOT NULL AS archived FROM ledger_accounts WHERE business_id = mgmt_business() ORDER BY code, id")
# shortcut: jumlah dihitung dari baris jurnal lalu di-cache per generasi buku besar (app.ledger.balance_cache); cukup untuk jurnal ringkasan harian,
# diganti ringkasan saldo bulanan per akun begitu satu usaha melewati sekitar 1 juta baris jurnal atau pembacaan tanpa cache mendekati 300 ms.
SUMS = text(
    "SELECT account_id, coalesce(sum(debit - credit) FILTER (WHERE entry_date < :start), 0) AS opening, "
    "coalesce(sum(debit) FILTER (WHERE entry_date >= :start), 0) AS debit, "
    "coalesce(sum(credit) FILTER (WHERE entry_date >= :start), 0) AS credit "
    "FROM journal_lines WHERE business_id = mgmt_business() AND entry_date < :end "
    "AND (CAST(:outlet AS uuid) IS NULL OR outlet_id = CAST(:outlet AS uuid)) GROUP BY account_id"
)
OPENING = text(
    "SELECT coalesce(sum(debit - credit), 0) FROM journal_lines WHERE business_id = mgmt_business() AND account_id = :account "
    "AND entry_date < :start AND (CAST(:outlet AS uuid) IS NULL OR outlet_id = CAST(:outlet AS uuid))"
)
MOVEMENTS = text(
    "SELECT l.id, l.entry_date, l.debit, l.credit, l.entry_id, e.memo, e.source_type, e.reverses_entry_id IS NOT NULL AS reversal "
    "FROM journal_lines l JOIN journal_entries e ON e.id = l.entry_id "
    "WHERE l.business_id = mgmt_business() AND l.account_id = :account AND l.entry_date >= :start AND l.entry_date < :end "
    "AND (CAST(:outlet AS uuid) IS NULL OR l.outlet_id = CAST(:outlet AS uuid)) "
    "AND (CAST(:after_date AS date) IS NULL OR (l.entry_date, l.id) > (CAST(:after_date AS date), CAST(:after_id AS uuid))) "
    "ORDER BY l.entry_date, l.id LIMIT :limit"
)
ENTRIES = text(
    "SELECT e.id, e.entry_date, e.original_date, e.source_type, e.revision, e.memo, e.outlet_id, e.reverses_entry_id, e.created_at, "
    "EXISTS (SELECT 1 FROM journal_entries r WHERE r.reverses_entry_id = e.id) AS reversed "
    "FROM journal_entries e WHERE e.business_id = mgmt_business() AND e.entry_date >= :start AND e.entry_date < :end "
    "AND (CAST(:outlet AS uuid) IS NULL OR e.outlet_id = CAST(:outlet AS uuid)) "
    "AND (CAST(:search AS text) IS NULL OR strpos(lower(e.memo), CAST(:search AS text)) > 0) "
    "AND (CAST(:before_date AS date) IS NULL OR (e.entry_date, e.id) < (CAST(:before_date AS date), CAST(:before_id AS uuid))) "
    "ORDER BY e.entry_date DESC, e.id DESC LIMIT :limit"
)
LINES = text(
    "SELECT l.entry_id, l.line_number, l.account_id, a.code, a.name, l.outlet_id, l.debit, l.credit FROM journal_lines l "
    "JOIN ledger_accounts a ON a.id = l.account_id WHERE l.business_id = mgmt_business() AND l.entry_id = ANY(CAST(:entries AS uuid[])) "
    "ORDER BY l.entry_id, l.line_number"
)


@dataclass(frozen=True)
class Balance:
    account_id: str
    code: str
    name: str
    kind: str
    system_key: str | None
    archived: bool
    opening: Decimal
    debit: Decimal
    credit: Decimal

    @property
    def closing(self) -> Decimal:
        return self.opening + self.debit - self.credit


@dataclass(frozen=True)
class Movement:
    line_id: str
    entry_id: str
    entry_date: date
    memo: str
    source_type: str
    reversal: bool
    debit: Decimal
    credit: Decimal


@dataclass(frozen=True)
class EntryLine:
    line_number: int
    account_id: str
    account_code: str
    account_name: str
    outlet_id: str | None
    debit: Decimal
    credit: Decimal


@dataclass(frozen=True)
class Entry:
    id: str
    entry_date: date
    original_date: date | None
    source_type: str
    revision: int
    memo: str
    outlet_id: str | None
    reverses_entry_id: str | None
    reversed: bool
    lines: tuple[EntryLine, ...]


def balances(db: Session, *, start: date, end: date, outlet_id: str | None = None) -> list[Balance]:
    """Saldo awal (sebelum start), debit, dan kredit dalam [start, end) untuk setiap akun, termasuk akun tanpa gerakan."""

    def load() -> balance_cache.Sums:
        return {str(row.account_id): (row.opening, row.debit, row.credit) for row in db.execute(SUMS, {"start": start, "end": end, "outlet": outlet_id})}

    sums = balance_cache.sums(db, start=start, end=end, outlet_id=outlet_id, load=load)
    return [Balance(str(row.id), row.code, row.name, row.kind, row.system_key, row.archived, *sums.get(str(row.id), (ZERO, ZERO, ZERO))) for row in db.execute(ACCOUNTS)]


def opening_balance(db: Session, *, account_id: str, start: date, outlet_id: str | None = None) -> Decimal:
    return Decimal(db.execute(OPENING, {"account": account_id, "start": start, "outlet": outlet_id}).scalar_one())


def movements(db: Session, *, account_id: str, start: date, end: date, outlet_id: str | None, after: tuple[date, str] | None, limit: int) -> list[Movement]:
    """Baris satu akun dalam [start, end), urut tanggal lalu ID, mulai sesudah posisi `after`."""
    params = {"account": account_id, "start": start, "end": end, "outlet": outlet_id, "after_date": after[0] if after else None, "after_id": after[1] if after else None, "limit": limit}
    return [Movement(str(row.id), str(row.entry_id), row.entry_date, row.memo, row.source_type, row.reversal, row.debit, row.credit) for row in db.execute(MOVEMENTS, params)]


def entries(db: Session, *, start: date, end: date, outlet_id: str | None, search: str | None, before: tuple[date, str] | None, limit: int) -> list[Entry]:
    """Jurnal dalam [start, end), terbaru dulu, beserta barisnya (dua query, bukan satu per jurnal)."""
    params = {"start": start, "end": end, "outlet": outlet_id, "search": search, "before_date": before[0] if before else None, "before_id": before[1] if before else None, "limit": limit}
    heads = db.execute(ENTRIES, params).all()
    lines: dict[str, list[EntryLine]] = {}
    if heads:
        for row in db.execute(LINES, {"entries": [str(head.id) for head in heads]}):
            lines.setdefault(str(row.entry_id), []).append(EntryLine(row.line_number, str(row.account_id), row.code, row.name, str(row.outlet_id) if row.outlet_id else None, row.debit, row.credit))
    return [
        Entry(
            str(head.id),
            head.entry_date,
            head.original_date,
            head.source_type,
            head.revision,
            head.memo,
            str(head.outlet_id) if head.outlet_id else None,
            str(head.reverses_entry_id) if head.reverses_entry_id else None,
            head.reversed,
            tuple(lines.get(str(head.id), [])),
        )
        for head in heads
    ]
