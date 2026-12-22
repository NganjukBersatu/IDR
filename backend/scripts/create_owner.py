"""One time, on a new database: creates the owner role, the first owner account and, when there is no branch yet, the first branch.

A new database has no role, no account and no branch, so nobody can sign in and nobody can create the first account from inside the app.
It writes rows, so it is run by hand and not through scripts/pra_deploy.py.

    python scripts/create_owner.py          # shows what would be created and writes nothing
    python scripts/create_owner.py --tulis  # asks for the details, shows the database it will write to, writes after you type "ya"
    python scripts/create_owner.py --tulis --toko <slug>  # required once the database holds more than one store

The password is asked with hidden input and stored only as a bcrypt hash; it is never printed, never kept as text and never taken from a file.
Run it against the database you mean: DATABASE_URL decides, and the host and name are shown before anything is written.
It is safe to run again: when an active owner account already exists it stops without changing anything.
"""
import base64
import binascii
import getpass
import os
import re
import sys
import unicodedata
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from sqlalchemy import create_engine, func, select, text  # noqa: E402
from sqlalchemy.engine import make_url  # noqa: E402
from sqlalchemy.exc import IntegrityError, ProgrammingError  # noqa: E402

from app.core import stores  # noqa: E402
from app.core.clock import now, today  # noqa: E402
from app.core.database import SessionLocal  # noqa: E402
from app.core.finance.payment_methods import seed_defaults as seed_payment_methods  # noqa: E402
from app.core.password_policy import MIN_PASSWORD_LENGTH, weakness  # noqa: E402
from app.core.security import BCRYPT_MAX_BYTES, hash_password  # noqa: E402
from app.core.settings import settings  # noqa: E402
from app.core.store_setup import seed_defaults as seed_store_defaults  # noqa: E402
from app.core.visitors import seed_defaults as seed_visitor_lists  # noqa: E402
from app.models.outlet import Outlet  # noqa: E402
from app.models.role import Role  # noqa: E402
from app.models.user import User  # noqa: E402
from web.management.branches.constants import DEFAULT_RADIUS_METERS  # noqa: E402
from web.management.branches.constants import MAX_NAME_LENGTH as MAX_BRANCH_NAME_LENGTH
from web.management.users.constants import MAX_NAME_LENGTH, MAX_USERNAME_LENGTH  # noqa: E402

OWNER_ROLE_NAME = "Pemilik"
OWNER_ROLE_DESCRIPTION = "Pemilik: akses penuh ke semua cabang dan semua fitur."
CONFIRMATION = "ya"
STORE_OPTION = "--toko"


def owner_role(db) -> Role | None:
    """Peran pemilik toko konteks: akses penuh dan terlindungi; dikenali dari sifatnya, karena setiap toko punya peran pemilik sendiri."""
    return db.scalar(select(Role).where(Role.full_access.is_(True), Role.is_protected.is_(True)).order_by(Role.sort_order, Role.id).limit(1))


def existing_owner(db) -> User | None:
    """Akun pemilik aktif toko konteks, dikenali dari perannya (akses penuh dan terlindungi), bukan dari ID peran tetap."""
    return db.scalar(
        select(User)
        .join(Role, Role.id == User.role_id)
        .where(Role.full_access.is_(True), Role.is_protected.is_(True), User.deleted_at.is_(None), User.is_active.is_(True))
        .order_by(User.id)
        .limit(1)
    )


def tidy(text: str) -> str:
    """A byte-order mark piped in from a shell is not part of the text; the rest is stored in the one normal form (NFC)."""
    return unicodedata.normalize("NFC", " ".join(text.replace("\ufeff", "").split()))


def clean_username(text: str) -> str:
    return unicodedata.normalize("NFC", text.replace("\ufeff", "").strip())


def text_problem(value: str, limit: int) -> str | None:
    if not value:
        return "Tidak boleh kosong."
    if len(value) > limit:
        return f"Maksimal {limit} karakter."
    return None


def username_problem(value: str) -> str | None:
    if not value or " " in value:
        return "Wajib diisi dan tidak boleh berisi spasi."
    if len(value) > MAX_USERNAME_LENGTH:
        return f"Maksimal {MAX_USERNAME_LENGTH} karakter."
    return None


def ask(label: str, limit: int) -> str:
    while True:
        value = tidy(input(f"{label}: "))
        problem = text_problem(value, limit)
        if problem is None:
            return value
        print(f"  {problem}")


def ask_username() -> str:
    while True:
        value = clean_username(input("Username (tanpa spasi): "))
        problem = username_problem(value)
        if problem is None:
            return value
        print(f"  {problem}")


def ask_password(username: str) -> str:
    while True:
        first = getpass.getpass(f"Kata sandi (minimal {MIN_PASSWORD_LENGTH} karakter, tidak terlihat saat diketik): ")
        reason = weakness(first, username)
        if reason is not None:
            print(f"  {reason}")
        elif len(first.encode("utf-8")) > BCRYPT_MAX_BYTES:
            print(f"  Maksimal {BCRYPT_MAX_BYTES} byte; bagian di atasnya tidak ikut diperiksa saat masuk.")
        elif first.lower() == username.lower():
            print("  Kata sandi tidak boleh sama dengan username.")
        elif getpass.getpass("Ulangi kata sandi: ") != first:
            print("  Dua isian tidak sama.")
        else:
            return first


# Hash dari scripts/create_owner_remote.py: kata sandinya diketik dan diperiksa di komputer pemilik, jadi di sini hanya bentuknya yang diperiksa.
HASH_VARIABLE = "OWNER_PASSWORD_HASH_B64"
BCRYPT_HASH = re.compile(r"\$2[aby]\$\d{2}\$[./A-Za-z0-9]{53}")


def hash_from_environment() -> str | None:
    encoded = os.environ.get(HASH_VARIABLE, "").strip()
    if not encoded:
        return None
    try:
        decoded = base64.b64decode(encoded, validate=True).decode("ascii")
    except (binascii.Error, UnicodeDecodeError) as error:
        raise SystemExit(f"{HASH_VARIABLE} bukan base64 yang sah.") from error
    if not BCRYPT_HASH.fullmatch(decoded):
        raise SystemExit(f"{HASH_VARIABLE} bukan hash bcrypt.")
    print("Kata sandi diterima dari komputer Anda dalam bentuk hash.")
    return decoded


def write_owner(db, branch_name: str | None, full_name: str, username: str, password: str, password_hash: str | None = None) -> None:
    """Menulis cabang pertama (bila diminta), peran pemilik (bila belum ada), dan akun pemiliknya; pemanggil yang melakukan commit."""
    role = owner_role(db)
    # Toko yang baru mendapat pemilik pertamanya juga mendapat satuan standar dan stasiun Kasir; toko yang sudah punya dilewati.
    seed_store_defaults(db)
    if branch_name:
        outlet = Outlet(id=str(uuid.uuid4()), name=branch_name, is_active=True, attendance_radius_meters=DEFAULT_RADIUS_METERS)
        db.add(outlet)
        db.flush()
        seed_payment_methods(db, outlet.id)
        seed_visitor_lists(db, outlet.id)
    if role is None:
        role = Role(
            id=str(uuid.uuid4()),
            name=OWNER_ROLE_NAME,
            description=OWNER_ROLE_DESCRIPTION,
            permissions=[],
            is_default=True,
            sort_order=0,
            is_admin=True,
            is_protected=True,
            full_access=True,
            created_at=now(),
            updated_at=now(),
        )
        db.add(role)
        db.flush()
    # A full-access role works across branches, so the account is bound to none (web/management/user/service._placement).
    db.add(
        User(
            id=str(uuid.uuid4()),
            name=full_name,
            username=username,
            password_hash=password_hash or hash_password(password),
            role_id=role.id,
            outlet_id=None,
            is_active=True,
            joined_date=today(),
            created_at=now(),
        )
    )


def chosen_store(arguments: list[str]) -> tuple[bool, str | None]:
    """(boleh lanjut, ID toko) dari --toko <slug>; dengan lebih dari satu toko, --toko wajib supaya akun tidak masuk toko yang salah."""
    slug = arguments[arguments.index(STORE_OPTION) + 1] if STORE_OPTION in arguments[:-1] else None
    with create_engine(settings.database_url).connect() as conn:
        # Database lama yang belum punya tabel toko tetap memakai alur satu toko.
        if conn.scalar(text("SELECT to_regclass('stores')")) is None:
            return True, None
        known = conn.execute(text("SELECT id, slug FROM stores ORDER BY created_at, id")).all()
    if slug is not None:
        found = next((row.id for row in known if row.slug == slug), None)
        if found is None:
            print(f"Toko '{slug}' tidak ada. Lihat daftar dengan: python scripts/manage_stores.py daftar. Tidak ada yang diubah.")
            return False, None
        return True, found
    if len(known) > 1:
        print(f"Database ini berisi {len(known)} toko. Sebutkan tokonya dengan {STORE_OPTION} <slug>. Tidak ada yang diubah.")
        return False, None
    return True, None


def main() -> int:
    write = "--tulis" in sys.argv[1:]
    url = make_url(settings.database_url)
    target = f"{url.host}:{url.port}/{url.database}"
    allowed, store = chosen_store(sys.argv[1:])
    if not allowed:
        return 1
    if store is None:
        return _run(write, target)
    with stores.using(store):
        return _run(write, target)


def _run(write: bool, target: str) -> int:
    print(f"Database: {target}")
    with SessionLocal() as db:
        try:
            owner = existing_owner(db)
        except ProgrammingError:
            db.rollback()
            print("Tabel belum ada di database ini. Jalankan dulu: python -m alembic upgrade head. Tidak ada yang diubah.")
            return 1
        role = owner_role(db)
        branches = db.scalar(select(func.count()).select_from(Outlet)) or 0

        if owner is not None:
            print(f"Sudah ada akun pemilik aktif ({owner.username}). Tidak ada yang diubah.")
            return 0
        print(f"Peran {OWNER_ROLE_NAME}: {'sudah ada' if role else 'AKAN DIBUAT'}")
        print(f"Cabang: {branches} ada" + ("" if branches else "; cabang pertama AKAN DIBUAT"))
        print("Akun pemilik: AKAN DIBUAT")
        if not write:
            print("Belum ada yang ditulis. Jalankan dengan --tulis untuk membuatnya.")
            return 0

        print()
        branch_name = ask("Nama cabang pertama", MAX_BRANCH_NAME_LENGTH) if not branches else None
        full_name = ask("Nama lengkap pemilik", MAX_NAME_LENGTH)
        username = ask_username()
        # Deleted accounts count too: their username stays taken (web/management/user/repository.username_owner).
        if db.scalar(select(User.id).where(func.lower(User.username) == username.lower())) is not None:
            print(f"Username '{username}' sudah dipakai akun lain. Tidak ada yang diubah.")
            return 1
        sent_hash = hash_from_environment()
        password = "" if sent_hash else ask_password(username)

        print()
        print(f"Akan menulis ke database {target}:")
        if branch_name:
            print(f"  - cabang '{branch_name}' beserta metode bayar dan daftar pengunjung bawaannya")
        if role is None:
            print(f"  - peran {OWNER_ROLE_NAME}, terlindungi, akses penuh")
        print(f"  - akun pemilik '{username}' ({full_name})")
        if input(f'Ketik "{CONFIRMATION}" untuk melanjutkan: ').strip().lower() != CONFIRMATION:
            print("Dibatalkan. Tidak ada yang ditulis.")
            return 1

        try:
            write_owner(db, branch_name, full_name, username, password, sent_hash)
            db.commit()
        except IntegrityError as error:
            db.rollback()
            print(f"Gagal: data bertabrakan dengan yang sudah ada ({error.orig.__class__.__name__}). Tidak ada yang ditulis.")
            return 1
        print("Selesai. Akun pemilik dibuat; masuk dengan username tadi.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
