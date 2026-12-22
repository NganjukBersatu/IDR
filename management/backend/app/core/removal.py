"""Hapus permanen data master yang salah ketik: hanya data yang belum dirujuk catatan lain, dan foreign key di database yang menjadi wasitnya."""

from collections.abc import Mapping, Sequence

from psycopg import errors as pg_errors
from sqlalchemy import TextClause
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core import messages
from app.core.errors import CONFLICT, DomainError
from app.core.versioning import stale

Step = tuple[TextClause, Mapping[str, object]]


def remove_unused(db: Session, row: Step, *, before: Sequence[Step] = (), after: Sequence[Step] = ()) -> None:
    """`row` menghapus baris utamanya dengan syarat versi dan RETURNING; `before` dan `after` menghapus bagian miliknya, semuanya dalam satu transaksi."""
    try:
        for statement, values in before:
            db.execute(statement, values)
        removed = db.execute(*row).first()
        for statement, values in after:
            db.execute(statement, values)
    except IntegrityError as error:
        db.rollback()
        # ON DELETE RESTRICT melapor sebagai RestrictViolation, sedangkan rujukan NO ACTION sebagai ForeignKeyViolation.
        if isinstance(error.orig, (pg_errors.ForeignKeyViolation, pg_errors.RestrictViolation)):
            raise DomainError(messages.RECORD_IN_USE, CONFLICT, "RECORD_IN_USE") from error
        raise
    if removed is None:
        db.rollback()
        raise stale()
    db.commit()
