"""Satu-satunya jalan menulis jurnal: posting dokumen sumber per revisi, membalik revisi lama, dan membalik dokumen yang dibatalkan.

Dipanggil di transaksi yang sama dengan perubahan dokumen sumbernya, sehingga dokumen dan jurnalnya selalu berubah bersama. Jurnal lama
tidak pernah diubah: revisi baru membalik revisi aktif sebelumnya, lalu menulis jurnal baru (rancangan 8.3 dan 8.6).

Idempotensi: (usaha, source_type, source_id, revisi) UNIQUE. Kiriman ulang dengan isi sama mengembalikan jurnal yang ada; isi berbeda
dengan kunci sama ditolak. Dua posting bersamaan untuk kunci yang sama diselesaikan indeks itu: yang kalah gagal dan transaksi pemanggil
diulang oleh lapisan yang memutuskan coba ulang.
"""

import hashlib
import json
from dataclasses import dataclass, field, replace
from datetime import date
from decimal import Decimal

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core import messages
from app.core.errors import CONFLICT, DomainError
from app.core.money import ZERO, money
from app.ledger import accounts, balance_cache

# Jurnal yang ditulis tangan pengguna; hanya jenis ini yang ditolak bila memakai akun arsip.
MANUAL = "manual"
SOURCE_TYPES = frozenset(
    {
        "manual",
        "pos_daily",
        "payable",
        "payable_payment",
        "other_receipt",
        "operating_expense",
        "payroll_run",
        "payroll_payment",
        "opening_balance",
        "capital",
        "fixed_asset",
        "depreciation",
        "loan",
        "loan_payment",
        "tax_payment",
    }
)
MAX_LINES = 500
MEMO_LIMIT = 500

EXISTING = text(
    "SELECT id, content_hash FROM journal_entries WHERE business_id = mgmt_business() AND source_type = :type AND source_id = :source AND revision = :revision AND reverses_entry_id IS NULL"
)
# Jurnal yang masih berlaku untuk satu dokumen: bukan jurnal balik dan belum dibalik.
ACTIVE = text(
    "SELECT e.id, e.revision FROM journal_entries e WHERE e.business_id = mgmt_business() AND e.source_type = :type AND e.source_id = :source "
    "AND e.reverses_entry_id IS NULL AND NOT EXISTS (SELECT 1 FROM journal_entries r WHERE r.reverses_entry_id = e.id) ORDER BY e.revision DESC"
)
LATEST = text(
    "SELECT max(revision) AS last_revision, (SELECT e.content_hash FROM journal_entries e WHERE e.business_id = mgmt_business() "
    "AND e.source_type = :type AND e.source_id = :source AND e.reverses_entry_id IS NULL "
    "AND NOT EXISTS (SELECT 1 FROM journal_entries r WHERE r.reverses_entry_id = e.id) ORDER BY e.revision DESC LIMIT 1) AS active_hash "
    "FROM journal_entries WHERE business_id = mgmt_business() AND source_type = :type AND source_id = :source AND reverses_entry_id IS NULL"
)
ENTRY = text("SELECT id, source_type, source_id, revision, outlet_id, entry_date, memo FROM journal_entries WHERE business_id = mgmt_business() AND id = :id")
ENTRY_LINES = text("SELECT account_id, outlet_id, party_type, party_id, pair_number, debit, credit FROM journal_lines WHERE entry_id = :id ORDER BY line_number")
IS_REVERSED = text("SELECT 1 FROM journal_entries WHERE reverses_entry_id = :id")
CLOSED_MONTHS = text("SELECT month_start FROM ledger_periods WHERE business_id = mgmt_business() AND closed_at IS NOT NULL AND month_start >= :from_month ORDER BY month_start")
INSERT_ENTRY = text(
    "INSERT INTO journal_entries (business_id, outlet_id, source_type, source_id, revision, reverses_entry_id, created_by_account_id, "
    "entry_date, original_date, memo, content_hash) VALUES (mgmt_business(), :outlet, :type, :source, :revision, :reverses, :account, "
    ":entry_date, :original_date, :memo, :hash) RETURNING id"
)
INSERT_LINE = text(
    "INSERT INTO journal_lines (business_id, entry_id, account_id, outlet_id, party_type, party_id, debit, credit, entry_date, line_number, pair_number) "
    "VALUES (mgmt_business(), :entry, :account, :outlet, :party_type, :party, :debit, :credit, :entry_date, :line, :pair)"
)


@dataclass(frozen=True)
class PostingLine:
    """Satu baris jurnal: tepat salah satu dari debit atau kredit bernilai positif. Akun lewat system_key atau account_id.

    pair opsional: bila dipakai, semua baris jurnal itu bernomor dan baris bernomor sama seimbang sendiri.
    """

    debit: Decimal = ZERO
    credit: Decimal = ZERO
    system_key: str | None = None
    account_id: str | None = None
    outlet_id: str | None = None
    party_type: str | None = None
    party_id: str | None = None
    pair: int | None = None


@dataclass(frozen=True)
class PostingRequest:
    source_type: str
    source_id: str
    revision: int
    entry_date: date
    lines: tuple[PostingLine, ...]
    outlet_id: str | None = None
    memo: str = ""
    created_by_account_id: str | None = field(default=None)


class PostingInvalidError(ValueError):
    """Permintaan posting yang melanggar aturan pembukuan; selalu kesalahan pemanggil, bukan pengguna."""


def _resolved(db: Session, lines: tuple[PostingLine, ...], *, manual: bool) -> list[tuple[str, PostingLine]]:
    keys = {line.system_key for line in lines if line.system_key is not None}
    ids = {line.account_id for line in lines if line.account_id is not None}
    by_key = accounts.system(db, keys) if keys else {}
    accounts.usable(db, ids, allow_archived=not manual)
    resolved: list[tuple[str, PostingLine]] = []
    for line in lines:
        if (line.system_key is None) == (line.account_id is None):
            raise PostingInvalidError("setiap baris memakai tepat satu dari system_key atau account_id")
        account = by_key[line.system_key] if line.system_key is not None else line.account_id
        assert account is not None  # dijamin pemeriksaan tepat-satu di atas
        resolved.append((account, line))
    return resolved


def _checked(request: PostingRequest) -> tuple[PostingLine, ...]:
    if request.source_type not in SOURCE_TYPES:
        raise PostingInvalidError(f"source_type belum terdaftar: {request.source_type}")
    if request.revision < 1:
        raise PostingInvalidError("revision mulai dari 1")
    if not 2 <= len(request.lines) <= MAX_LINES:
        raise PostingInvalidError("jurnal berisi 2 sampai 500 baris")
    lines = tuple(replace(line, debit=money(line.debit), credit=money(line.credit)) for line in request.lines)
    for line in lines:
        one_side = (line.debit > ZERO and line.credit == ZERO) or (line.credit > ZERO and line.debit == ZERO)
        if not one_side:
            raise PostingInvalidError("setiap baris hanya debit atau hanya kredit, bernilai positif")
    if sum((line.debit for line in lines), ZERO) != sum((line.credit for line in lines), ZERO):
        raise PostingInvalidError("total debit dan kredit tidak sama")
    _check_pairs(lines)
    return lines


def _check_pairs(lines: tuple[PostingLine, ...]) -> None:
    pairs = {line.pair for line in lines}
    if pairs == {None}:
        return
    if None in pairs:
        raise PostingInvalidError("nomor pasangan dipakai di semua baris atau tidak sama sekali")
    balance: dict[int | None, Decimal] = {}
    for line in lines:
        if line.pair is not None and not 1 <= line.pair <= MAX_LINES:
            raise PostingInvalidError("nomor pasangan 1 sampai 500")
        balance[line.pair] = balance.get(line.pair, ZERO) + line.debit - line.credit
    if any(value != ZERO for value in balance.values()):
        raise PostingInvalidError("setiap pasangan wajib seimbang")


def _content_hash(request: PostingRequest, resolved: list[tuple[str, PostingLine]]) -> str:
    content = {
        "date": request.entry_date.isoformat(),
        "outlet": request.outlet_id,
        "memo": request.memo[:MEMO_LIMIT],
        "lines": [[account, line.outlet_id, line.party_type, line.party_id, f"{line.debit:.2f}", f"{line.credit:.2f}", line.pair] for account, line in resolved],
    }
    return hashlib.sha256(json.dumps(content, separators=(",", ":"), sort_keys=True).encode()).hexdigest()


def open_date(db: Session, wanted: date) -> date:
    """Tanggal itu sendiri bila bulannya terbuka; bila tertutup, tanggal 1 bulan terbuka pertama sesudahnya (rancangan 8.3)."""
    month = wanted.replace(day=1)
    closed = [row.month_start for row in db.execute(CLOSED_MONTHS, {"from_month": month})]
    if not closed or closed[0] != month:
        return wanted
    for closed_month in closed:
        if closed_month != month:
            return month
        month = date(month.year + month.month // 12, month.month % 12 + 1, 1)
    return month


def _insert(db: Session, *, request: PostingRequest, resolved: list[tuple[str, PostingLine]], reverses: str | None, content_hash: str) -> str:
    entry_date = open_date(db, request.entry_date)
    entry_id = str(
        db.execute(
            INSERT_ENTRY,
            {
                "outlet": request.outlet_id,
                "type": request.source_type,
                "source": request.source_id,
                "revision": request.revision,
                "reverses": reverses,
                "account": request.created_by_account_id,
                "entry_date": entry_date,
                "original_date": request.entry_date if entry_date != request.entry_date else None,
                "memo": request.memo[:MEMO_LIMIT],
                "hash": content_hash,
            },
        ).scalar_one()
    )
    for number, (account, line) in enumerate(resolved, start=1):
        db.execute(
            INSERT_LINE,
            {
                "entry": entry_id,
                "account": account,
                "outlet": line.outlet_id,
                "party_type": line.party_type,
                "party": line.party_id,
                "debit": line.debit,
                "credit": line.credit,
                "entry_date": entry_date,
                "line": number,
                "pair": line.pair,
            },
        )
    balance_cache.mark_changed(db)
    return entry_id


def _reverse_entry(db: Session, entry_id: str, account_id: str | None, memo: str) -> str:
    entry = db.execute(ENTRY, {"id": entry_id}).one()
    swapped = tuple(
        PostingLine(
            debit=row.credit,
            credit=row.debit,
            account_id=str(row.account_id),
            outlet_id=row.outlet_id and str(row.outlet_id),
            party_type=row.party_type,
            party_id=row.party_id and str(row.party_id),
            pair=row.pair_number,
        )
        for row in db.execute(ENTRY_LINES, {"id": entry_id})
    )
    request = PostingRequest(
        entry.source_type,
        str(entry.source_id) if entry.source_id else entry_id,
        entry.revision,
        entry.entry_date,
        swapped,
        str(entry.outlet_id) if entry.outlet_id else None,
        memo or f"Pembalikan: {entry.memo}",
        account_id,
    )
    resolved = [(line.account_id or "", line) for line in swapped]
    return _insert(db, request=request, resolved=resolved, reverses=entry_id, content_hash=_content_hash(request, resolved))


def post(db: Session, request: PostingRequest) -> str:
    """Menulis jurnal revisi ini (atau mengembalikan yang sudah ada bila isinya sama); revisi aktif yang lebih lama dibalik lebih dulu."""
    lines = _checked(request)
    resolved = _resolved(db, lines, manual=request.source_type == MANUAL)
    content_hash = _content_hash(request, resolved)
    existing = db.execute(EXISTING, {"type": request.source_type, "source": request.source_id, "revision": request.revision}).first()
    if existing is not None:
        if existing.content_hash != content_hash:
            raise DomainError(messages.POSTING_CONFLICT, CONFLICT, "POSTING_CONFLICT")
        return str(existing.id)
    for active in db.execute(ACTIVE, {"type": request.source_type, "source": request.source_id}).all():
        if active.revision > request.revision:
            raise DomainError(messages.POSTING_CONFLICT, CONFLICT, "POSTING_STALE_REVISION")
        _reverse_entry(db, str(active.id), request.created_by_account_id, "")
    return _insert(db, request=request, resolved=resolved, reverses=None, content_hash=content_hash)


def reverse(db: Session, *, source_type: str, source_id: str, account_id: str | None = None, memo: str = "") -> list[str]:
    """Membalik semua jurnal aktif satu dokumen (dokumen dibatalkan); dokumen tanpa jurnal aktif tidak diapa-apakan."""
    return [_reverse_entry(db, str(active.id), account_id, memo) for active in db.execute(ACTIVE, {"type": source_type, "source": source_id}).all()]


def reverse_entry(db: Session, *, entry_id: str, account_id: str | None, memo: str = "") -> str:
    """Membalik satu jurnal (jurnal manual yang salah); jurnal yang sudah dibalik atau jurnal balik tidak bisa dibalik lagi."""
    entry = db.execute(ENTRY, {"id": entry_id}).first()
    if entry is None:
        raise DomainError(messages.NOT_FOUND, 404, "JOURNAL_NOT_FOUND")
    if db.execute(IS_REVERSED, {"id": entry_id}).first() is not None:
        raise DomainError(messages.JOURNAL_ALREADY_REVERSED, CONFLICT, "JOURNAL_ALREADY_REVERSED")
    return _reverse_entry(db, entry_id, account_id, memo)


def post_latest(db: Session, request: PostingRequest) -> bool:
    """Untuk dokumen yang disusun ulang mesin (jurnal harian): menulis revisi baru hanya bila isinya berbeda dari jurnal aktif.

    Revisi di permintaan diabaikan dan dihitung dari riwayat dokumen. Tanpa baris (hari itu tidak ada lagi angkanya), jurnal aktifnya
    dibalik. Mengembalikan True bila ada jurnal yang ditulis.
    """
    latest = db.execute(LATEST, {"type": request.source_type, "source": request.source_id}).one()
    if not request.lines:
        return bool(reverse(db, source_type=request.source_type, source_id=request.source_id, account_id=request.created_by_account_id))
    lines = _checked(replace(request, revision=1))
    resolved = _resolved(db, lines, manual=request.source_type == MANUAL)
    if latest.active_hash == _content_hash(request, resolved):
        return False
    post(db, replace(request, revision=(latest.last_revision or 0) + 1))
    return True
