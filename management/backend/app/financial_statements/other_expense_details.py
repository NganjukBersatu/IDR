"""Rincian per keterangan untuk akun Beban Operasional Lain, supaya isinya terlihat tanpa mengubah kategori."""

from datetime import date

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.financial_statements.schemas import ExpenseDetail

DETAIL_LIMIT = 50

# Jurnal pembalik dihitung ke keterangan jurnal aslinya, sehingga pengeluaran yang dibatalkan hilang dari rincian.
DETAILS = text(
    "SELECT coalesce(o.memo, e.memo) AS memo, sum(l.debit - l.credit) AS amount, count(DISTINCT coalesce(o.id, e.id)) AS entries "
    "FROM journal_lines l JOIN journal_entries e ON e.id = l.entry_id LEFT JOIN journal_entries o ON o.id = e.reverses_entry_id "
    "JOIN ledger_accounts a ON a.id = l.account_id "
    "WHERE l.business_id = mgmt_business() AND a.system_key = 'other_operating_expense' "
    "AND l.entry_date >= :start AND l.entry_date < :end AND (CAST(:outlet AS uuid) IS NULL OR l.outlet_id = CAST(:outlet AS uuid)) "
    "GROUP BY coalesce(o.memo, e.memo) HAVING sum(l.debit - l.credit) <> 0 ORDER BY amount DESC, memo LIMIT :limit"
)


def other_expense_details(db: Session, *, start: date, end: date, outlet_id: str | None) -> list[ExpenseDetail]:
    rows = db.execute(DETAILS, {"start": start, "end": end, "outlet": outlet_id, "limit": DETAIL_LIMIT})
    return [ExpenseDetail(memo=row.memo, amount=row.amount, entries=int(row.entries)) for row in rows]
