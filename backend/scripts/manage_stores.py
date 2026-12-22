"""Operator platform: membuat toko, memasang alamatnya, dan mengatur status layanannya, dari terminal operator.

    python scripts/manage_stores.py daftar
    python scripts/manage_stores.py buat <slug> "<nama toko>"
    python scripts/manage_stores.py alamat <slug> <host>
    python scripts/manage_stores.py lepas-alamat <host>
    python scripts/manage_stores.py tangguhkan <slug>
    python scripts/manage_stores.py aktifkan <slug>
    python scripts/manage_stores.py warna <slug> <kunci>=<hex> [<kunci>=<hex> ...]
    python scripts/manage_stores.py warna-gelap <slug> <kunci>=<hex> [...]  # pertama kali wajib lengkap 16 kunci
    python scripts/manage_stores.py keterangan <slug> "<keterangan foto toko>"
    python scripts/manage_stores.py management <slug> <aktif|mati>  # tombol, izin, dan jalur Management untuk toko ini
    python scripts/manage_stores.py alamat-management <slug> <https://host|bawaan>  # web Management bertampilan sendiri untuk toko ini
    python scripts/manage_stores.py grup-management <slug> <grup|tanpa>  # toko segrup adalah satu usaha dan bisa ditautkan tanpa akun toko
    python scripts/manage_stores.py fitur <slug> <fitur> <aktif|mati>  # fitur khusus toko ini, misalnya cash_count

Aplikasi tidak bisa melakukan ini: stores dan store_domains hanya-baca bagi role aplikasi, jadi hanya kredensial pemilik database
(DATABASE_URL) yang bisa. Setiap perintah yang menulis menampilkan database tujuan dan baru menulis setelah operator mengetik "ya".
Pemilik pertama toko baru dibuat sesudahnya dengan: python scripts/create_owner.py --tulis --toko <slug>
Setiap tindakan dicatat di operator_events (akun komputer operator, waktu, tindakan, toko) di transaksi yang sama dengan perubahannya.
"""
import getpass
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.engine import Connection, make_url  # noqa: E402
from sqlalchemy.exc import IntegrityError  # noqa: E402

from app.core.settings import settings  # noqa: E402
from app.core.store_modules import KNOWN as KNOWN_MODULES  # noqa: E402
from app.store_brand.reader import COLOR_KEYS, DARK_COLOR_KEYS  # noqa: E402

CONFIRMATION = "ya"
# Sama dengan CHECK di migrasi a7c9e1b3d5f0 dan d1f3b5c7e9a2, supaya kesalahan ketik ditolak dengan pesan jelas sebelum sampai database.
SLUG = re.compile(r"^[a-z][a-z0-9]{1,19}$")
HOST = re.compile(r"^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?(\.[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?)*(:[0-9]{1,5})?$")
MAX_HOST_LENGTH = 253
NAME_LENGTH = (2, 40)
ACTIVE, SUSPENDED = "active", "suspended"
MANAGEMENT_ON, MANAGEMENT_OFF = "aktif", "mati"
# Sama dengan check_stores_management_web_url_format; "bawaan" mengembalikan toko ke alamat bersama (MANAGEMENT_WEB_URL).
MANAGEMENT_URL = re.compile(r"^https?://[a-z0-9]([a-z0-9.-]{0,251}[a-z0-9])?(:[0-9]{1,5})?$")
SHARED_MANAGEMENT_URL = "bawaan"
NO_GROUP = "tanpa"
# Sama dengan CHECK check_stores_color_*_format; isian boleh tanpa tanda pagar dan huruf besar, disimpan dalam bentuk baku.
COLOR = re.compile(r"^#?([0-9A-Fa-f]{6})$")
# Sama dengan check_stores_storefront_caption_format; dibaca pembaca layar sebagai keterangan foto toko.
CAPTION = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 .,-]{1,99}$")

USAGE = __doc__.split("\n\n")[1]


class Refused(Exception):
    """Isian operator tidak bisa dipakai; tidak ada yang ditulis."""


def _store_id(conn: Connection, slug: str) -> str:
    found = conn.scalar(text("SELECT id FROM stores WHERE slug = :slug"), {"slug": slug})
    if found is None:
        raise Refused(f"Toko '{slug}' tidak ada. Lihat daftar dengan: python scripts/manage_stores.py daftar")
    return found


def _confirmed(target: str, plan: str) -> bool:
    print(f"Database: {target}")
    print(f"Akan {plan}.")
    return input(f'Ketik "{CONFIRMATION}" untuk melanjutkan: ').strip().lower() == CONFIRMATION


def show(conn: Connection) -> None:
    rows = conn.execute(
        text(
            "SELECT s.slug, s.name, s.status, "
            "s.management_enabled, s.modules, (SELECT count(*) FROM outlets o WHERE o.store_id = s.id AND o.is_active) AS outlets, "
            "(SELECT string_agg(d.host, ', ' ORDER BY d.host) FROM store_domains d WHERE d.store_id = s.id) AS hosts "
            "FROM stores s ORDER BY s.created_at, s.id"
        )
    ).all()
    if not rows:
        print("Belum ada toko.")
        return
    for row in rows:
        status = "aktif" if row.status == ACTIVE else "ditangguhkan"
        management = "management aktif" if row.management_enabled else "tanpa management"
        print(f"{row.slug:20} {row.name:40} {status:12} {management:17} {row.outlets} cabang aktif | {row.hosts or 'belum ada alamat'} | fitur: {', '.join(row.modules) or 'tidak ada'}")


def tidy_name(name: str) -> str:
    return " ".join(name.split())


def tidy_host(host: str) -> str:
    return host.strip().lower().rstrip(".")


def create(conn: Connection, slug: str, name: str) -> str:
    name = tidy_name(name)
    if not SLUG.fullmatch(slug):
        raise Refused("Slug 2 sampai 20 karakter: huruf kecil dan angka, diawali huruf.")
    if not NAME_LENGTH[0] <= len(name) <= NAME_LENGTH[1]:
        raise Refused(f"Nama toko {NAME_LENGTH[0]} sampai {NAME_LENGTH[1]} karakter.")
    if conn.scalar(text("SELECT 1 FROM stores WHERE slug = :slug"), {"slug": slug}):
        raise Refused(f"Slug '{slug}' sudah dipakai toko lain.")
    return conn.scalar(text("INSERT INTO stores (slug, name) VALUES (:slug, :name) RETURNING id"), {"slug": slug, "name": name})


def attach(conn: Connection, slug: str, host: str) -> None:
    host = tidy_host(host)
    if len(host) > MAX_HOST_LENGTH or not HOST.fullmatch(host):
        raise Refused("Alamat berbentuk nama host saja, misalnya toko.contoh.com (tanpa https:// dan tanpa garis miring).")
    owner = conn.scalar(text("SELECT s.slug FROM store_domains d JOIN stores s ON s.id = d.store_id WHERE d.host = :host"), {"host": host})
    if owner is not None:
        raise Refused(f"Alamat {host} sudah dipakai toko '{owner}'. Lepas dulu dengan: python scripts/manage_stores.py lepas-alamat {host}.")
    conn.execute(text("INSERT INTO store_domains (host, store_id) VALUES (:host, :store)"), {"host": host, "store": _store_id(conn, slug)})


def detach(conn: Connection, host: str) -> None:
    host = tidy_host(host)
    if not conn.execute(text("DELETE FROM store_domains WHERE host = :host"), {"host": host}).rowcount:
        raise Refused(f"Alamat {host} tidak terdaftar.")


def set_status(conn: Connection, slug: str, status: str) -> None:
    conn.execute(text("UPDATE stores SET status = :status WHERE id = :store"), {"status": status, "store": _store_id(conn, slug)})


def set_management(conn: Connection, slug: str, state: str) -> None:
    if state not in (MANAGEMENT_ON, MANAGEMENT_OFF):
        raise Refused(f"Pilihan {MANAGEMENT_ON} atau {MANAGEMENT_OFF}.")
    conn.execute(text("UPDATE stores SET management_enabled = :enabled WHERE id = :store"), {"enabled": state == MANAGEMENT_ON, "store": _store_id(conn, slug)})


def set_management_url(conn: Connection, slug: str, url: str) -> None:
    if url != SHARED_MANAGEMENT_URL and not MANAGEMENT_URL.fullmatch(url):
        raise Refused(f"Alamat berbentuk https://host tanpa jalur, atau {SHARED_MANAGEMENT_URL} untuk alamat bersama.")
    conn.execute(text("UPDATE stores SET management_web_url = :url WHERE id = :store"), {"url": None if url == SHARED_MANAGEMENT_URL else url, "store": _store_id(conn, slug)})


def set_management_group(conn: Connection, slug: str, group: str) -> None:
    if group != NO_GROUP and not SLUG.fullmatch(group):
        raise Refused(f"Nama grup 2 sampai 20 karakter: huruf kecil dan angka diawali huruf, atau {NO_GROUP} untuk mengeluarkan toko dari grup.")
    conn.execute(text("UPDATE stores SET management_group = :group WHERE id = :store"), {"group": None if group == NO_GROUP else group, "store": _store_id(conn, slug)})


def set_module(conn: Connection, slug: str, module: str, state: str) -> None:
    if module not in KNOWN_MODULES:
        raise Refused(f"Fitur '{module}' tidak dikenal. Fitur yang ada: {', '.join(KNOWN_MODULES)}.")
    if state not in (MANAGEMENT_ON, MANAGEMENT_OFF):
        raise Refused(f"Pilihan {MANAGEMENT_ON} atau {MANAGEMENT_OFF}.")
    # Dibuang dulu lalu ditambah, supaya menyalakan dua kali tidak menggandakan isi.
    change = "array_append(array_remove(modules, :module), :module)" if state == MANAGEMENT_ON else "array_remove(modules, :module)"
    conn.execute(text(f"UPDATE stores SET modules = {change} WHERE id = :store"), {"module": module, "store": _store_id(conn, slug)})


def parse_colors(pairs: list[str], keys: tuple[str, ...]) -> dict[str, str]:
    colors: dict[str, str] = {}
    for pair in pairs:
        key, separator, value = pair.partition("=")
        if not separator or key not in keys:
            raise Refused(f"'{pair}' bukan <kunci>=<hex>. Kunci yang ada: {', '.join(keys)}.")
        found = COLOR.fullmatch(value.strip())
        if found is None:
            raise Refused(f"Warna {key} harus enam digit hex, misalnya {key}=1C110D.")
        if key in colors:
            raise Refused(f"Kunci {key} disebut dua kali.")
        colors[key] = f"#{found.group(1).lower()}"
    return colors


def recolor(conn: Connection, slug: str, colors: dict[str, str], prefix: str = "color_") -> None:
    # Kunci sudah dibatasi COLOR_KEYS atau DARK_COLOR_KEYS dan prefix hanya dua nilai tetap, jadi nama kolom aman disusun; nilainya tetap lewat parameter.
    assignments = ", ".join(f"{prefix}{key} = :{key}" for key in colors)
    conn.execute(text(f"UPDATE stores SET {assignments} WHERE id = :store"), {**colors, "store": _store_id(conn, slug)})


def recaption(conn: Connection, slug: str, caption: str) -> None:
    if not CAPTION.fullmatch(caption):
        raise Refused("Keterangan 2 sampai 100 karakter: huruf, angka, spasi, titik, koma, atau tanda hubung.")
    conn.execute(text("UPDATE stores SET storefront_caption = :caption WHERE id = :store"), {"caption": caption, "store": _store_id(conn, slug)})


def _record(conn: Connection, action: str, store: str | None, detail: str) -> None:
    conn.execute(
        text("INSERT INTO operator_events (operator, action, store_id, detail) VALUES (:operator, :action, :store, :detail)"),
        {"operator": getpass.getuser()[:100] or "tidak diketahui", "action": action, "store": store, "detail": detail[:500]},
    )


def _apply(conn: Connection, command: str, args: list[str]) -> str:
    """Menjalankan perintah beserta catatannya di transaksi milik pemanggil, lalu mengembalikan kalimat hasilnya."""
    if command == "buat":
        store = create(conn, args[0], args[1])
        _record(conn, "create", store, f"slug {args[0]}, nama {tidy_name(args[1])}")
        return f"Toko '{args[0]}' dibuat ({store}). Berikutnya: pasang alamat, lalu python scripts/create_owner.py --tulis --toko {args[0]}"
    if command == "alamat":
        attach(conn, args[0], args[1])
        _record(conn, "attach_host", _store_id(conn, args[0]), f"alamat {tidy_host(args[1])}")
        return f"Alamat {tidy_host(args[1])} kini membuka toko '{args[0]}'."
    if command == "lepas-alamat":
        owner = conn.scalar(text("SELECT store_id FROM store_domains WHERE host = :host"), {"host": tidy_host(args[0])})
        detach(conn, args[0])
        _record(conn, "detach_host", owner, f"alamat {tidy_host(args[0])}")
        return f"Alamat {tidy_host(args[0])} dilepas."
    if command in ("warna", "warna-gelap"):
        dark = command == "warna-gelap"
        # Bingkai mode gelap diturunkan dari permukaan dan warna utama gelap, jadi tidak bisa diisi.
        colors = parse_colors(args[1:], DARK_COLOR_KEYS if dark else COLOR_KEYS)
        recolor(conn, args[0], colors, "dark_color_" if dark else "color_")
        detail = ("gelap: " if dark else "") + ", ".join(f"{key} {value}" for key, value in colors.items())
        _record(conn, "recolor", _store_id(conn, args[0]), detail)
        return f"Warna {'mode gelap ' if dark else ''}toko '{args[0]}' diganti: {detail}. Web dan PWA memakainya paling lambat 60 detik lagi."
    if command == "management":
        set_management(conn, args[0], args[1])
        _record(conn, "management", _store_id(conn, args[0]), f"management {args[1]}")
        return f"Management untuk toko '{args[0]}' kini {args[1]}."
    if command == "alamat-management":
        set_management_url(conn, args[0], args[1])
        _record(conn, "management_url", _store_id(conn, args[0]), f"alamat management {args[1]}")
        return f"Alamat Management toko '{args[0]}' kini {args[1]}."
    if command == "grup-management":
        set_management_group(conn, args[0], args[1])
        _record(conn, "management", _store_id(conn, args[0]), f"grup management {args[1]}")
        return f"Grup Management toko '{args[0]}' kini {args[1]}."
    if command == "fitur":
        set_module(conn, args[0], args[1], args[2])
        _record(conn, "module", _store_id(conn, args[0]), f"fitur {args[1]} {args[2]}")
        return f"Fitur {args[1]} untuk toko '{args[0]}' kini {args[2]}."
    if command == "keterangan":
        caption = tidy_name(args[1])
        recaption(conn, args[0], caption)
        _record(conn, "recaption", _store_id(conn, args[0]), f"keterangan {caption}")
        return f"Keterangan foto toko '{args[0]}' kini: {caption}."
    suspended = command == "tangguhkan"
    set_status(conn, args[0], SUSPENDED if suspended else ACTIVE)
    _record(conn, "suspend" if suspended else "activate", _store_id(conn, args[0]), f"toko {args[0]}")
    return f"Toko '{args[0]}' kini {'ditangguhkan' if suspended else 'aktif'}."


def main(argv: list[str]) -> int:
    url = make_url(settings.database_url)
    target = f"{url.host}:{url.port}/{url.database}"
    command, args = (argv[0], argv[1:]) if argv else ("", [])
    plans = {
        ("buat", 2): lambda: f"membuat toko '{args[0]}' ({tidy_name(args[1])})",
        ("alamat", 2): lambda: f"memasang alamat {tidy_host(args[1])} untuk toko '{args[0]}'",
        ("lepas-alamat", 1): lambda: f"melepas alamat {tidy_host(args[0])}; toko pemiliknya tidak bisa dibuka lagi lewat alamat itu",
        ("tangguhkan", 1): lambda: f"menangguhkan toko '{args[0]}'; setiap permintaan ke toko itu dijawab layanan dihentikan sementara",
        ("aktifkan", 1): lambda: f"mengaktifkan kembali toko '{args[0]}'",
        ("management", 2): lambda: f"menyetel Management toko '{args[0]}' menjadi {args[1]}",
        ("alamat-management", 2): lambda: f"menyetel alamat Management toko '{args[0]}' menjadi {args[1]}",
        ("grup-management", 2): lambda: f"menyetel grup Management toko '{args[0]}' menjadi {args[1]}; toko segrup bisa saling ditautkan tanpa akun",
        ("fitur", 3): lambda: f"menyetel fitur {args[1]} toko '{args[0]}' menjadi {args[2]}",
        ("keterangan", 2): lambda: f"mengganti keterangan foto toko '{args[0]}' menjadi \"{tidy_name(args[1])}\"",
    }
    engine = create_engine(settings.database_url)
    try:
        if (command, len(args)) == ("daftar", 0):
            with engine.connect() as conn:
                show(conn)
            return 0
        if command in ("warna", "warna-gelap") and len(args) >= 2:
            plans[(command, len(args))] = lambda: f"mengganti {len(args) - 1} warna {'mode gelap ' if command == 'warna-gelap' else ''}toko '{args[0]}'"
        plan = plans.get((command, len(args)))
        if plan is None:
            print(USAGE)
            return 2
        # Isian diperiksa dulu di transaksi yang dibatalkan, supaya kesalahan ketik ditolak sebelum operator diminta konfirmasi.
        with engine.connect() as conn, conn.begin() as rehearsal:
            _apply(conn, command, args)
            rehearsal.rollback()
        if not _confirmed(target, plan()):
            print("Dibatalkan. Tidak ada yang ditulis.")
            return 1
        with engine.begin() as conn:
            print(_apply(conn, command, args))
        return 0
    except Refused as refusal:
        print(f"{refusal} Tidak ada yang ditulis.")
        return 1
    except IntegrityError as error:
        if getattr(getattr(error.orig, "diag", None), "constraint_name", None) == "check_stores_dark_colors_complete":
            print("Palet gelap harus lengkap 16 warna sekaligus saat pertama diisi. Tidak ada yang ditulis.")
            return 1
        # Penjaga terakhir bila dua operator menulis bersamaan: constraint database yang memutuskan, bukan pemeriksaan di atas.
        print("Database menolak perubahan ini karena bentrok dengan data yang ada. Tidak ada yang ditulis.")
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
