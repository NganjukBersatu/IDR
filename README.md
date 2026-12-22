# IDR

Backend sistem operasional IDR: kasir dan pesanan, stok dan resep, keuangan, absensi dan jadwal, SOP, serta tugas outlet. Satu layanan FastAPI melayani aplikasi mobile (`/v2`) dan web manajemen (`/web/management`).

Aturan kerja proyek ada di [`CLAUDE.md`](CLAUDE.md).

## Tumpukan
Python 3.12, FastAPI, SQLAlchemy 2, Alembic, PostgreSQL, Redis (opsional), penyimpanan berkas kompatibel S3 (opsional). Deploy di Railway.

## Menjalankan di komputer
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.example .env        # lalu isi DATABASE_URL dan JWT_SECRET_KEY (minimal 32 karakter)
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe scripts\create_owner.py --tulis    # membuat cabang pertama dan akun pemilik
.\.venv\Scripts\python.exe -m uvicorn server:app --reload
```

Dokumentasi API mati secara bawaan. Untuk pengembangan, set `ENABLE_API_DOCS=true` di `.env`, lalu buka `/docs`.

## Struktur
| Jalur | Isi |
|---|---|
| `backend/server.py` | Pintu masuk gabungan aplikasi mobile dan web manajemen |
| `backend/app/` | Aplikasi mobile (`auth`, `employee`, `operational`, `live`) dan logika bersama di `core/` |
| `backend/web/management/` | Web manajemen, satu folder per domain |
| `backend/alembic/versions/` | Migrasi database; rantai dimulai dari empat migrasi dasar `a0b1c2d3e401`–`e404` |
| `backend/scripts/` | `pra_deploy.py` (penjaga deploy), `create_owner.py`, `create_owner_remote.py`, dan `bootstrap_owner.py` (akun pemilik pertama) |

## Deploy
Susunan proyek Railway (backend, web admin, PWA, Postgres, Redis, dan bucket yang sudah tersambung) ada di `.railway/railway.ts`; tiap layanan dibangun Railpack menurut `railpack.json` di foldernya.

1. Pasang Railway CLI versi 5.42.1 atau lebih baru, lalu `railway login` dan `railway link` ke proyek klien ini.
2. `npm install railway` di akar repositori, supaya `.railway/railway.ts` bisa dibaca CLI.
3. `railway config plan` untuk melihat perubahan, lalu `railway config apply` untuk menerapkannya.
4. Isi `JWT_SECRET_KEY` layanan backend di Railway (minimal 32 karakter), dan buat domain publik untuk backend, web, dan pwa.
5. Buat akun pemilik pertama dari komputer sendiri: `python scripts/create_owner_remote.py` (tanya-jawab lewat `railway ssh`). Tanpa tanya-jawab: jalankan `python scripts/create_owner_remote.py --hash-saja`, isi `OWNER_USERNAME`, `OWNER_NAME`, `OWNER_BRANCH`, dan `OWNER_PASSWORD_HASH_B64` di variabel backend, lalu deploy; pra-deploy membuat akunnya sekali. Hapus variabel `OWNER_*` itu setelah akun jadi. Kata sandi tidak pernah dikirim ke server, hanya hash-nya.

Railway menjalankan `python scripts/pra_deploy.py` sebelum setiap deploy. Skrip itu menjalankan migrasi dalam satu transaksi, membandingkan jumlah baris dan jumlah uang sebelum dan sesudah, lalu membatalkan semuanya bila ada yang berbeda. Cek kesehatan di `/health`.

Sebelum deploy yang menjalankan migrasi penghapusan data, buat backup database.

## Versi dan catatan rilis
Versi dan ringkasan "Yang baru" milik klien ini; `copier update` tidak menimpanya.

| Bagian | Versi | Ringkasan |
|---|---|---|
| APK | `app/version.properties` (naikkan `versionName` dan `versionCode`) | `strings_release.xml` dan `ReleaseNotes.kt` |
| PWA karyawan | `pwa/version.json` | `strings_release.xml` dan `pwa/src/lib/features/release/release-notes.ts` |
| Web admin | `web/version.json` | `web/src/lib/text/admin-release.ts` dan `web/src/lib/features/release/release-notes.ts` |

Logo, ikon, splash, foto layar masuk, dan logo struk juga milik klien; daftar lengkapnya di `_skip_if_exists` template.

Setelah mengubah versi APK atau PWA, jalankan `npm run generate` di `web/` supaya halaman Unduhan ikut berubah.

## Mode demo untuk presentasi
Tombol **Coba mode demo** di layar masuk web admin menyalakan mode demo untuk seluruh sistem: web admin masuk sebagai Pemilik Demo, sedangkan tablet kasir dan aplikasi karyawan yang sudah tersambung ikut memakai data demo. Tombol **Keluar mode demo** di pita atas web admin menghapus semua data demo dan mengembalikan data asli.

- Isi demo dibuat sekali dari `backend/scripts/demo_catalog.json` dengan `python scripts/demo_snapshot.py`, lalu disimpan di `backend/demo/snapshot.json.gz` dan ikut deploy. Keduanya milik klien.
- Selama demo, data tinggal di skema sementara `demo` pada database yang sama; data asli tidak dibaca atau ditulis, dan skema itu dihapus saat keluar. Tanggal digeser otomatis supaya data selalu tampak terbaru.
- Demo tidak bisa dimulai selama masih ada sesi kasir asli yang terbuka.
- Untuk menyembunyikan tombolnya, isi `DEMO_ENABLED=false` di backend.

## Keamanan
- Jangan pernah menyimpan `.env` atau kredensial di repositori; hanya `backend/.env.example` yang boleh.
- Kata sandi hanya disimpan sebagai hash bcrypt.
- Login dibatasi: terlalu banyak kata sandi salah mengunci username untuk sementara.
