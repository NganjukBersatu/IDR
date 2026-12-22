"""peran: akses penuh menjadi sifat peran, bukan ID tetap (multi-toko)

Revision ID: e2a4c6e8f0b3
Revises: d1f3b5c7e9a2
Create Date: 2026-11-30 16:00:00.000000

Sebelumnya akses penuh dikenali dari ID peran 'owner' dan 'admin'; ID unik di seluruh database, jadi hanya satu toko yang bisa
memiliki peran itu. Kolom full_access membuat setiap toko bisa punya peran pemilik sendiri dengan ID acak; peran lama ber-ID
'owner' dan 'admin' diisi true supaya perilakunya tetap. Kolom bernilai bawaan konstan, jadi tabel tidak ditulis ulang.
"""
from collections.abc import Sequence

from alembic import op

revision: str = 'e2a4c6e8f0b3'
down_revision: str | Sequence[str] | None = 'd1f3b5c7e9a2'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TIMEOUTS = ("SET LOCAL lock_timeout = '1s'", "SET LOCAL statement_timeout = '180s'")


def upgrade() -> None:
    for statement in TIMEOUTS:
        op.execute(statement)
    op.execute("ALTER TABLE roles ADD COLUMN IF NOT EXISTS full_access BOOLEAN NOT NULL DEFAULT false")
    op.execute("UPDATE roles SET full_access = true WHERE id IN ('owner', 'admin') AND NOT full_access")


def downgrade() -> None:
    for statement in TIMEOUTS:
        op.execute(statement)
    op.execute("ALTER TABLE roles DROP COLUMN IF EXISTS full_access")
