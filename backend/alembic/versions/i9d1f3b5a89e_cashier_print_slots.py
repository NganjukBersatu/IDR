"""sistem cetak Mode Kasir yang berdiri sendiri: empat slot per tablet dan pemetaan kategori Bar dan Dapur per cabang

Revision ID: i9d1f3b5a89e
Revises: h8c0e2a4f67d
Create Date: 2026-12-07 06:00:00.000000

Mode Kasir tidak lagi memakai stasiun, centang cetak stasiun, atau pemetaan kategori milik Mode Stasiun. Tabel lama tidak disentuh (expand);
isi awalnya disalin sekali dari keadaan sekarang, dan baris lama dihapus di rilis berikutnya (contract). ref_id slot memakai ID stasiun lama
bila ada, supaya printer yang sudah dipasang di tablet tetap terpakai tanpa pasang ulang.
"""

from collections.abc import Sequence

from alembic import op
from sqlalchemy import text

revision: str = "i9d1f3b5a89e"
down_revision: str | Sequence[str] | None = "h8c0e2a4f67d"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TIMEOUTS = ("SET LOCAL lock_timeout = '1s'", "SET LOCAL statement_timeout = '120s'")
ROLE = "app_runtime"
OWN_STORE = "store_id = current_setting('app.store_id', true)"
STORE_DEFAULT = "NULLIF(current_setting('app.store_id', true), '')"
CATEGORY_KIND = "menu"

STATEMENTS = (
    f"""
    CREATE TABLE IF NOT EXISTS cashier_print_slots (
        device_id TEXT NOT NULL,
        slot TEXT NOT NULL,
        ref_id TEXT NOT NULL DEFAULT gen_random_uuid()::text,
        enabled BOOLEAN NOT NULL DEFAULT true,
        has_cutter BOOLEAN NOT NULL DEFAULT false,
        updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
        store_id TEXT NOT NULL DEFAULT {STORE_DEFAULT},
        CONSTRAINT pk_cashier_print_slots PRIMARY KEY (device_id, slot),
        CONSTRAINT check_cashier_print_slots_slot_values CHECK (slot IN ('receipt', 'bar', 'kitchen', 'waiter'))
    )
    """,
    "CREATE INDEX IF NOT EXISTS index_cashier_print_slots_on_store_id ON cashier_print_slots (store_id)",
    f"""
    CREATE TABLE IF NOT EXISTS cashier_print_outlet_slots (
        outlet_id TEXT NOT NULL,
        slot TEXT NOT NULL,
        id TEXT NOT NULL DEFAULT gen_random_uuid()::text,
        store_id TEXT NOT NULL DEFAULT {STORE_DEFAULT},
        CONSTRAINT pk_cashier_print_outlet_slots PRIMARY KEY (outlet_id, slot),
        CONSTRAINT unique_cashier_print_outlet_slots_outlet_id_id UNIQUE (outlet_id, id),
        CONSTRAINT check_cashier_print_outlet_slots_slot_values CHECK (slot IN ('bar', 'kitchen', 'waiter'))
    )
    """,
    "CREATE INDEX IF NOT EXISTS index_cashier_print_outlet_slots_on_store_id ON cashier_print_outlet_slots (store_id)",
    f"""
    CREATE TABLE IF NOT EXISTS cashier_print_categories (
        outlet_id TEXT NOT NULL,
        category_id TEXT NOT NULL,
        slot_id TEXT NOT NULL,
        updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
        store_id TEXT NOT NULL DEFAULT {STORE_DEFAULT},
        CONSTRAINT pk_cashier_print_categories PRIMARY KEY (outlet_id, category_id)
    )
    """,
    "CREATE INDEX IF NOT EXISTS index_cashier_print_categories_on_outlet_id_and_slot_id ON cashier_print_categories (outlet_id, slot_id)",
    "CREATE INDEX IF NOT EXISTS index_cashier_print_categories_on_category_id ON cashier_print_categories (category_id)",
    "CREATE INDEX IF NOT EXISTS index_cashier_print_categories_on_store_id ON cashier_print_categories (store_id)",
    """
    DO $$ BEGIN
        IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'fk_cashier_print_slots_device_id_devices') THEN
            ALTER TABLE cashier_print_slots ADD CONSTRAINT fk_cashier_print_slots_device_id_devices FOREIGN KEY (device_id) REFERENCES devices (id) ON DELETE CASCADE;
        END IF;
        IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'fk_cashier_print_slots_store_id_stores') THEN
            ALTER TABLE cashier_print_slots ADD CONSTRAINT fk_cashier_print_slots_store_id_stores FOREIGN KEY (store_id) REFERENCES stores (id) ON DELETE CASCADE;
        END IF;
        IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'fk_cashier_print_outlet_slots_outlet_id_outlets') THEN
            ALTER TABLE cashier_print_outlet_slots ADD CONSTRAINT fk_cashier_print_outlet_slots_outlet_id_outlets FOREIGN KEY (outlet_id) REFERENCES outlets (id) ON DELETE CASCADE;
        END IF;
        IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'fk_cashier_print_outlet_slots_store_id_stores') THEN
            ALTER TABLE cashier_print_outlet_slots ADD CONSTRAINT fk_cashier_print_outlet_slots_store_id_stores FOREIGN KEY (store_id) REFERENCES stores (id) ON DELETE CASCADE;
        END IF;
        IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'fk_cashier_print_categories_slot_id_outlet_slots') THEN
            ALTER TABLE cashier_print_categories ADD CONSTRAINT fk_cashier_print_categories_slot_id_outlet_slots FOREIGN KEY (outlet_id, slot_id) REFERENCES cashier_print_outlet_slots (outlet_id, id) ON DELETE CASCADE;
        END IF;
        IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'fk_cashier_print_categories_outlet_id_outlets') THEN
            ALTER TABLE cashier_print_categories ADD CONSTRAINT fk_cashier_print_categories_outlet_id_outlets FOREIGN KEY (outlet_id) REFERENCES outlets (id) ON DELETE CASCADE;
        END IF;
        IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'fk_cashier_print_categories_category_id_categories') THEN
            ALTER TABLE cashier_print_categories ADD CONSTRAINT fk_cashier_print_categories_category_id_categories FOREIGN KEY (category_id) REFERENCES categories (id) ON DELETE CASCADE;
        END IF;
        IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'fk_cashier_print_categories_store_id_stores') THEN
            ALTER TABLE cashier_print_categories ADD CONSTRAINT fk_cashier_print_categories_store_id_stores FOREIGN KEY (store_id) REFERENCES stores (id) ON DELETE CASCADE;
        END IF;
    END $$
    """,
    f"GRANT SELECT, INSERT, UPDATE, DELETE ON cashier_print_slots TO {ROLE}",
    f"GRANT SELECT, INSERT, UPDATE, DELETE ON cashier_print_outlet_slots TO {ROLE}",
    f"GRANT SELECT, INSERT, UPDATE, DELETE ON cashier_print_categories TO {ROLE}",
    "ALTER TABLE cashier_print_outlet_slots ENABLE ROW LEVEL SECURITY",
    "DROP POLICY IF EXISTS store_isolation ON cashier_print_outlet_slots",
    f"CREATE POLICY store_isolation ON cashier_print_outlet_slots TO {ROLE} USING ({OWN_STORE}) WITH CHECK ({OWN_STORE})",
    "ALTER TABLE cashier_print_slots ENABLE ROW LEVEL SECURITY",
    "DROP POLICY IF EXISTS store_isolation ON cashier_print_slots",
    f"CREATE POLICY store_isolation ON cashier_print_slots TO {ROLE} USING ({OWN_STORE}) WITH CHECK ({OWN_STORE})",
    "ALTER TABLE cashier_print_categories ENABLE ROW LEVEL SECURITY",
    "DROP POLICY IF EXISTS store_isolation ON cashier_print_categories",
    f"CREATE POLICY store_isolation ON cashier_print_categories TO {ROLE} USING ({OWN_STORE}) WITH CHECK ({OWN_STORE})",
)

# Slot Bar dan Dapur diisi dari dua stasiun pembuat menu pertama (urut posisi) yang dicentang di tablet itu, Waiter dari stasiun pengantar pertama;
# slot tanpa stasiun lama tetap dibuat dengan ref_id baru dan nonaktif. Struk pembayaran aktif.
COPY_SLOTS = """
INSERT INTO cashier_print_slots (device_id, slot, ref_id, enabled, store_id)
SELECT d.id, s.slot, COALESCE(picked.station_id, gen_random_uuid()::text), (s.slot = 'receipt' OR picked.station_id IS NOT NULL), d.store_id
FROM devices d
CROSS JOIN (VALUES ('receipt', NULL, 0), ('bar', 'make', 1), ('kitchen', 'make', 2), ('waiter', 'deliver', 1)) AS s (slot, kind, nth)
LEFT JOIN LATERAL (
    SELECT ranked.station_id FROM (
        SELECT p.station_id, row_number() OVER (ORDER BY st.position, st.name, st.id) AS nth
        FROM device_station_prints p JOIN stations st ON st.id = p.station_id
        WHERE p.device_id = d.id AND st.kind = s.kind
    ) ranked WHERE ranked.nth = s.nth
) picked ON s.kind IS NOT NULL
WHERE d.mode = 'cashier'
ON CONFLICT (device_id, slot) DO NOTHING
"""

# Satu ID per slot Bar, Dapur, dan Waiter di tiap cabang, diambil dari slot tablet pertama (menurut nama) yang aktif; ID itu ID stasiun lama bila ada,
# supaya printer yang sudah terpasang di tablet itu tetap terpakai. Tablet lain di cabang yang sama memakai ID yang sama.
COPY_OUTLET_SLOTS = """
INSERT INTO cashier_print_outlet_slots (outlet_id, slot, id, store_id)
SELECT DISTINCT ON (d.outlet_id, s.slot) d.outlet_id, s.slot, s.ref_id, d.store_id
FROM cashier_print_slots s JOIN devices d ON d.id = s.device_id
WHERE d.mode = 'cashier' AND s.slot IN ('bar', 'kitchen', 'waiter')
ORDER BY d.outlet_id, s.slot, s.enabled DESC, d.name, d.id
ON CONFLICT (outlet_id, slot) DO NOTHING
"""

# Kategori mengikuti stasiun yang kini menjadi Bar dan Dapur tablet kasir cabang itu (pengecualian cabang lebih dulu); tablet pertama menurut nama yang menang.
COPY_CATEGORIES = f"""
INSERT INTO cashier_print_categories (outlet_id, category_id, slot_id, store_id)
SELECT DISTINCT ON (d.outlet_id, c.id) d.outlet_id, c.id, os.id, d.store_id
FROM devices d
JOIN cashier_print_slots slot ON slot.device_id = d.id AND slot.slot IN ('bar', 'kitchen') AND slot.enabled
JOIN cashier_print_outlet_slots os ON os.outlet_id = d.outlet_id AND os.slot = slot.slot
JOIN categories c ON c.kind = '{CATEGORY_KIND}'
LEFT JOIN category_branch_stations own ON own.outlet_id = d.outlet_id AND own.category_id = c.id
LEFT JOIN category_stations base ON base.category_id = c.id
WHERE d.mode = 'cashier' AND COALESCE(CASE WHEN own.category_id IS NOT NULL THEN own.station_id ELSE base.station_id END, '') = slot.ref_id
ORDER BY d.outlet_id, c.id, d.name, d.id
ON CONFLICT (outlet_id, category_id) DO NOTHING
"""

# Setelah kategori disalin, semua tablet cabang memakai ID slot cabang.
UNIFY_SLOT_IDS = """
UPDATE cashier_print_slots s SET ref_id = os.id
FROM devices d JOIN cashier_print_outlet_slots os ON os.outlet_id = d.outlet_id
WHERE d.id = s.device_id AND os.slot = s.slot AND s.slot IN ('bar', 'kitchen', 'waiter') AND s.ref_id <> os.id
"""


def upgrade() -> None:
    for statement in TIMEOUTS:
        op.execute(statement)
    for statement in STATEMENTS:
        op.execute(statement)
    connection = op.get_bind()
    connection.execute(text(COPY_SLOTS))
    connection.execute(text(COPY_OUTLET_SLOTS))
    connection.execute(text(COPY_CATEGORIES))
    connection.execute(text(UNIFY_SLOT_IDS))


def downgrade() -> None:
    for statement in TIMEOUTS:
        op.execute(statement)
    op.execute("DROP TABLE IF EXISTS cashier_print_categories")
    op.execute("DROP TABLE IF EXISTS cashier_print_outlet_slots")
    op.execute("DROP TABLE IF EXISTS cashier_print_slots")
