"""Konfigurasi dari variabel lingkungan; nilai yang hilang atau lemah menghentikan layanan saat mulai."""

from pathlib import Path

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL

SERVICE_ROOT = Path(__file__).resolve().parents[2]
POSTGRES_SCHEMES = ("postgresql://", "postgres://")
PSYCOPG_SCHEME = "postgresql+psycopg://"
MIN_SECRET_LENGTH = 32


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=SERVICE_ROOT / ".env", env_file_encoding="utf-8", extra="ignore")

    # Alamat utuh (lokal) atau bagian-bagiannya (Railway); bagian dirangkai di sini supaya kata sandi berisi karakter apa pun tetap sah.
    database_url: str = ""
    database_host: str = ""
    database_port: int = Field(5432, ge=1, le=65535)
    database_user: str = ""
    database_password: str = ""
    database_name: str = ""
    # Kata sandi role mgmt_runtime; kosong hanya untuk lokal (koneksi pemilik berpindah role dengan SET ROLE), di Railway layanan menolak jalan.
    app_db_password: str = ""
    railway_deployment_id: str = ""
    # Alamat internal backend POS dan kunci layanan bersama; dipakai memeriksa akun toko saat masuk dan menarik data toko.
    pos_api_url: str = Field(..., min_length=1)
    pos_service_key: str
    # Kunci HMAC token halaman daftar (aturan 17.3); mengganti kunci hanya membuat token halaman yang sedang beredar ditolak.
    page_token_key: str
    # Sesi berhenti setelah 30 menit tanpa permintaan dan paling lama 12 jam (aturan 10.5.9).
    session_idle_minutes: int = Field(30, ge=5, le=30)
    session_absolute_minutes: int = Field(720, ge=30, le=720)
    # Masuk dengan "Ingat saya": tanpa batas menganggur, paling lama 30 hari (keputusan user, 13 Desember 2026).
    session_remember_days: int = Field(30, ge=1, le=30)
    # Cookie Secure tetap dipasang; peramban menerimanya di http://localhost untuk pengembangan.
    cors_origins: list[str] = []
    # Redis bersama backend kasir untuk cache saldo laporan; kosong berarti tanpa cache dan semua dibaca dari database.
    redis_url: str = ""
    enable_api_docs: bool = False

    @field_validator("database_url")
    @classmethod
    def _use_installed_driver(cls, url: str) -> str:
        """Railway memberi postgresql://, yang dibaca SQLAlchemy sebagai driver psycopg2 yang tidak terpasang."""
        for scheme in POSTGRES_SCHEMES:
            if url.startswith(scheme):
                return PSYCOPG_SCHEME + url[len(scheme) :]
        return url

    @model_validator(mode="after")
    def _database_address(self) -> "Settings":
        if self.database_url:
            return self
        if not (self.database_host and self.database_user and self.database_name):
            raise ValueError("Isi DATABASE_URL, atau DATABASE_HOST, DATABASE_USER, DATABASE_PASSWORD, dan DATABASE_NAME")
        address = URL.create(PSYCOPG_SCHEME.removesuffix("://"), self.database_user, self.database_password, self.database_host, self.database_port, self.database_name)
        self.database_url = address.render_as_string(hide_password=False)
        return self

    @field_validator("pos_service_key", "app_db_password", "page_token_key")
    @classmethod
    def _strong_secret(cls, value: str) -> str:
        if value and len(value) < MIN_SECRET_LENGTH:
            raise ValueError(f'POS_SERVICE_KEY, APP_DB_PASSWORD, dan PAGE_TOKEN_KEY minimal {MIN_SECRET_LENGTH} karakter; buat dengan: python -c "import secrets; print(secrets.token_urlsafe(48))"')
        return value

    @field_validator("pos_service_key")
    @classmethod
    def _required_key(cls, value: str) -> str:
        if not value:
            raise ValueError("POS_SERVICE_KEY wajib diisi, sama dengan MANAGEMENT_SERVICE_KEY di backend POS")
        return value

    @field_validator("page_token_key")
    @classmethod
    def _required_page_key(cls, value: str) -> str:
        if not value:
            raise ValueError('PAGE_TOKEN_KEY wajib diisi; buat dengan: python -c "import secrets; print(secrets.token_urlsafe(48))"')
        return value

    @field_validator("pos_api_url")
    @classmethod
    def _plain_url(cls, url: str) -> str:
        cleaned = url.strip().rstrip("/")
        if not cleaned.lower().startswith(("http://", "https://")):
            raise ValueError("POS_API_URL harus diawali http:// atau https://")
        return cleaned


# Nilai wajib datang dari variabel lingkungan, yang tidak terlihat oleh pemeriksa tipe.
settings = Settings()  # pyright: ignore[reportCallIssue]
