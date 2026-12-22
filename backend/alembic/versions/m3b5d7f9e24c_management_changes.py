"""Catatan perubahan untuk Management: hari usaha mana yang berubah, ditulis database di transaksi yang sama dengan perubahannya.

Management membaca catatan ini setiap kali kasir meng-commit (bel lewat Redis) dan menarik tepat hari-hari itu, berapa pun umurnya;
catatan yang sudah diolah dihapus Management, jadi Management yang mati sebentar melanjutkan tanpa ada yang terlewat.
Hanya toko yang tertaut (management_links) yang dicatat. Hari usaha kosong berarti seluruh riwayat sumber itu berubah,
misalnya nama kategori, jam kode shift, aturan denda, atau harga master bahan yang ikut dibaca ekspor untuk hari-hari lama.

Stok Barang Siap Jual dihapus (keputusan user, 21 Desember 2026, meniru IWA Geprek g7b9d1f3a56c): menu yang modalnya dari kartu stok
diberi harga pokok tetap dari modal terakhirnya, izin stok.atur dicabut dari semua peran, lalu tabel stock_cards dan stock_items beserta
trigger dan fungsinya dihapus. Down tidak mengembalikan kedua tabel itu karena datanya sudah tidak ada.

Kartu bahan yang dicatat karyawan saat sesi kasirnya berjalan ikut hari bisnis sesi itu, supaya catatan dari tablet tidak hilang dari
daftarnya sendiri saat sesi melewati tengah malam.

Revision ID: m3b5d7f9e24c
Revises: l2a4c6e8d13b
"""

from collections.abc import Sequence

from alembic import op

revision: str = "m3b5d7f9e24c"
down_revision: str | Sequence[str] | None = "l2a4c6e8d13b"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TIMEOUTS = ("SET LOCAL lock_timeout = '1s'", "SET LOCAL statement_timeout = '60s'")
ROLE = "app_runtime"
OWN_STORE = "store_id = current_setting('app.store_id', true)"
LINKED = "EXISTS (SELECT 1 FROM management_links l WHERE l.store_id = {store})"

TABLE = (
    """
    CREATE TABLE IF NOT EXISTS management_changes (
        id TEXT NOT NULL DEFAULT uuidv7()::text,
        store_id TEXT NOT NULL DEFAULT NULLIF(current_setting('app.store_id', true), ''),
        source TEXT NOT NULL,
        business_day DATE,
        created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
        CONSTRAINT pk_management_changes PRIMARY KEY (id),
        CONSTRAINT check_management_changes_source_format CHECK (source ~ '^[a-z][a-z_]{1,62}$')
    )
    """,
    "CREATE INDEX IF NOT EXISTS index_management_changes_on_store_id_and_id ON management_changes (store_id, id)",
    """
    DO $$ BEGIN
        IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'fk_management_changes_store_id_stores') THEN
            ALTER TABLE management_changes ADD CONSTRAINT fk_management_changes_store_id_stores FOREIGN KEY (store_id) REFERENCES stores (id) ON DELETE CASCADE;
        END IF;
    END $$
    """,
    f"GRANT SELECT, INSERT, UPDATE, DELETE ON management_changes TO {ROLE}",
    "ALTER TABLE management_changes ENABLE ROW LEVEL SECURITY",
    "DROP POLICY IF EXISTS store_isolation ON management_changes",
    f"CREATE POLICY store_isolation ON management_changes TO {ROLE} USING ({OWN_STORE}) WITH CHECK ({OWN_STORE})",
)

# Argumen: sumber, kolom hari usaha baris itu sendiri.
BY_DAY = f"""
CREATE OR REPLACE FUNCTION management_changes_by_day() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    picked text := CASE TG_OP
        WHEN 'INSERT' THEN 'SELECT store_id, %2$I AS day FROM new_rows'
        WHEN 'DELETE' THEN 'SELECT store_id, %2$I AS day FROM old_rows'
        ELSE 'SELECT store_id, %2$I AS day FROM new_rows UNION SELECT store_id, %2$I FROM old_rows'
    END;
BEGIN
    EXECUTE format(
        'INSERT INTO management_changes (store_id, source, business_day) SELECT DISTINCT r.store_id, %1$L, r.day FROM (' || picked || ') r '
        'WHERE r.day IS NOT NULL AND {LINKED.format(store="r.store_id")}',
        TG_ARGV[0], TG_ARGV[1]
    );
    RETURN NULL;
END $$
"""

# Argumen: sumber, kolom rujukan ke induk, tabel induk, kolom hari usaha induk; untuk baris yang hari usahanya milik induknya.
BY_PARENT = f"""
CREATE OR REPLACE FUNCTION management_changes_by_parent() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    picked text := CASE TG_OP
        WHEN 'INSERT' THEN 'SELECT %2$I AS parent FROM new_rows'
        WHEN 'DELETE' THEN 'SELECT %2$I AS parent FROM old_rows'
        ELSE 'SELECT %2$I AS parent FROM new_rows UNION SELECT %2$I FROM old_rows'
    END;
BEGIN
    EXECUTE format(
        'INSERT INTO management_changes (store_id, source, business_day) SELECT DISTINCT p.store_id, %1$L, p.%4$I FROM (' || picked || ') r '
        'JOIN %3$I p ON p.id = r.parent WHERE p.%4$I IS NOT NULL AND {LINKED.format(store="p.store_id")}',
        TG_ARGV[0], TG_ARGV[1], TG_ARGV[2], TG_ARGV[3]
    );
    RETURN NULL;
END $$
"""

# Argumen: sumber, tabel anak, kolom rujukan anak ke baris ini, kolom hari usaha anak; untuk induk yang hari usahanya disimpan di anaknya.
BY_CHILD = f"""
CREATE OR REPLACE FUNCTION management_changes_by_child() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    picked text := CASE TG_OP
        WHEN 'INSERT' THEN 'SELECT id FROM new_rows'
        WHEN 'DELETE' THEN 'SELECT id FROM old_rows'
        ELSE 'SELECT id FROM new_rows UNION SELECT id FROM old_rows'
    END;
BEGIN
    EXECUTE format(
        'INSERT INTO management_changes (store_id, source, business_day) SELECT DISTINCT c.store_id, %1$L, c.%4$I FROM (' || picked || ') r '
        'JOIN %2$I c ON c.%3$I = r.id WHERE c.%4$I IS NOT NULL AND {LINKED.format(store="c.store_id")}',
        TG_ARGV[0], TG_ARGV[1], TG_ARGV[2], TG_ARGV[3]
    );
    RETURN NULL;
END $$
"""

# Argumen: sumber; untuk baris yang dibaca ekspor di setiap hari, sehingga perubahannya berlaku untuk seluruh riwayat.
WHOLE = f"""
CREATE OR REPLACE FUNCTION management_changes_whole() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    store text := CASE TG_OP WHEN 'DELETE' THEN OLD.store_id ELSE NEW.store_id END;
BEGIN
    IF {LINKED.format(store="store")} THEN
        INSERT INTO management_changes (store_id, source, business_day) VALUES (store, TG_ARGV[0], NULL);
    END IF;
    RETURN NULL;
END $$
"""

FUNCTIONS = ("management_changes_by_day", "management_changes_by_parent", "management_changes_by_child", "management_changes_whole")

# (tabel, argumen) yang hari usahanya ada di barisnya sendiri; kolomnya sama dengan penyaring ekspor di app/management_link/exports.py.
DAY_SOURCES = (
    ("expenses", "business_day"),
    ("ingredient_cards", "business_day"),
    ("orders", "business_day"),
    ("cash_sessions", "business_day"),
    ("overpayments", "business_day"),
    ("deposit_days", "day"),
    ("ingredient_counts", "period_end"),
    ("attendance_records", "date"),
    ("schedules", "date"),
    ("overtime_records", "date"),
    ("day_offs", "date"),
    # Izin dibaca per tumpang-tindih rentang; tanggal mulai lama dan baru cukup untuk menarik ulang dan menandai yang hilang.
    ("leave_requests", "start_date"),
)
PARENT_SOURCES = (("order_items", "order_id", "orders", "business_day"), ("ingredient_count_lines", "count_id", "ingredient_counts", "period_end"))
CHILD_SOURCES = (("deposits", "deposit_days", "deposit_id", "day"),)
# (nama pemicu, tabel, sumber, kejadian, syarat ubah); syarat kosong berarti setiap perubahan baris itu.
WHOLE_SOURCES = (
    ("categories_management_change", "categories", "categories", "UPDATE OR DELETE", "OLD.name IS DISTINCT FROM NEW.name"),
    ("menu_items_management_change", "menu_items", "menu_items", "UPDATE OR DELETE", "OLD.category_id IS DISTINCT FROM NEW.category_id"),
    ("ingredients_management_change", "ingredients", "ingredients", "UPDATE", "OLD.unit_price IS DISTINCT FROM NEW.unit_price"),
    ("payment_methods_management_change", "payment_methods", "payment_methods", "INSERT OR UPDATE OR DELETE", ""),
    (
        "payment_methods_management_code_change",
        "payment_methods",
        "payment_method_codes",
        "INSERT OR UPDATE OR DELETE",
        "OLD.code IS DISTINCT FROM NEW.code OR OLD.outlet_id IS DISTINCT FROM NEW.outlet_id",
    ),
    ("shift_codes_management_change", "shift_codes", "shift_codes", "UPDATE OR DELETE", ""),
    (
        "cafe_settings_management_change",
        "cafe_settings",
        "cafe_settings",
        "INSERT OR UPDATE OR DELETE",
        "OLD.late_tolerance_minutes IS DISTINCT FROM NEW.late_tolerance_minutes OR OLD.late_penalty_per_minute IS DISTINCT FROM NEW.late_penalty_per_minute",
    ),
    ("users_management_change", "users", "users", "INSERT OR UPDATE OR DELETE", ""),
    ("roles_management_change", "roles", "roles", "INSERT OR UPDATE OR DELETE", ""),
    ("outlets_management_change", "outlets", "outlets", "INSERT OR UPDATE OR DELETE", ""),
)
# Menu jual ulang tanpa resep dan tanpa harga pokok tetap tetap bisa dijual: modal terakhirnya dipakai sebagai harga pokok tetap.
CARRY_RESALE_COST = """
DO $$
BEGIN
    IF to_regclass('stock_cards') IS NULL OR to_regclass('stock_items') IS NULL THEN
        RETURN;
    END IF;
    UPDATE menu_items AS menu
    SET fixed_cost = latest.cost
    FROM (
        SELECT DISTINCT ON (card.store_id, card.menu_item_id) card.store_id, card.menu_item_id, card.cost_after AS cost
        FROM stock_cards AS card
        WHERE card.cost_after IS NOT NULL AND card.menu_item_id IS NOT NULL
        ORDER BY card.store_id, card.menu_item_id, card.created_at DESC, card.id DESC
    ) AS latest
    WHERE menu.store_id = latest.store_id
      AND menu.id = latest.menu_item_id
      AND menu.fixed_cost IS NULL
      AND latest.cost >= 0 AND latest.cost < 100000000
      AND EXISTS (SELECT 1 FROM stock_items AS item WHERE item.store_id = menu.store_id AND item.menu_item_id = menu.id AND item.is_tracked)
      AND NOT EXISTS (SELECT 1 FROM recipe_ingredients AS recipe WHERE recipe.store_id = menu.store_id AND recipe.menu_item_id = menu.id);
END $$
"""
REVOKE_MANAGE_STOCK = """
UPDATE roles
SET permissions = (SELECT coalesce(json_agg(code), '[]'::json) FROM json_array_elements(permissions) AS code WHERE code::text <> '"stok.atur"')
WHERE permissions::text LIKE '%"stok.atur"%'
"""
# Fungsi ini menyentuh stock_cards, jadi diganti dulu sebelum tabelnya dihapus.
ORDER_DAY_CASCADE = """
CREATE OR REPLACE FUNCTION orders_business_day_cascade() RETURNS trigger AS $$
BEGIN
    UPDATE overpayments SET business_day = NULL WHERE order_id = NEW.id;
    UPDATE ingredient_cards SET business_day = NULL WHERE order_id = NEW.id;
    RETURN NULL;
END $$ LANGUAGE plpgsql
"""
# Kartu yang dicatat karyawan saat sesinya berjalan ikut hari sesi itu, sama seperti penjualan dan pengeluarannya; kartu stok awal dan penutupan opname tetap memakai cap waktunya.
CARD_DAY = """
CREATE OR REPLACE FUNCTION ingredient_cards_business_day() RETURNS trigger AS $$
BEGIN
    NEW.business_day := COALESCE(
        (SELECT o.business_day FROM orders o WHERE o.id = NEW.order_id),
        (SELECT e.business_day FROM expenses e WHERE e.id = NEW.expense_id),
        NEW.received_on,
        CASE WHEN TG_OP = 'UPDATE' THEN OLD.business_day END,
        {session}
        wib_date(NEW.created_at)
    );
    RETURN NEW;
END $$ LANGUAGE plpgsql
"""
# Periode tidak bisa ditutup selama sesi dengan hari itu masih berjalan (counts.ensure_closable), jadi hari sesi tidak jatuh di periode tertutup.
SESSION_DAY = """(SELECT s.business_day FROM cash_sessions s
          WHERE TG_OP = 'INSERT' AND NEW.count_id IS NULL AND NEW.cause IS DISTINCT FROM 'stok_awal'
            AND s.cashier_id = NEW.user_id AND s.outlet_id = NEW.outlet_id AND s.status = 'OPEN'
          ORDER BY s.opened_at DESC LIMIT 1),"""
DROP_RESALE = (
    "DROP TABLE IF EXISTS stock_cards",
    "DROP TABLE IF EXISTS stock_items",
    "DROP FUNCTION IF EXISTS stock_card_balance()",
    "DROP FUNCTION IF EXISTS stock_item_opening_balance()",
    "DROP FUNCTION IF EXISTS stock_cards_business_day()",
)
OPERATIONS = (("insert", "INSERT", "NEW TABLE AS new_rows"), ("update", "UPDATE", "OLD TABLE AS old_rows NEW TABLE AS new_rows"), ("delete", "DELETE", "OLD TABLE AS old_rows"))


def _statement_triggers(table: str, function: str, arguments: tuple[str, ...]) -> list[str]:
    quoted = ", ".join(f"'{argument}'" for argument in arguments)
    statements: list[str] = []
    for suffix, event, transition in OPERATIONS:
        name = f"{table}_management_change_{suffix}"
        statements.append(f"DROP TRIGGER IF EXISTS {name} ON {table}")
        statements.append(f"CREATE TRIGGER {name} AFTER {event} ON {table} REFERENCING {transition} FOR EACH STATEMENT EXECUTE FUNCTION {function}({quoted})")
    return statements


def _whole_triggers(name: str, table: str, source: str, events: str, changed: str) -> list[str]:
    """Syarat ubah hanya untuk UPDATE, jadi tambah dan hapus diberi pemicu sendiri tanpa syarat."""
    statements = [f"DROP TRIGGER IF EXISTS {name} ON {table}", f"DROP TRIGGER IF EXISTS {name}_row ON {table}"]
    if not changed:
        statements.append(f"CREATE TRIGGER {name} AFTER {events} ON {table} FOR EACH ROW EXECUTE FUNCTION management_changes_whole('{source}')")
        return statements
    statements.append(f"CREATE TRIGGER {name} AFTER UPDATE ON {table} FOR EACH ROW WHEN ({changed}) EXECUTE FUNCTION management_changes_whole('{source}')")
    others = " OR ".join(event for event in ("INSERT", "DELETE") if event in events)
    if others:
        statements.append(f"CREATE TRIGGER {name}_row AFTER {others} ON {table} FOR EACH ROW EXECUTE FUNCTION management_changes_whole('{source}')")
    return statements


def _triggers() -> list[str]:
    statements: list[str] = []
    for table, column in DAY_SOURCES:
        statements.extend(_statement_triggers(table, "management_changes_by_day", (table, column)))
    for table, column, parent, day in PARENT_SOURCES:
        statements.extend(_statement_triggers(table, "management_changes_by_parent", (table, column, parent, day)))
    for table, child, column, day in CHILD_SOURCES:
        statements.extend(_statement_triggers(table, "management_changes_by_child", (table, child, column, day)))
    for source in WHOLE_SOURCES:
        statements.extend(_whole_triggers(*source))
    return statements


def _dropped_triggers() -> list[str]:
    statements = [
        f"DROP TRIGGER IF EXISTS {table}_management_change_{suffix} ON {table}"
        for table in (*(row[0] for row in DAY_SOURCES), *(row[0] for row in PARENT_SOURCES), *(row[0] for row in CHILD_SOURCES))
        for suffix, _, _ in OPERATIONS
    ]
    for name, table, *_ in WHOLE_SOURCES:
        statements.append(f"DROP TRIGGER IF EXISTS {name} ON {table}")
        statements.append(f"DROP TRIGGER IF EXISTS {name}_row ON {table}")
    return statements


def upgrade() -> None:
    for statement in (*TIMEOUTS, CARRY_RESALE_COST, REVOKE_MANAGE_STOCK, ORDER_DAY_CASCADE, CARD_DAY.format(session=SESSION_DAY), *DROP_RESALE, *TABLE, BY_DAY, BY_PARENT, BY_CHILD, WHOLE, *_triggers()):
        op.execute(statement)


def downgrade() -> None:
    for statement in (*TIMEOUTS, CARD_DAY.format(session=""), *_dropped_triggers()):
        op.execute(statement)
    for function in FUNCTIONS:
        op.execute(f"DROP FUNCTION IF EXISTS {function}()")
    op.execute("DROP TABLE IF EXISTS management_changes")
