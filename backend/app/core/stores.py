"""Toko pemilik setiap baris: konteks toko dipasang per transaksi sebagai app.store_id, lalu dibaca nilai bawaan kolom store_id dan RLS.

Toko sebuah permintaan dikenali dari host-nya (StoreContext) dan dibawa ContextVar sampai ke setiap transaksi. Tanpa konteks (skrip,
pekerjaan latar), transaksi memakai satu-satunya toko di skema yang sedang dibaca; bila toko di skema itu lebih dari satu, konteks
dikosongkan sehingga RLS tidak memperlihatkan atau menerima baris apa pun, bukan menebak tokonya.

Mesin aplikasi berjalan sebagai role app_runtime (bukan pemilik tabel), sehingga Row Level Security membatasi setiap baca dan tulis
ke toko konteksnya; koneksi pemilik (migrasi, penyiapan demo) tidak memakai modul ini.
"""
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass

from sqlalchemy import Engine, event, text
from sqlalchemy.engine import URL, Connection, make_url

from app.core.demo import state as demo_state

# Dibuat migrasi c9e1a3b5d7f2_store_rls; tanpa role ini koneksi aplikasi ditolak, jadi database wajib sudah dimigrasi.
RUNTIME_ROLE = "app_runtime"
ACTIVE = "active"

BIND = "SELECT set_config('app.store_id', %(store)s, true)"
BIND_SOLE = "SELECT set_config('app.store_id', coalesce((SELECT min(id) FROM stores HAVING count(*) = 1), ''), true)"
BY_HOST = text("SELECT s.id, s.status FROM store_domains d JOIN stores s ON s.id = d.store_id WHERE d.host = :host")
# Dua baris cukup untuk tahu apakah tokonya tunggal.
FIRST_TWO = text("SELECT id, status FROM stores ORDER BY created_at, id LIMIT 2")

_current: ContextVar[str | None] = ContextVar("store_id", default=None)


@dataclass(frozen=True)
class Store:
    id: str
    status: str

    @property
    def active(self) -> bool:
        return self.status == ACTIVE


def current() -> str | None:
    return _current.get()


@contextmanager
def using(store_id: str) -> Iterator[None]:
    """Semua transaksi di dalam blok ini milik toko itu; dipakai StoreContext dan pekerjaan yang berjalan per toko."""
    token = _current.set(store_id)
    try:
        yield
    finally:
        _current.reset(token)


def for_host(conn: Connection, host: str) -> Store | None:
    """Toko pemilik host itu; host yang tidak terdaftar hanya diterima selama database berisi satu toko (deploy satu toko)."""
    found = conn.execute(BY_HOST, {"host": host}).first()
    if found is not None:
        return Store(found.id, found.status)
    stores = conn.execute(FIRST_TWO).all()
    return Store(stores[0].id, stores[0].status) if len(stores) == 1 else None


def runtime_url(owner_url: str, password: str) -> URL:
    """Alamat database yang sama dengan kredensial role aplikasi, untuk mesin aplikasi."""
    return make_url(owner_url).set(username=RUNTIME_ROLE, password=password)


def bind_sole(conn: Connection) -> None:
    """Untuk koneksi di luar mesin aplikasi (misalnya penyiapan demo); dipanggil setelah search_path transaksi itu dipasang."""
    conn.exec_driver_sql(BIND_SOLE)


def install(engine: Engine, *, switch_role: bool) -> None:
    """Dipasang setelah pengarah demo, sehingga toko dibaca dari skema yang sudah dipilih transaksi itu.

    switch_role hanya untuk pengembangan lokal tanpa APP_DB_PASSWORD: koneksi pemilik berpindah ke role aplikasi dengan SET ROLE,
    yang bisa dibalik RESET ROLE, jadi tidak pernah dipakai di produksi.
    """
    if switch_role:

        @event.listens_for(engine, "connect")
        def _runtime_role(dbapi_connection, _record) -> None:
            with dbapi_connection.cursor() as cursor:
                cursor.execute(f"SET ROLE {RUNTIME_ROLE}")
            # SET ROLE di luar transaksi eksplisit tetap membuka transaksi di driver; ditutup supaya koneksi kembali bersih ke pool.
            dbapi_connection.commit()

    @event.listens_for(engine, "begin")
    def _bind(conn: Connection) -> None:
        store = _current.get()
        # shortcut: demo masih satu skema untuk seluruh deploy, jadi selama demo aktif semua toko membaca toko demo; diganti toko demo per toko (rancangan 4.8) sebelum toko kedua masuk.
        if store is None or demo_state.is_active():
            bind_sole(conn)
            return
        conn.exec_driver_sql(BIND, {"store": store})
