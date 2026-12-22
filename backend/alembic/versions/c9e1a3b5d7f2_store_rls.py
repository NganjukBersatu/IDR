"""toko: Row Level Security dan role aplikasi bukan pemilik (tahap 1 langkah 1c)

Revision ID: c9e1a3b5d7f2
Revises: b8d0f2a4c6e1
Create Date: 2026-11-30 12:00:00.000000

Aplikasi berjalan sebagai app_runtime: bukan pemilik tabel, tanpa BYPASSRLS, hanya baca-tulis data. Setiap tabel data hanya
memperlihatkan dan menerima baris toko konteks transaksi (app.store_id); tanpa konteks, tidak ada baris yang terlihat atau tertulis.
Pemilik (migrasi, pra_deploy, penyiapan demo) tidak terkena RLS karena RLS tidak dipaksa untuk pemilik (aturan 24.3.2).
Tabel baru tidak otomatis bisa dipakai aplikasi: migrasi yang membuatnya wajib menambah store_id, RLS, dan hak app_runtime
sendiri, dan migration_check.store_guard menggagalkan deploy bila ada yang terlewat. Role berlaku untuk seluruh server database, jadi turun versi hanya mencabut hak dan kebijakan di skema ini, tidak menghapus role.
"""
from collections.abc import Sequence

from sqlalchemy import text

from alembic import op

revision: str = 'c9e1a3b5d7f2'
down_revision: str | Sequence[str] | None = 'b8d0f2a4c6e1'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TIMEOUTS = ("SET LOCAL lock_timeout = '1s'", "SET LOCAL statement_timeout = '180s'")
ROLE = "app_runtime"
POLICY = "store_isolation"
# Tabel sistem yang tidak boleh diubah aplikasi; stores hanya dibaca untuk menentukan konteks toko.
SYSTEM_TABLES = ("alembic_version", "alembic_version_v2", "demo_state")
OWN_STORE = "store_id = current_setting('app.store_id', true)"

CREATE_ROLE = f"""
DO $$ BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{ROLE}') THEN
        CREATE ROLE {ROLE} NOLOGIN NOBYPASSRLS;
    END IF;
END $$;
"""
DATA_TABLES = text(
    "SELECT c.table_name FROM information_schema.columns c JOIN pg_tables t ON t.schemaname = c.table_schema AND t.tablename = c.table_name "
    "WHERE c.table_schema = current_schema() AND c.column_name = 'store_id' ORDER BY 1"
)
SYSTEM_PRESENT = text("SELECT tablename FROM pg_tables WHERE schemaname = current_schema() AND tablename = ANY(:names)")


def _schema() -> str:
    return op.get_bind().scalar(text("SELECT quote_ident(current_schema())"))


def _tables() -> list[str]:
    return list(op.get_bind().scalars(DATA_TABLES))


def upgrade() -> None:
    for statement in TIMEOUTS:
        op.execute(statement)
    schema = _schema()
    op.execute(CREATE_ROLE)
    # Pemilik koneksi berpindah ke role aplikasi lewat SET ROLE, jadi ia harus menjadi anggotanya.
    op.execute(f"GRANT {ROLE} TO CURRENT_USER")
    op.execute(f"GRANT USAGE ON SCHEMA {schema} TO {ROLE}")
    op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA {schema} TO {ROLE}")
    op.execute(f"GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA {schema} TO {ROLE}")
    op.execute(f"REVOKE INSERT, UPDATE, DELETE ON stores FROM {ROLE}")
    for table in op.get_bind().scalars(SYSTEM_PRESENT, {"names": list(SYSTEM_TABLES)}):
        op.execute(f'REVOKE ALL ON "{table}" FROM {ROLE}')
    for table in _tables():
        op.execute(f'ALTER TABLE "{table}" ENABLE ROW LEVEL SECURITY')
        op.execute(f'DROP POLICY IF EXISTS {POLICY} ON "{table}"')
        op.execute(f'CREATE POLICY {POLICY} ON "{table}" TO {ROLE} USING ({OWN_STORE}) WITH CHECK ({OWN_STORE})')


def downgrade() -> None:
    for statement in TIMEOUTS:
        op.execute(statement)
    schema = _schema()
    for table in _tables():
        op.execute(f'DROP POLICY IF EXISTS {POLICY} ON "{table}"')
        op.execute(f'ALTER TABLE "{table}" DISABLE ROW LEVEL SECURITY')
    op.execute(f"REVOKE ALL ON ALL TABLES IN SCHEMA {schema} FROM {ROLE}")
    op.execute(f"REVOKE ALL ON ALL SEQUENCES IN SCHEMA {schema} FROM {ROLE}")
    op.execute(f"REVOKE USAGE ON SCHEMA {schema} FROM {ROLE}")
