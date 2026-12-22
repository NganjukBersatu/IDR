"""toko: kunci, indeks, dan foreign key menyertakan toko (tahap 1 langkah 1b)

Revision ID: b8d0f2a4c6e1
Revises: a7c9e1b3d5f0
Create Date: 2026-11-30 10:00:00.000000

Semua dibaca dari katalog skema yang sedang dimigrasi (data asli, demo, atau seed), lalu diubah dengan aturan yang sama:
setiap unik dan primary key selain id diawali store_id, setiap indeks btree diawali store_id, setiap tabel ber-id mendapat
UNIQUE (store_id, id), setiap tabel menunjuk stores, dan setiap foreign key menjadi (store_id, kolom) -> induk (store_id, id)
sehingga baris satu toko tidak bisa menunjuk baris toko lain walau ID-nya diketahui. Indeks GIN (pencarian) tidak diubah.
"""
import re
from collections.abc import Sequence

from sqlalchemy import text

from alembic import op

revision: str = 'b8d0f2a4c6e1'
down_revision: str | Sequence[str] | None = 'a7c9e1b3d5f0'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TIMEOUTS = ("SET LOCAL lock_timeout = '1s'", "SET LOCAL statement_timeout = '180s'")
STORE = "store_id"
NAME_LIMIT = 63
# ON DELETE SET NULL (kolom) baru ada sejak PostgreSQL 15.
MIN_SERVER_VERSION = 150000

DATA_TABLES = text(
    "SELECT c.table_name FROM information_schema.columns c JOIN pg_tables t ON t.schemaname = c.table_schema AND t.tablename = c.table_name "
    "WHERE c.table_schema = current_schema() AND c.column_name = 'store_id' ORDER BY 1"
)
FOREIGN_KEYS = text(
    "SELECT r.relname AS tbl, c.conname AS name, pg_get_constraintdef(c.oid) AS definition FROM pg_constraint c "
    "JOIN pg_class r ON r.oid = c.conrelid WHERE c.contype = 'f' AND c.connamespace = current_schema()::regnamespace "
    "AND r.relname = ANY(:tables) AND c.conname NOT LIKE 'fk\\_%\\_store\\_id\\_stores' ORDER BY 1, 2"
)
KEYS = text(
    "SELECT r.relname AS tbl, c.conname AS name, c.contype AS kind, pg_get_constraintdef(c.oid) AS definition FROM pg_constraint c "
    "JOIN pg_class r ON r.oid = c.conrelid WHERE c.contype IN ('p', 'u') AND c.connamespace = current_schema()::regnamespace "
    "AND r.relname = ANY(:tables) ORDER BY 1, 2"
)
# Indeks btree lepas (bukan pendukung primary key atau constraint unik), termasuk indeks unik parsial dan indeks ekspresi.
LOOSE_INDEXES = text(
    "SELECT r.relname AS tbl, i.relname AS name, pg_get_indexdef(x.indexrelid) AS definition FROM pg_index x "
    "JOIN pg_class i ON i.oid = x.indexrelid JOIN pg_class r ON r.oid = x.indrelid JOIN pg_am am ON am.oid = i.relam "
    "WHERE r.relnamespace = current_schema()::regnamespace AND r.relname = ANY(:tables) AND am.amname = 'btree' "
    "AND NOT EXISTS (SELECT 1 FROM pg_constraint c WHERE c.conindid = x.indexrelid) ORDER BY 1, 2"
)
FOREIGN_KEY = re.compile(r"^FOREIGN KEY \((\w+)\) REFERENCES (\S+)\(id\)(.*)$")
STORE_FOREIGN_KEY = re.compile(r"^FOREIGN KEY \(store_id, (\w+)\) REFERENCES (\S+)\(store_id, id\)(.*)$")


def _rows(query, tables: list[str]):
    return op.get_bind().execute(query, {"tables": tables}).mappings().all()


def _tables() -> list[str]:
    return list(op.get_bind().scalars(DATA_TABLES))


def _name(*parts: str) -> str:
    name = "_".join(parts)
    if len(name) > NAME_LIMIT:
        raise RuntimeError(f"nama constraint melebihi {NAME_LIMIT} karakter: {name}")
    return name


def _with_store(definition: str) -> str:
    """'UNIQUE (a, b)' atau 'CREATE ... USING btree (a)' menjadi bentuk yang diawali store_id; yang sudah diawali store_id dibiarkan."""
    head, opening, rest = definition.partition("(")
    if not opening or rest.startswith(f"{STORE},") or rest.startswith(f"{STORE})"):
        return definition
    return f"{head}({STORE}, {rest}"


def _without_store(definition: str) -> str:
    return definition.replace(f"({STORE}, ", "(", 1)


def upgrade() -> None:
    version = op.get_bind().scalar(text("SELECT current_setting('server_version_num')::int"))
    if version < MIN_SERVER_VERSION:
        raise RuntimeError(f"PostgreSQL {version} terlalu lama: migrasi toko butuh PostgreSQL 15 atau lebih baru")
    for statement in TIMEOUTS:
        op.execute(statement)
    tables = _tables()
    foreign_keys = _rows(FOREIGN_KEYS, tables)
    # Foreign key dilepas dulu, karena kunci yang dirujuknya ikut dibangun ulang.
    for row in foreign_keys:
        op.execute(f'ALTER TABLE "{row["tbl"]}" DROP CONSTRAINT "{row["name"]}"')
    for row in _rows(KEYS, tables):
        if row["kind"] == "p" and row["definition"] == "PRIMARY KEY (id)":
            continue
        op.execute(f'ALTER TABLE "{row["tbl"]}" DROP CONSTRAINT "{row["name"]}"')
        op.execute(f'ALTER TABLE "{row["tbl"]}" ADD CONSTRAINT "{row["name"]}" {_with_store(row["definition"])}')
    for row in _rows(LOOSE_INDEXES, tables):
        rebuilt = _with_store(row["definition"])
        if rebuilt != row["definition"]:
            op.execute(f'DROP INDEX "{row["name"]}"')
            op.execute(rebuilt)
    for row in _rows(KEYS, tables):
        if row["kind"] == "p" and row["definition"] == "PRIMARY KEY (id)":
            op.execute(f'ALTER TABLE "{row["tbl"]}" ADD CONSTRAINT {_name("unique", row["tbl"], "store_id_id")} UNIQUE (store_id, id)')
    for table in tables:
        constraint = _name("fk", table, "store_id_stores")
        op.execute(f'ALTER TABLE "{table}" ADD CONSTRAINT {constraint} FOREIGN KEY (store_id) REFERENCES stores (id) ON DELETE RESTRICT')
    for row in foreign_keys:
        found = FOREIGN_KEY.match(row["definition"])
        if found is None:
            raise RuntimeError(f"bentuk foreign key tidak dikenal: {row['tbl']}.{row['name']} {row['definition']}")
        column, parent, tail = found.groups()
        # SET NULL hanya mengosongkan kolom rujukannya, karena store_id wajib terisi.
        tail = tail.replace("ON DELETE SET NULL", f"ON DELETE SET NULL ({column})")
        op.execute(
            f'ALTER TABLE "{row["tbl"]}" ADD CONSTRAINT "{row["name"]}" FOREIGN KEY (store_id, {column}) REFERENCES {parent}(store_id, id){tail}'
        )


def downgrade() -> None:
    for statement in TIMEOUTS:
        op.execute(statement)
    tables = _tables()
    foreign_keys = _rows(FOREIGN_KEYS, tables)
    for row in foreign_keys:
        op.execute(f'ALTER TABLE "{row["tbl"]}" DROP CONSTRAINT "{row["name"]}"')
    for table in tables:
        op.execute(f'ALTER TABLE "{table}" DROP CONSTRAINT IF EXISTS {_name("fk", table, "store_id_stores")}')
        op.execute(f'ALTER TABLE "{table}" DROP CONSTRAINT IF EXISTS {_name("unique", table, "store_id_id")}')
    for row in _rows(KEYS, tables):
        plain = _without_store(row["definition"])
        if plain != row["definition"]:
            op.execute(f'ALTER TABLE "{row["tbl"]}" DROP CONSTRAINT "{row["name"]}"')
            op.execute(f'ALTER TABLE "{row["tbl"]}" ADD CONSTRAINT "{row["name"]}" {plain}')
    for row in _rows(LOOSE_INDEXES, tables):
        plain = _without_store(row["definition"])
        if plain != row["definition"]:
            op.execute(f'DROP INDEX "{row["name"]}"')
            op.execute(plain)
    for row in foreign_keys:
        found = STORE_FOREIGN_KEY.match(row["definition"])
        if found is None:
            raise RuntimeError(f"bentuk foreign key tidak dikenal: {row['tbl']}.{row['name']} {row['definition']}")
        column, parent, tail = found.groups()
        tail = tail.replace(f"ON DELETE SET NULL ({column})", "ON DELETE SET NULL")
        op.execute(f'ALTER TABLE "{row["tbl"]}" ADD CONSTRAINT "{row["name"]}" FOREIGN KEY ({column}) REFERENCES {parent}(id){tail}')
