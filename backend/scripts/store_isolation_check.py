"""Uji isolasi antartoko (aturan 24.6.4): membuktikan toko satu tidak bisa membaca atau menulis data toko lain lewat database.

    python scripts/store_isolation_check.py

Dijalankan terhadap DATABASE_URL yang sudah berisi data satu toko (misalnya salinan data lokal). Seluruh uji berjalan di dalam satu
transaksi yang selalu dibatalkan di akhir, jadi toko uji dan baris uji tidak pernah tersimpan. Keluar dengan kode 1 bila ada yang bocor.
"""
import sys
from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Connection
from sqlalchemy.exc import DBAPIError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.migration_check import STORE_SYSTEM_TABLES  # noqa: E402
from app.core.settings import settings  # noqa: E402
from app.core.stores import RUNTIME_ROLE, runtime_url  # noqa: E402

PROBE_SLUG = "isolasiuji"
# Tabel kecil dengan kolom wajib sedikit, dipakai untuk uji tulis nyata; isinya tidak penting karena transaksinya dibatalkan.
WRITE_PROBE = "INSERT INTO units (id, name, store_id) VALUES (gen_random_uuid()::text, :name, :store)"

DATA_TABLES = text(
    "SELECT c.table_name FROM information_schema.columns c JOIN pg_tables t ON t.schemaname = c.table_schema AND t.tablename = c.table_name "
    "WHERE c.table_schema = :schema AND c.column_name = 'store_id' AND NOT c.table_name = ANY(:system) ORDER BY 1"
)
UNPROTECTED = text(
    "SELECT c.relname FROM pg_class c WHERE c.relnamespace = to_regnamespace(:schema) AND c.relname = ANY(:tables) "
    "AND (NOT c.relrowsecurity OR NOT EXISTS (SELECT 1 FROM pg_policy p WHERE p.polrelid = c.oid AND p.polname = 'store_isolation'))"
)
# Skema data asli selalu diperiksa; skema demo ikut bila sedang ada.
SCHEMAS = text("SELECT nspname FROM pg_namespace WHERE nspname IN ('public', 'demo') ORDER BY nspname = 'demo', nspname")
CROSS_REFERENCE = "INSERT INTO menu_outlet_unavailable (menu_item_id, outlet_id) VALUES (:menu, :outlet)"


class Leak(Exception):
    """Satu bukti isolasi gagal."""


def _as_store(conn: Connection, store_id: str | None) -> None:
    conn.execute(text("SELECT set_config('app.store_id', :store, true)"), {"store": store_id or ""})


def _refused(conn: Connection, statement: str, values: dict) -> bool:
    """Benar bila database menolak pernyataan itu; savepoint menjaga transaksi uji tetap bisa dilanjutkan."""
    savepoint = conn.begin_nested()
    try:
        conn.execute(text(statement), values)
    except DBAPIError:
        savepoint.rollback()
        return True
    savepoint.rollback()
    return False


def check(conn: Connection) -> list[str]:
    checked: list[str] = []
    for schema in conn.scalars(SCHEMAS):
        listed = list(conn.scalars(DATA_TABLES, {"schema": schema, "system": list(STORE_SYSTEM_TABLES)}))
        unprotected = list(conn.scalars(UNPROTECTED, {"schema": schema, "tables": listed}))
        if unprotected:
            raise Leak(f"tabel {schema} tanpa RLS atau kebijakan store_isolation: {', '.join(unprotected)}")
    tables = list(conn.scalars(DATA_TABLES, {"schema": "public", "system": list(STORE_SYSTEM_TABLES)}))
    role = conn.execute(text("SELECT rolsuper, rolbypassrls FROM pg_roles WHERE rolname = :role"), {"role": RUNTIME_ROLE}).one()
    if role.rolsuper or role.rolbypassrls:
        raise Leak(f"{RUNTIME_ROLE} bisa melewati RLS")
    checked.append(f"{len(tables)} tabel data memakai RLS dan kebijakan store_isolation; {RUNTIME_ROLE} tidak bisa melewati RLS")

    owner = conn.scalar(text("SELECT id FROM stores ORDER BY created_at, id LIMIT 1"))
    if owner is None:
        raise Leak("database belum punya toko; jalankan migrasi dulu")
    filled = {table: conn.scalar(text(f'SELECT count(*) FROM "{table}"')) for table in tables}
    if not any(filled.values()):
        raise Leak("toko pemilik tidak punya data; uji butuh salinan data yang berisi")
    foreign_menu = conn.scalar(text("SELECT id FROM menu_items LIMIT 1"))
    foreign_outlet = conn.scalar(text("SELECT id FROM outlets LIMIT 1"))
    probe = conn.scalar(text("INSERT INTO stores (slug, name) VALUES (:slug, 'Toko Uji Isolasi') RETURNING id"), {"slug": PROBE_SLUG})

    conn.execute(text(f"SET LOCAL ROLE {RUNTIME_ROLE}"))
    _as_store(conn, probe)
    seen = {table: conn.scalar(text(f'SELECT count(*) FROM "{table}"')) for table in tables}
    leaking = [f"{table} ({count})" for table, count in seen.items() if count]
    if leaking:
        raise Leak(f"toko uji melihat baris toko lain: {', '.join(leaking)}")
    checked.append(f"toko lain melihat 0 baris di semua tabel, padahal pemilik punya {sum(filled.values())} baris")

    if not _refused(conn, WRITE_PROBE, {"name": "baris-curian", "store": owner}):
        raise Leak("toko uji bisa menulis baris atas nama toko lain")
    if _refused(conn, WRITE_PROBE, {"name": "baris-sendiri", "store": probe}):
        raise Leak("toko uji tidak bisa menulis baris miliknya sendiri, jadi uji penolakan di atas tidak bermakna")
    checked.append("menulis atas nama toko lain ditolak; menulis untuk toko sendiri diterima")

    if foreign_menu is not None and foreign_outlet is not None:
        if not _refused(conn, CROSS_REFERENCE, {"menu": foreign_menu, "outlet": foreign_outlet}):
            raise Leak("toko uji bisa membuat baris yang menunjuk menu dan cabang toko lain")
        checked.append("baris yang menunjuk menu dan cabang toko lain ditolak foreign key komposit")

    changed = sum(conn.execute(text(f'UPDATE "{table}" SET store_id = store_id')).rowcount for table in tables if filled[table])
    removed = sum(conn.execute(text(f'DELETE FROM "{table}"')).rowcount for table in tables if filled[table])
    if changed or removed:
        raise Leak(f"toko uji mengubah {changed} dan menghapus {removed} baris toko lain")
    checked.append("mengubah dan menghapus baris toko lain mengenai 0 baris")

    if not _refused(conn, "UPDATE stores SET name = 'diubah' WHERE id = :store", {"store": owner}):
        raise Leak(f"{RUNTIME_ROLE} bisa mengubah daftar toko")
    checked.append("daftar toko tidak bisa diubah aplikasi")

    _as_store(conn, None)
    blind = sum(conn.scalar(text(f'SELECT count(*) FROM "{table}"')) for table in tables)
    if blind or not _refused(conn, "INSERT INTO units (id, name) VALUES (gen_random_uuid()::text, 'tanpa-toko')", {}):
        raise Leak("tanpa konteks toko masih ada baris yang terlihat atau tertulis")
    checked.append("tanpa konteks toko tidak ada baris yang terlihat atau tertulis")
    return checked


def escape_check() -> str:
    """Lewat koneksi role aplikasi sesungguhnya: RESET ROLE tidak boleh mengembalikan hak pemilik, dan pindah ke role pemilik ditolak."""
    if not settings.app_db_password:
        raise Leak("APP_DB_PASSWORD kosong, jadi aplikasi memakai SET ROLE dari pemilik dan RESET ROLE melewati RLS")
    with create_engine(settings.database_url).connect() as owner_conn:
        owner = owner_conn.scalar(text("SELECT current_user"))
    with create_engine(runtime_url(settings.database_url, settings.app_db_password)).connect() as conn:
        transaction = conn.begin()
        try:
            conn.execute(text("RESET ROLE"))
            if conn.scalar(text("SELECT current_user")) != RUNTIME_ROLE:
                raise Leak("RESET ROLE mengubah role koneksi aplikasi")
            seen = conn.scalar(text("SELECT count(*) FROM orders"))
            if seen:
                raise Leak(f"setelah RESET ROLE, koneksi aplikasi tanpa toko melihat {seen} pesanan")
            if not _refused(conn, f'SET ROLE "{owner}"', {}):
                raise Leak(f"koneksi aplikasi bisa berpindah ke role pemilik {owner}")
        finally:
            transaction.rollback()
    return f"koneksi {RUNTIME_ROLE} tidak bisa kembali ke pemilik: RESET ROLE tetap {RUNTIME_ROLE}, SET ROLE ke {owner} ditolak"


def main() -> int:
    engine = create_engine(settings.database_url)
    with engine.connect() as conn:
        transaction = conn.begin()
        try:
            for line in check(conn):
                print(f"LOLOS  {line}")
            print(f"LOLOS  {escape_check()}")
        except Leak as leak:
            print(f"BOCOR  {leak}")
            return 1
        finally:
            transaction.rollback()
    print("Isolasi antartoko terbukti; semua perubahan uji dibatalkan.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
