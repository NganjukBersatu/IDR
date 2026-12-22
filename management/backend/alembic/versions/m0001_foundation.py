"""Fondasi: akun, sesi, usaha, cabang, peran, anggota, tautan toko POS, dan isolasi penyewa.

Tabel penyewa memakai RLS dengan app.business_id; tabel milik akun memakai app.account_id. Tabel peta (identitas akun di POS dan tautan
toko) tidak berisi data usaha, dibaca hanya oleh alur masuk sebelum usaha diketahui, jadi tanpa RLS dan hanya diberi hak secukupnya.

Revision ID: m0001_foundation
Revises:
Create Date: 2026-12-06
"""

from collections.abc import Sequence

from alembic import op

revision: str = "m0001_foundation"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TIMEOUTS = "SET lock_timeout = '1s'; SET statement_timeout = '60s';"

SCHEMA = """
DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'mgmt_runtime') THEN
    CREATE ROLE mgmt_runtime NOLOGIN;
  END IF;
END $$;

-- Pemilik koneksi lokal boleh SET ROLE ke role aplikasi; di Railway aplikasi login langsung sebagai role itu.
DO $$ BEGIN
  EXECUTE format('GRANT mgmt_runtime TO %I', current_user);
END $$;

CREATE OR REPLACE FUNCTION mgmt_business() RETURNS uuid LANGUAGE sql STABLE AS
  $f$ SELECT nullif(current_setting('app.business_id', true), '')::uuid $f$;
CREATE OR REPLACE FUNCTION mgmt_account() RETURNS uuid LANGUAGE sql STABLE AS
  $f$ SELECT nullif(current_setting('app.account_id', true), '')::uuid $f$;

CREATE TABLE IF NOT EXISTS accounts (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  created_at timestamptz NOT NULL DEFAULT now(),
  disabled_at timestamptz,
  display_name text NOT NULL,
  CONSTRAINT check_accounts_display_name_length CHECK (char_length(display_name) BETWEEN 1 AND 120)
);

-- Identitas masuk dari POS: satu pengguna POS di satu toko = satu akun.
CREATE TABLE IF NOT EXISTS account_identities (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  account_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  pos_store_external_id text NOT NULL,
  pos_user_external_id text NOT NULL,
  CONSTRAINT check_account_identities_store_length CHECK (char_length(pos_store_external_id) BETWEEN 1 AND 64),
  CONSTRAINT check_account_identities_user_length CHECK (char_length(pos_user_external_id) BETWEEN 1 AND 64)
);
CREATE INDEX IF NOT EXISTS index_account_identities_on_account_id ON account_identities (account_id);
CREATE UNIQUE INDEX IF NOT EXISTS unique_account_identities_store_user ON account_identities (pos_store_external_id, pos_user_external_id);

CREATE TABLE IF NOT EXISTS account_sessions (
  id text PRIMARY KEY,
  account_id uuid NOT NULL,
  business_id uuid,
  created_at timestamptz NOT NULL DEFAULT now(),
  last_seen_at timestamptz NOT NULL DEFAULT now(),
  expires_at timestamptz NOT NULL,
  revoked_at timestamptz,
  device_label text,
  CONSTRAINT check_account_sessions_id_length CHECK (char_length(id) = 64),
  CONSTRAINT check_account_sessions_device_label_length CHECK (device_label IS NULL OR char_length(device_label) <= 160)
);
CREATE INDEX IF NOT EXISTS index_account_sessions_on_account_id ON account_sessions (account_id);
CREATE INDEX IF NOT EXISTS index_account_sessions_on_business_id ON account_sessions (business_id);

-- Sesi dicari dari hash cookie sebelum akunnya diketahui; fungsi milik pemilik tabel ini satu-satunya jalan baca lintas akun.
CREATE OR REPLACE FUNCTION mgmt_session(session_hash text)
  RETURNS TABLE (account_id uuid, business_id uuid, last_seen_at timestamptz, expires_at timestamptz)
  LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public AS
  $f$ SELECT s.account_id, s.business_id, s.last_seen_at, s.expires_at FROM account_sessions s WHERE s.id = session_hash AND s.revoked_at IS NULL $f$;
REVOKE ALL ON FUNCTION mgmt_session(text) FROM PUBLIC;

CREATE TABLE IF NOT EXISTS businesses (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  created_at timestamptz NOT NULL DEFAULT now(),
  archived_at timestamptz,
  currency text NOT NULL DEFAULT 'IDR',
  time_zone text NOT NULL DEFAULT 'Asia/Jakarta',
  name text NOT NULL,
  CONSTRAINT check_businesses_name_length CHECK (char_length(name) BETWEEN 1 AND 120),
  CONSTRAINT check_businesses_currency_format CHECK (currency ~ '^[A-Z]{3}$'),
  CONSTRAINT check_businesses_time_zone_length CHECK (char_length(time_zone) BETWEEN 1 AND 64)
);

CREATE TABLE IF NOT EXISTS business_outlets (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  business_id uuid NOT NULL,
  store_link_id uuid,
  created_at timestamptz NOT NULL DEFAULT now(),
  archived_at timestamptz,
  pos_outlet_external_id text,
  name text NOT NULL,
  CONSTRAINT check_business_outlets_name_length CHECK (char_length(name) BETWEEN 1 AND 120),
  CONSTRAINT check_business_outlets_outlet_length CHECK (pos_outlet_external_id IS NULL OR char_length(pos_outlet_external_id) BETWEEN 1 AND 64),
  CONSTRAINT check_business_outlets_pos_pair CHECK ((store_link_id IS NULL) = (pos_outlet_external_id IS NULL)),
  CONSTRAINT unique_business_outlets_business_id_id UNIQUE (business_id, id)
);
CREATE INDEX IF NOT EXISTS index_business_outlets_on_store_link_id ON business_outlets (store_link_id);
CREATE UNIQUE INDEX IF NOT EXISTS unique_business_outlets_link_outlet ON business_outlets (store_link_id, pos_outlet_external_id) WHERE store_link_id IS NOT NULL;

-- Satu toko POS hanya tertaut ke satu usaha selama tautannya aktif.
CREATE TABLE IF NOT EXISTS store_links (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  business_id uuid NOT NULL,
  linked_by_account_id uuid NOT NULL,
  linked_at timestamptz NOT NULL DEFAULT now(),
  unlinked_at timestamptz,
  pos_store_external_id text NOT NULL,
  store_name text NOT NULL,
  CONSTRAINT check_store_links_store_length CHECK (char_length(pos_store_external_id) BETWEEN 1 AND 64),
  CONSTRAINT check_store_links_name_length CHECK (char_length(store_name) BETWEEN 1 AND 120),
  CONSTRAINT unique_store_links_business_id_id UNIQUE (business_id, id)
);
CREATE INDEX IF NOT EXISTS index_store_links_on_business_id ON store_links (business_id);
CREATE INDEX IF NOT EXISTS index_store_links_on_linked_by_account_id ON store_links (linked_by_account_id);
CREATE UNIQUE INDEX IF NOT EXISTS unique_store_links_active_store ON store_links (pos_store_external_id) WHERE unlinked_at IS NULL;

CREATE TABLE IF NOT EXISTS roles (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  business_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  archived_at timestamptz,
  system_key text,
  name text NOT NULL,
  permissions text[] NOT NULL DEFAULT '{}',
  CONSTRAINT check_roles_name_length CHECK (char_length(name) BETWEEN 1 AND 60),
  CONSTRAINT check_roles_system_key_value CHECK (system_key IS NULL OR system_key IN ('owner')),
  CONSTRAINT check_roles_permissions_size CHECK (cardinality(permissions) <= 200),
  CONSTRAINT unique_roles_business_id_id UNIQUE (business_id, id)
);
CREATE UNIQUE INDEX IF NOT EXISTS unique_roles_business_system_key ON roles (business_id, system_key) WHERE system_key IS NOT NULL;

-- outlet_ids kosong berarti semua cabang usaha itu.
CREATE TABLE IF NOT EXISTS business_members (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  business_id uuid NOT NULL,
  account_id uuid NOT NULL,
  role_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  revoked_at timestamptz,
  outlet_ids uuid[] NOT NULL DEFAULT '{}',
  CONSTRAINT check_business_members_outlets_size CHECK (cardinality(outlet_ids) <= 500)
);
CREATE INDEX IF NOT EXISTS index_business_members_on_account_id ON business_members (account_id);
CREATE INDEX IF NOT EXISTS index_business_members_on_business_id_and_role_id ON business_members (business_id, role_id);
CREATE UNIQUE INDEX IF NOT EXISTS unique_business_members_active ON business_members (business_id, account_id) WHERE revoked_at IS NULL;
"""

FOREIGN_KEYS = (
    ("account_identities", "fk_account_identities_account_id_accounts", "FOREIGN KEY (account_id) REFERENCES accounts (id) ON DELETE RESTRICT"),
    ("account_sessions", "fk_account_sessions_account_id_accounts", "FOREIGN KEY (account_id) REFERENCES accounts (id) ON DELETE CASCADE"),
    ("account_sessions", "fk_account_sessions_business_id_businesses", "FOREIGN KEY (business_id) REFERENCES businesses (id) ON DELETE SET NULL"),
    ("business_outlets", "fk_business_outlets_business_id_businesses", "FOREIGN KEY (business_id) REFERENCES businesses (id) ON DELETE RESTRICT"),
    ("business_outlets", "fk_business_outlets_store_link_id_store_links", "FOREIGN KEY (business_id, store_link_id) REFERENCES store_links (business_id, id) ON DELETE RESTRICT"),
    ("store_links", "fk_store_links_business_id_businesses", "FOREIGN KEY (business_id) REFERENCES businesses (id) ON DELETE RESTRICT"),
    ("store_links", "fk_store_links_linked_by_account_id_accounts", "FOREIGN KEY (linked_by_account_id) REFERENCES accounts (id) ON DELETE RESTRICT"),
    ("roles", "fk_roles_business_id_businesses", "FOREIGN KEY (business_id) REFERENCES businesses (id) ON DELETE RESTRICT"),
    ("business_members", "fk_business_members_business_id_businesses", "FOREIGN KEY (business_id) REFERENCES businesses (id) ON DELETE RESTRICT"),
    ("business_members", "fk_business_members_account_id_accounts", "FOREIGN KEY (account_id) REFERENCES accounts (id) ON DELETE RESTRICT"),
    ("business_members", "fk_business_members_role_id_roles", "FOREIGN KEY (business_id, role_id) REFERENCES roles (business_id, id) ON DELETE RESTRICT"),
)

SECURITY = """
GRANT USAGE ON SCHEMA public TO mgmt_runtime;
GRANT SELECT, INSERT, UPDATE ON accounts, account_identities, businesses, business_outlets, store_links, roles, business_members TO mgmt_runtime;
GRANT SELECT, INSERT, UPDATE, DELETE ON account_sessions TO mgmt_runtime;
GRANT EXECUTE ON FUNCTION mgmt_business(), mgmt_account(), mgmt_session(text) TO mgmt_runtime;

ALTER TABLE accounts ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS accounts_own ON accounts;
-- Akun hanya membaca dirinya sendiri; akun baru dibuat oleh alur masuk yang langsung memakai ID-nya.
CREATE POLICY accounts_own ON accounts USING (id = mgmt_account()) WITH CHECK (id = mgmt_account());

ALTER TABLE account_sessions ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS account_sessions_own ON account_sessions;
CREATE POLICY account_sessions_own ON account_sessions USING (account_id = mgmt_account()) WITH CHECK (account_id = mgmt_account());

ALTER TABLE businesses ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS businesses_member ON businesses;
-- Usaha terlihat bagi anggotanya, dan usaha aktif sesi selalu terlihat supaya pembuatannya bisa langsung diisi.
CREATE POLICY businesses_member ON businesses
  USING (id = mgmt_business() OR EXISTS (SELECT 1 FROM business_members m WHERE m.business_id = businesses.id AND m.account_id = mgmt_account() AND m.revoked_at IS NULL))
  WITH CHECK (id = mgmt_business());

ALTER TABLE business_members ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS business_members_scope ON business_members;
-- Keanggotaan sendiri terlihat lintas usaha (pemilih usaha); keanggotaan orang lain hanya di usaha aktif.
CREATE POLICY business_members_scope ON business_members
  USING (account_id = mgmt_account() OR business_id = mgmt_business())
  WITH CHECK (business_id = mgmt_business());

ALTER TABLE business_outlets ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS business_outlets_tenant ON business_outlets;
CREATE POLICY business_outlets_tenant ON business_outlets USING (business_id = mgmt_business()) WITH CHECK (business_id = mgmt_business());

ALTER TABLE roles ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS roles_tenant ON roles;
CREATE POLICY roles_tenant ON roles USING (business_id = mgmt_business()) WITH CHECK (business_id = mgmt_business());

-- Penarik data berjalan per usaha; alur masuk mencari tautan toko sebelum usaha diketahui, jadi baca dibuka dan tulis tetap per usaha.
ALTER TABLE store_links ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS store_links_read ON store_links;
DROP POLICY IF EXISTS store_links_write ON store_links;
DROP POLICY IF EXISTS store_links_change ON store_links;
CREATE POLICY store_links_read ON store_links FOR SELECT USING (true);
CREATE POLICY store_links_write ON store_links FOR INSERT WITH CHECK (business_id = mgmt_business());
CREATE POLICY store_links_change ON store_links FOR UPDATE USING (business_id = mgmt_business()) WITH CHECK (business_id = mgmt_business());

-- Identitas hanya dipetakan ke akun; tidak berisi data usaha.
ALTER TABLE account_identities ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS account_identities_read ON account_identities;
DROP POLICY IF EXISTS account_identities_write ON account_identities;
CREATE POLICY account_identities_read ON account_identities FOR SELECT USING (true);
CREATE POLICY account_identities_write ON account_identities FOR INSERT WITH CHECK (account_id = mgmt_account());
"""


def upgrade() -> None:
    op.execute(TIMEOUTS)
    op.execute(SCHEMA)
    for table, name, definition in FOREIGN_KEYS:
        op.execute(f"DO $$ BEGIN IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = '{name}') THEN ALTER TABLE {table} ADD CONSTRAINT {name} {definition}; END IF; END $$;")
    op.execute(SECURITY)


def downgrade() -> None:
    op.execute(TIMEOUTS)
    op.execute(
        "DROP TABLE IF EXISTS business_members, roles, business_outlets, store_links, account_sessions, account_identities, businesses, accounts CASCADE;"
        "DROP FUNCTION IF EXISTS mgmt_session(text), mgmt_business(), mgmt_account();"
    )
