# Serah terima: Panduan, setup awal, dan setup per cabang (Management)

Dokumen ini ditulis oleh sesi Aira (Claude) pada 2026-12-13 untuk agent baru yang melanjutkan dan memfinalkan pekerjaan.
Isinya: (1) cara kerja dengan Safjar, (2) cara menyalakan lingkungan uji, (3) apa yang sudah dibangun, (4) fakta data yang sudah dibuktikan,
(5) apa yang SEHARUSNYA ada, (6) apa yang kurang atau salah, (7) keputusan yang menunggu Safjar, (8) daftar periksa final.

Setiap klaim diberi tanda: **[TERBUKTI]** (sudah dilihat di layar, database, atau kode), **[STATIS]** (hanya lolos svelte-check/ruff, belum dilihat di layar),
**[BELUM]** (belum diperiksa sama sekali, jangan dianggap benar).

---

## 1. Cara kerja dengan Safjar (wajib dibaca dulu)

Safjar adalah pemilik. Ia menguji sendiri dari tombol Management di web admin MJA ("saya audit, saya test dari awal"). Pemakai akhir Management
adalah pemilik usaha dan akuntan, bukan developer. Aturan global ada di `~/.claude/rules/` dan `~/.claude/CLAUDE.md`; yang paling sering menyangkut pekerjaan ini:

1. **Bahasa Indonesia, singkat, jelas.** Jangan menjelaskan alur lama panjang-panjang; Safjar marah bila ditanya balik atau dijelaskan, padahal yang ia minta adalah dikerjakan.
2. **Jangan bertanya balik berulang.** Satu pertanyaan tepat boleh bila memang ada keputusan yang miliknya. Jangan menafsirkan jawaban yang samar; tanyakan ulang (memori `ask-dont-interpret`).
3. **Jangan menebak.** Semua isi bawaan (bagan akun, kategori, urutan langkah, teks) wajib bersumber dari kode atau layar nyata (memori `evidence-before-building`).
4. **Pakai kata "sistem POS", bukan "kasir"** di teks pengguna. Angka yang disebut Safjar hanya contoh.
5. **Tidak memakai agent/subagent untuk menyelidiki kode** (aturan 8.7). Selidiki langsung.
6. **Git hanya atas perintah Safjar.** Jangan commit, push, stage, reset, stash tanpa diminta. Commit tanpa `Co-Authored-By` Claude (memori `no-claude-attribution`). Berkas bersama: stage hanya potongan milik sendiri (`stage-only-own-hunks`).
7. **Jangan membuat berkas tes, seed, data demo, atau script bantu** tanpa persetujuan. Cukup cek statis (svelte-check, ruff) lalu lapor.
8. **`.env` dan kredensial tidak dibaca.**
9. **Migrasi, seed, docker, dan server tidak dinyalakan tanpa diminta.** Di sesi ini Safjar sudah memberi izin menyalakan: backend POS 8032, web MJA 5175, web Management 5181, API Management 8040 (semua lokal). Worker sinkron, emulator, dan server lain TIDAK diizinkan tanpa perintah baru.
10. **Produksi dan `.railway` tidak disentuh** (memori `local-free-production-off-limits`, `never-touch-production-server`).
11. **Polling diharamkan** (`no-polling`): aliran data berbasis kejadian.
12. **UI harus familier dan profesional** untuk umur 20–80+, termasuk gangguan penglihatan: teks besar dan tegas, tanpa warna mencolok di bidang luas (`design-for-every-user`, `familiar-professional-ui`).
13. **Pemilik tanpa setup berat** (`zero-setup-for-owner`): data POS diolah otomatis; isian hanya untuk data yang memang tidak ada, opsional, satu ketuk.
14. **Tanpa kunci dari asumsi** (`no-locks-from-assumptions`): aturan per daerah (pajak, tarif) jadi setelan owner, tanpa bawaan tebakan.
15. **Template harus umum** (`template-must-be-general`): kafe dan resto sama-sama klien. Perubahan yang terlihat klien-spesifik: tanyakan.
16. Setiap perubahan `management/web/src` yang mau dilihat di layar HARUS disalin ke salinan 5181 (lihat bagian 2).
17. Safjar sering membaca hasil langsung di layar dan mengoreksi dengan kalimat pendek. Koreksi itu benar dalam hampir semua kasus; ikuti, jangan membela diri.

Sesi ini sudah dikoreksi Safjar pada hal-hal berikut (jangan diulang):
- "lepas tautan toko", bukan "lepas toko".
- Toko harus punya halaman detail (bukan hanya baris tabel).
- Panduan harus halaman sendiri di sidebar, BUKAN di Beranda.
- Urutan setup harus dimulai dari Bagan Akun (cek dulu), bukan dari mengisi saldo.
- Dasar-dasar (metode bayar, saldo awal, karyawan, aset, pinjaman, tagihan) milik CABANG, bukan usaha umum.
- Rekening bank/dompet digital harus dibuat SEBELUM memetakan metode bayar.
- Tur interaktif harus dipecah per bagian, bukan beruntun melewati semua halaman.
- Sekitar sorotan harus buram/redup agar fokus.
- Sistem untuk BANYAK cabang; data uji hanya satu cabang per usaha.
- Setelan awal harus bisa DIKOREKSI setelah disimpan (pesan terakhir; lihat bagian 6.1).

---

## 2. Lingkungan uji lokal

Jalur: `C:\project\cashier\Template_Cashier`. Bagian terkait: `template/` (POS), `clients/<klien>/`, `management/` (backend FastAPI + SQL mentah + RLS `mgmt_business()`, web SvelteKit).
Alias: `$mgmt` = `management/web/src/mgmt`, `$lib` = `template/web/src/lib`.

Scratchpad (`$SP`): `C:\Users\User\AppData\Local\Temp\claude\04cfc645226d0898\f979122b-6e85-4d90-8df4-63c2cf4311cf\scratchpad`
(di bash: `C:/Users/User/AppData/Local/Temp/claude/04cfc645226d0898/f979122b-6e85-4d90-8df4-63c2cf4311cf/scratchpad`). Bila folder ini hilang (pembersihan sistem), skrip di bawah harus dibuat ulang dari cara kerjanya.

| Layanan | Port | Cara menyalakan |
|---|---|---|
| Backend POS | 8032 | `BRAND_ASSET_BASE_URL=https://localhost:8443 ./run-pos-final-fg.sh` (di `$SP`) |
| Web admin MJA | 5175 | `./run-web-mja-fg.sh` (di `$SP`) |
| API Management | 8040 | `$SP/run-mgmt-fg.sh` |
| Web Management MJA | 5181 | `cd $SP/mgmt-mja/management/web && MANAGEMENT_BRAND_ANSWERS=/c/project/cashier/Template_Cashier/clients/mja/copier-answers.yml MANAGEMENT_API_URL=http://127.0.0.1:8040 node node_modules/vite/bin/vite.js dev --port 5181 --strictPort --host 127.0.0.1` |

- Web Management 5181 berjalan dari SALINAN (`$SP/mgmt-mja/management/web`), bukan dari repo, karena pustaka MJA dibekukan. Setelah mengubah `management/web/src` wajib:
  `cp -r management/web/src/. "$SP/mgmt-mja/management/web/src/"` (Vite memuat ulang otomatis; mengisi ulang sesi halaman bisa terjadi).
- **Restart API 8040** (matikan proses di 127.0.0.1:8040: `netstat -ano | grep "127.0.0.1:8040 .*LISTENING"`, `taskkill //PID <pid> //F //T`, lalu `./run-mgmt-fg.sh` di latar dengan `nohup`) **memutus sesi Management**. Masuk lagi: buka `http://toko-a.localhost:5175/`, klik tombol "Buka Management" di sidebar. Itu satu-satunya jalan masuk yang sah (halaman `/masuk` tanpa sesi sengaja tanpa kolom login).
- Web admin MJA hanya bisa dibuka di host `http://toko-a.localhost:5175` (tabel `store_domains` DB `storecheck`); `localhost:5175` polos ditolak ("Alamat ini tidak terdaftar").
- Akun uji: `pemilik` (role owner) toko `mja`. Kata sandinya sementara (saya yang memasangnya di sesi ini). **Hash asli disimpan di `$SP/pemilik-mja-old-hash.txt` dan BELUM dipulihkan.** Pulihkan setelah Safjar selesai menguji, kecuali ia bilang lain. Tulis dengan `printf '<sql>' | docker exec -i template-cashier-pg psql ...`; JANGAN menaruh hash `$2b$...` di dalam `sh -c "..."` ber-kutip ganda (shell merusaknya, login gagal).
- Izin Safjar (memori `test-login-and-db-allowed`): mengetik akun uji sendiri di emulator/PWA lokal dan membaca database uji lokal boleh.
- Database lokal: `docker exec template-cashier-pg sh -c 'psql -U "$POSTGRES_USER" -d management ...' </dev/null`. DB lain: `storecheck`, `mja`. Catatan: `psql` sebagai superuser melihat semua baris; web/API memakai RLS per usaha. Tabel `outlets` di DB `mja` terlihat kosong dari superuser karena RLS `app.store_id`; bukan berarti tidak ada cabang.
- Tab Chrome uji: tabId `811853777` (sesi Claude-in-Chrome). ID tab bisa berubah di sesi baru: panggil `tabs_context_mcp` dulu.
- Yang MATI dan tidak boleh dinyalakan tanpa perintah: worker sinkron Management, POS IDR 5176, IWA 5177/8034, web 5180, emulator Tablet_Uji. Emulator `Medium_Phone_API_37.0` dan vite 5252 milik proyek iwa-geprek (bukan milik sesi ini).
- Cek statis:
  - `cd management/web && npx svelte-check --threshold error 2>&1 | grep -v pos-web | grep ERROR` (kosong = baik; baseline 127 error semua di folder `pos-web`, bukan milik Management).
  - `cd management/backend && ../../.venv/Scripts/ruff.exe check app && ../../.venv/Scripts/ruff.exe format app`.
- Status sinkron: worker berputar tiap 300 detik; sinkron sukses sudah terjadi (`pos_sync_states.history`, MJA 19:50), lalu SATU 503 dari POS (`/daily` melewati 1000 ms; `cafe.query` dibatalkan) menandai `failing`. Karena worker mati, halaman detail toko menampilkan "Data toko ini belum bisa dibaca. Management akan mencoba lagi otomatis." Ini nyata, bukan bug tampilan, tetapi menyesatkan selama worker mati. Akar masalah 503 belum diselidiki. [BELUM]

---

## 3. Yang sudah dibangun di sesi ini

### 3.1 Backend (`management/backend/app`)

- `businesses/settings_routes.py` [TERBUKTI endpoint dipakai]: kueri `STORE_OUTLETS` (cabang + status saldo awal), `StoreOutletOut(id, name, opening_accounts, opening_assets, opening_updated_at)`; `StoreOut.outlets`. Setelah panduan per cabang dibangun, `opening_*` di sini **tidak lagi dipakai halaman** (halaman detail toko memakai `/v1/setup-guide/outlets`). Hapus atau pakai ulang; jangan dibiarkan jadi kode mati (aturan 7.1.3, 23.9).
- `businesses/routes.py` [TERBUKTI]: `MeOut.books_start_on: date | None` (hari pertama data POS usaha aktif) untuk membangun daftar bulan.
- `setup_guide/{__init__,service,routes}.py` (baru):
  - `GET /v1/setup-guide/steps` (izin `business.view`, `Cache-Control: no-store`): status 5 langkah usaha umum: `link_store`, `members`, `expense_categories`, `suppliers`, `close_books`.
  - `GET /v1/setup-guide/outlets`: per cabang aktif (join `store_links` aktif, `business_outlets.archived_at IS NULL`) → 7 langkah: `payment_methods` (done bila ada metode dan semua terpetakan; count = belum dipetakan), `opening_balances` (ada `opening_balance_lines` untuk cabang itu), `employees` (done bila ada karyawan dan semuanya punya tarif; count = tanpa tarif), `fixed_assets`/`loans`/`payables` (done bila ada; count = jumlah), `payroll_run` (ada `payroll_runs` approved tak void).
  - `app/main.py`: `include_router(setup_guide_router)`.
  - Aktif di 8040 (sudah di-restart). Respons terlihat di layar. [TERBUKTI]
- Perubahan lain yang bukan milik sesi ini ada di `git status` (banyak berkas `M` di `management/backend`); jangan dicampur saat commit.

### 3.2 Web (`management/web/src`)

- `routes/(app)/panduan/+page.svelte` (baru): kartu ringkasan "X dari Y langkah selesai", Card per tahap dengan tombol "Mulai panduan tahap ini" (memakai `begin` item pertama bila tidak null), per item judul + Badge Selesai/Belum (hanya bila punya `key`) + isi + tombol "Tunjukkan caranya" (bila `begin !== null`) + "Buka". [TERBUKTI di layar sebelum perubahan tahap cabang; sesudah perubahan: STATIS + sebagian layar]
- `routes/(app)/usaha/toko/[id]/+page.svelte` (baru): header dengan tombol kembali dan "Lepas tautan toko" (konfirmasi ketik nama toko); DetailList; Card "Langkah 1. Periksa Bagan Akun" (jumlah akun non-arsip, tombol buka); Card "Langkah 2. Lengkapi setiap cabang" → per cabang daftar 7 tugas (`startGuideText.branchTasks`) dengan status dari `/setup-guide/outlets`, tombol "Tunjukkan caranya" (`tour.start(begin, outlet.id)`) dan "Buka" (menyetel `ledgerFilter.outletId` lalu ke halaman). [TERBUKTI di layar]
- `routes/(app)/usaha/+page.svelte`: baris tabel toko membuka detail (`/usaha/toko/{id}`); kartu saldo awal lama dihapus.
- `routes/(app)/pembukuan/saldo-awal/+page.svelte`: cabang terpilih = `?cabang=` lalu `ledgerFilter.outletId` lalu cabang pertama.
- `mgmt/setup-guide/api.ts`: tipe dan `setupGuideApi.steps()/outlets()`.
- `mgmt/setup-guide/tour.svelte.ts`: kelas `Tour` (`active`, `index`, `step`, `range`, `start(at, outletId?)`, `next()` mengembalikan boolean, `previous()`, `stop()`); `tourSteps` = `startGuideText.walkthrough`; `stageRange(stage)`. Tur berhenti di langkah terakhir dari NOMOR `stage` yang sama (berurutan berdekatan).
- `mgmt/setup-guide/GuideTour.svelte`: overlay. Resolver sasaran: tanpa `target` → item sidebar (`aside a[href=…]`/`nav a[href=…]`); dengan `target` → elemen pertama di `main` (di luar `aside, nav`) bertipe `button, a[href], label, h1, h2, h3, [role=tab], th` yang teksnya DIAWALI `target` (label → kontrol terkait via `.control`). Menunggu elemen muncul lewat `MutationObserver` (maks 4 detik). Latar: `bg-black/25 backdrop-blur-sm` dengan `clip-path` evenodd membuat lubang di sasaran; cincin `border-4 border-warning-500`; badge nomor; kartu dialog di kanan/bawah sasaran, dijepit ke layar. Navigasi otomatis ke `step.href` bila pathname berbeda. [TERBUKTI di layar]
- `mgmt/nav.ts`: entri `/panduan` ("Panduan", ikon `ti-route`, izin `business.view`) tepat setelah Ringkasan Usaha.
- `mgmt/ledger/filter.svelte.ts` [TERBUKTI]: `months` kini dari bulan `books_start_on` sampai bulan ini (maks 60; usaha tanpa tanggal mulai: 24 bulan). Dipakai filter semua halaman pembukuan/laporan, Tutup Buku, dan pilihan masa pajak. Di layar Tutup Buku kini 9 bulan (April–Desember 2026).
- `mgmt/api.ts`: `Me.books_start_on`; `StoreOutlet`, `LinkedStore.outlets`.
- `mgmt/page-guides/default-guides.ts` baris ±41: "Lepas tautan toko".
- Teks semua di `mgmt/text.ts`: `businessText` (halaman Pengaturan Usaha dan detail toko), `startGuideText` (Panduan, tur, tugas cabang). Satu pintu teks; jangan menulis teks di komponen.

### 3.3 Struktur data panduan (`startGuideText` di `mgmt/text.ts`)

- `stages[]`: 7 kartu tahap. Item: `{ key, title, begin, body, href }`. `begin` = `id` langkah di `walkthrough` (string, mis. `'payment-map'`) atau `null`; sejak 2026-12-13 bukan indeks lagi.
- `walkthrough[]`: 28 langkah: `{ stage, href, target?, title, body }`. `stage` adalah nomor KELOMPOK tur (bukan nomor kartu); satu kelompok harus berurutan berdekatan.
- `branchTasks[]`: 7 tugas per cabang: `{ key, title, begin, href, required, doneText, todoText }`.
- Pemetaan nomor kelompok saat ini: 0 = tautan toko (langkah 0–2); 1 = anggota (3–4); 2 = fondasi (Bagan Akun, Akun baru, Rekening baru, Kategori, Pemasok: 5–9); 3 = metode bayar (10); 4 = saldo awal (11–14); 5 aset (15); 6 pinjaman (16); 7 tagihan (17); 8 pajak/komponen gaji (18–19); 9 karyawan (20); 10 hitung gaji (21); 11 pengecekan (22–24); 12 laporan/tutup buku (25–26).
- **Kerapuhan [TERBUKTI dari desain]:** `begin` memakai indeks numerik. Mengurutkan ulang `walkthrough` mematahkan semua `begin` diam-diam. Perbaikan yang disarankan: ganti `begin` dengan kunci langkah (mis. `stepKey: 'payment-map'`) dan cari indeksnya saat dibutuhkan.

---

## 4. Fakta data yang sudah dibuktikan

### 4.1 Milik cabang vs milik usaha (skema `management`)

Kolom `outlet_id` **NOT NULL** (milik cabang): `capital_movements`, `employees`, `fixed_assets`, `loans`, `opening_balance_lines`, `operating_expenses`, `other_receipts`, `payables`, `payroll_runs`, `tax_payments`, `pos_payment_methods`, `pos_attendance`, `pos_category_daily`, `pos_daily_summaries`, `pos_day_offs`, `pos_expenses`, `pos_ingredient_cards`, `pos_overtime`, `stock_revaluations`, `stock_valuations`, `ledger_recompute_requests`.
`outlet_id` **boleh kosong**: `suppliers` (satu pemasok bisa untuk semua cabang atau satu cabang), `journal_entries`, `journal_lines`, `pos_users`.
Milik usaha (tanpa `outlet_id`): Bagan Akun, `expense_categories`, anggota dan peran, `ledger_periods` (tutup buku per USAHA), `businesses.books_start_on`, `opening_balance_sets` (satu set per usaha, barisnya per cabang).
Kesimpulan yang disetujui Safjar: dasar usaha dilakukan sekali; dasar cabang diulang untuk tiap cabang.

### 4.2 Saldo awal

- **Siapa yang boleh menyimpan (`opening_balances/service.py:172-175`):** akun yang dibatasi cabang (`actor.outlet_ids` terisi) DITOLAK (`PERMISSION_DENIED`) karena saldo awal mencakup semua cabang. Hanya akun tanpa batas cabang yang boleh. Admin cabang tidak bisa mengisi saldo awal cabangnya sendiri. Perlu diputuskan apakah itu yang diinginkan (lihat 7), dan panduan harus menandainya bagi admin cabang.
- Tanggal saldo awal harus sama dengan tanggal kasir bila data kasir ada (`OPENING_DATE_FOLLOWS_CASHIER`); itu sebabnya kolomnya read-only.
- Satu `opening_balance_sets` per usaha; `opening_balance_lines` per (cabang, akun). Tanggal = sehari sebelum `books_start_on` (diambil dari data POS pertama, mis. 02/04/2026 untuk data mulai 2026-04-03); kolom tanggal di layar read-only. Modal Pemilik adalah penyeimbang otomatis.
- Menyimpan = `UPDATE opening_balance_sets` (version + 1), `DELETE` semua baris lama, `INSERT` baris baru, lalu jurnal diposting ulang (`opening_balances/service.py:170–201`). **Tidak ada riwayat versi** (set lama langsung hilang). Kotak isian berasal dari Bagan Akun (non-arsip, jenis asset/liability/equity, bukan owner_capital).
- Kas harian laci hanya terbentuk dari pergerakan harian (`ledger/daily.py`); Kas Laci/Uang Belanja karena itu muncul di kotak isian saldo awal, sementara banner halaman berbunyi "Persediaan, kas laci, dan bon kasir sejak hari pertama data kasir sudah masuk otomatis dan tidak perlu diisi di sini." **Keduanya bertentangan.** [TERBUKTI di layar dan kode]
- POS punya setelan cabang `cash_float` dan `spending_float` (tabel `outlets`, DB POS). **Sudah diperiksa di kode POS** (`template/backend/app/core/finance/session_control.py:122-125`, `models/outlet.py:34-35`): keduanya adalah RENCANA per shift, bukan saldo akuntansi. Saat shift dibuka, nilainya disalin ke sesi kas sebagai `planned_float` (kas laci yang direncanakan) dan `planned_shopping` (belanja yang direncanakan). Jadi **bukan** modal awal akun Kas Laci/Uang Belanja. Dugaan sebelumnya ("angka itu perlu dibawa ke saldo awal") **SALAH** dan jangan dikerjakan. Tidak ada kode Management yang membacanya, dan memang tidak perlu untuk saldo awal.

### 4.3 Periode dan tutup buku

- `ledger_periods(business_id, month_start, closed_at, closed_by_account_id)`: per usaha, tanpa `outlet_id`. Daftar bulan lama = 24 bulan dari hari ini (tidak peduli data POS). Sudah diperbaiki di sisi daftar bulan (3.2). Tutup buku per cabang TIDAK ada dan tidak diusulkan sebelum Safjar memutuskan.
- **Perilaku bulan tertutup (sudah dibaca, `ledger/posting.py:169-180`, fungsi `open_date`):** memposting jurnal ke bulan yang sudah ditutup TIDAK ditolak. Tanggalnya dipindah ke tanggal 1 bulan terbuka pertama sesudahnya, dan tanggal asli disimpan di `original_date` (rancangan 8.3: "perubahan dari kasir untuk bulan itu dicatat di bulan berikutnya", sama dengan teks di halaman Tutup Buku). Konsekuensi untuk koreksi saldo awal: koreksi yang tanggalnya jatuh di bulan tertutup masuk ke bulan terbuka berikutnya, bukan menulis ulang bulan lama. Pengguna harus diberi tahu ini sebelum menyimpan.
- **Jurnal saldo awal punya riwayat revisi sendiri:** `save()` membalik jurnal revisi lama dan menulis revisi baru (`journal_entries.revision`, `reverses_entry_id`). Yang hilang hanya ISIAN formulirnya (`opening_balance_lines` dihapus lalu diisi ulang).

### 4.4 Data uji

- Dua usaha uji di `management`: "MJA Coffee" dan "Toko Bunga", masing-masing hanya punya satu cabang, dua-duanya bernama "MJA Coffee Renon". Cabang itu belum punya satu pun langkah Selesai. 4 metode bayar belum dipetakan. 34 akun Bagan Akun. Data POS: 2026-04-03 sampai 2026-12-12, 244 hari.
- Hanya satu cabang → semua perilaku multi-cabang **belum teruji** [BELUM].

---

## 5. Apa yang SEHARUSNYA ada (rancangan ideal, dengan alasan)

Prinsip: pemilik/akuntan baru, dari kosong, harus tahu (a) apa yang dilakukan lebih dulu, (b) di halaman mana, (c) tombol apa, (d) apakah sudah beres. Status "beres" harus dihitung dari data, tidak dari klaim.

### 5.1 Urutan (dengan alasan)

**A. Sekali per usaha**
1. **Tautkan toko dan tunggu data pertama.** Tanpa data POS tidak ada cabang, tanggal mulai, atau metode bayar. Alasan: semua langkah cabang bergantung pada ini.
2. **Anggota dan peran.** Alasan: akuntan harus bisa masuk dengan hak yang tepat sebelum ia mengisi apa pun; batas cabang per anggota ditentukan di sini.
3. **Periksa Bagan Akun.** Alasan: seluruh angka (kotak saldo awal, pemetaan metode bayar, kategori beban) berpijak pada daftar akun; mengganti setelah ada angka mahal. Safjar sudah menegaskan: Bagan Akun harus yang PERTAMA dilihat. Di halaman ini pemilik harus diberi tahu bahwa bagan bawaan sudah berisi akun dan perlu dicocokkan dengan gaya pembukuan akuntannya.
4. **Rekening bank dan dompet digital.** Alasan: harus ada sebelum dipetakan dan sebelum saldo awal (isian "Bank dan Dompet Digital").
5. **Kategori pengeluaran** (dan akun beban per kategori) dan **pemasok**. Alasan: dipakai saat mencatat pengeluaran dan tagihan.
6. **Aturan pajak dan komponen gaji** (milik usaha, aturan daerah tidak boleh di-hardcode; lihat memori `no-locks-from-assumptions`). Catatan: kepemilikan tarif pajak (usaha atau cabang) BELUM diperiksa [BELUM].

**B. Diulang untuk setiap cabang** (di detail toko)
7. **Petakan metode bayar ke akun** (tunai → Kas Laci, QRIS/transfer → rekening). Alasan: tanpa ini penjualan non-tunai tidak punya akun tujuan.
8. **Saldo awal** (kas laci, uang belanja, kas pemilik, bank, piutang, persediaan, aset, kewajiban, modal). Alasan: posisi awal sebelum data POS pertama; selisih jatuh ke Modal Pemilik.
9. **Karyawan dan tarif gajinya** (gaji pokok, upah lembur per jam, dan potongan per hari tidak masuk diisi per karyawan; kehadiran, lembur, dan denda terlambat dari kasir).
10. **Aset tetap, pinjaman berjalan, tagihan belum dibayar** (opsional: "Lewati bila tidak ada").
11. **Gaji pertama** (hitung, periksa, setujui).
12. **Modal pemilik** (setoran modal berikutnya, `capital_movements`): kode lama `financial_statements/setup_steps.py` punya langkah `capital`; di daftar cabang baru langkah ini HILANG. Perlu diputuskan apakah dikembalikan (lihat 6.3).

**C. Pengecekan dan rutin**
13. Neraca saldo seimbang; stok cocok dengan sistem POS; saldo Kas Laci di Buku Besar sama dengan uang fisik; baca Laporan Keuangan; Tutup Buku tiap bulan.

### 5.2 Perilaku tur interaktif yang diminta Safjar

- Lingkaran kuning di elemen NYATA halaman + nomor langkah + kartu penjelasan + tombol Berikutnya (gambar referensi #98).
- Sekitar elemen buram dan redup; elemen yang disorot tajam dan tetap bisa diklik/diisi.
- Dipecah per bagian (satu tahap = satu tur), selesai di akhir bagian, tidak beruntun melewati bagian lain.
- Tombol "Tunjukkan caranya" di tiap butir; "Mulai panduan tahap ini" di tiap kartu tahap.
- Dua jalur: tahap usaha (kartu di Panduan) dan tugas cabang (detail toko). Tur cabang harus membuka halaman dengan cabang itu sudah terpilih.

### 5.3 Dasar per cabang yang sebaiknya ada di detail toko

Status ringkas per cabang (Selesai/Belum untuk yang wajib; jumlah untuk yang opsional), tautan "Tunjukkan caranya" dan "Buka", dan keterangan asal setiap angka. Setelah ada banyak cabang: nama cabang yang sama harus bisa dibedakan (misalnya menambah kode atau toko induk).

---

## 6. Yang kurang atau salah (daftar kerja, urut prioritas)

### 6.1 Setelan awal harus bisa DIKOREKSI (permintaan terakhir Safjar, belum dikerjakan)
Safjar: "dan bisa dikoreksi paham?" (konteks: saldo awal per cabang). Yang sudah ada: saldo awal bisa disimpan ulang (menimpa). Yang kurang, dari kode:
1. **Isian formulir tidak punya riwayat** (jurnal akuntansinya punya, lihat 4.3). `DELETE_LINES` menghapus baris lama; tidak ada tabel versi untuk isian. Riwayat yang bisa ditampilkan dengan murah: baca revisi jurnal saldo awal (`source_type='opening_balance'`) per cabang, tanpa tabel baru. Putuskan apakah itu cukup sebelum membuat tabel riwayat. Permintaan Safjar sebelumnya: "harusnya tampil setelah kamu isi di halaman detail ini riwayatnya kan". Perlu tabel riwayat (set + baris + siapa + kapan + alasan) dan tampilan riwayat di detail cabang. Perubahan skema: ikuti expand → migrate → contract (aturan 4.12), migrasi belum dijalankan di produksi digabung ke berkas migrasi yang ada.
2. **Koreksi setelah bulan ditutup:** sudah dirancang di sistem (4.3): jurnal pindah ke bulan terbuka berikutnya. Yang kurang hanya pemberitahuan ke pengguna di formulir saldo awal sebelum menyimpan.
3. **Koreksi harus per cabang**, tidak menimpa cabang lain: saat ini satu `opening_balance_sets` per usaha dengan satu `version`; menyimpan satu cabang memakai `version` set bersama. Dua akuntan yang mengedit dua cabang berbeda saling bentrok (412). Perlu diputuskan: version per cabang atau tetap per usaha.
4. Koreksi metode bayar, kategori, aset, pinjaman, tagihan, karyawan: halaman daftar masing-masing sudah punya ubah/arsip; yang kurang adalah petunjuk di panduan ("bisa diubah kapan saja, dengan dampaknya").
5. Konfirmasi dan Urungkan untuk aksi berisiko (aturan 6.17, 6.18).

### 6.2 Banner Kas Laci vs kotak isian (keputusan Safjar tertunda)
Pilihan: (a) sembunyikan akun kas harian (Kas Laci, Uang Belanja) dari kotak isian saldo awal; atau (b) ubah banner agar jujur ("Isi modal kas laci awal di sini; transaksi harian otomatis"). `cash_float`/`spending_float` TIDAK menjadi nilai awal (lihat 4.2: itu rencana per shift). Alasan kotak itu ada: kas laci di Management hanya terbentuk dari pergerakan harian (`ledger/daily.py`), jadi uang yang sudah ada di laci SEBELUM data POS pertama hanya bisa masuk lewat saldo awal. Pemilik tahu angka itu; sistem tidak. Rekomendasi Aira (bukan keputusan): pilihan (b), karena (a) membuat posisi kas awal tidak bisa dicatat.

### 6.3 Langkah yang mungkin terlewat di daftar cabang
- **Modal pemilik per cabang** (`capital_movements`, kode lama `setup_steps.py` langkah `capital`).
- **Stok awal / Persediaan**: akun 1-1300 di saldo awal harus cocok dengan nilai stok dari POS (`pos_ingredient_cards`, `stock_valuations`); belum diperiksa [BELUM].
- Hak akses per cabang untuk anggota: ada di fitur peran, belum dicoba [BELUM].
- Tarif pajak penjualan: dimiliki usaha atau cabang? [BELUM].

### 6.4 Kerapuhan dan utang di kode panduan
1. `begin` numerik di `startGuideText` (3.3): ganti dengan kunci.
2. `StoreOutlet.opening_*` di `settings_routes.py` dan `api.ts` (kode mati setelah detail toko pindah ke `/setup-guide/outlets`).
3. Beranda (`routes/(app)/+page.svelte`) masih punya kartu "Langkah berikutnya" lama (`financial_statements/setup_steps.py`: opening_balances, capital, pay_terms). Safjar tidak mau panduan di Beranda. Duplikat dengan Panduan baru; nasibnya diputuskan Safjar (hapus, atau tinggal satu tautan ke Panduan).
4. Resolver tur memilih elemen PERTAMA yang teksnya diawali `target`: "Masuk ke" hanya menyorot pilihan pertama dari 4 metode bayar; kalimat langkah harus menyebutnya ("untuk setiap metode, ...") dan idealnya tur berputar tiap metode. Teks yang diawali sama (mis. "Akun") bisa salah sasaran; pakai target yang unik.
5. Tur tidak melanjutkan setelah muat ulang halaman; tidak ada penutupan dengan Esc dan penjebakan fokus di kartu (aturan 6.18.5, 6.25) [BELUM diperiksa; kemungkinan kurang].
6. Teks langkah ditulis dari daftar tombol di layar, bukan dari uji tiap alur. Setiap `body` di `walkthrough` perlu dicocokkan dengan perilaku halamannya (contoh yang pernah salah: "Tanggal saldo awal" menyuruh mengisi padahal otomatis; sudah diperbaiki).
7. Status "Selesai" tidak punya arti untuk: pengecekan (neraca saldo, stok, kas), baca laporan, aturan pajak, komponen gaji. Mereka tidak punya data untuk dihitung; jangan diberi badge palsu.
8. `GuideTour` memakai `getBoundingClientRect` + `scrollIntoView` instan; layar sempit/HP belum diuji [BELUM]. Panduan berguna untuk pemakai HP; uji lebar 320 px.
9. `OutletSteps` mengembalikan SEMUA cabang usaha aktif; halaman detail hanya menampilkan cabang milik toko itu. Aman, tetapi hak akses per cabang (`actor.reaches_outlet`) TIDAK diterapkan di endpoint `/setup-guide/outlets` seperti di `/me`. Pembatasan anggota per cabang bisa bocor nama cabang. Perbaiki sebelum rilis [TERBUKTI dari kode].
10. `listColumns.store`/label dan teks daftar di `text.ts` perlu satu pass bahasa profesional (aturan 2.6): beberapa teks tur memakai bentuk perintah singkat; cek konsistensi "Klik"/"Pilih".

### 6.5 Sinkron dan status
- Worker mati → semua status toko "belum bisa dibaca". Selidiki akar 503 `/daily` (batas 1000 ms; aturan 4.1: query maks 500 ms) sebelum menyatakan status sinkron bisa dipercaya.
- Ringkasan Usaha menampilkan banner "barang masuk Rp 12.994.299 belum dicatat" (dari data uji); alurnya belum ditelusuri.

---

## 7. Keputusan yang menunggu Safjar (jangan diputuskan sendiri)

1. Banner Kas Laci vs kotak isian (6.2): sembunyikan akun kas dari kotak isian, atau ubah isi banner (rekomendasi Aira: ubah banner).
2. Riwayat saldo awal: bentuk dan masa simpan (6.1).
3. Nasib kartu "Langkah berikutnya" di Beranda (6.4.3).
4. Tutup buku per cabang (diusulkan tidak sekarang; perlu keputusan bila ada usaha multi-cabang yang mulai pada tanggal berbeda).
5. Modal pemilik sebagai langkah cabang (6.3).
6. Apakah worker sinkron boleh dinyalakan (agar status toko benar).
7. Pemulihan hash `pemilik` (2) — kapan.
8. Admin cabang (akun berbatas cabang) tidak bisa menyimpan saldo awal: sengaja atau perlu dibuka per cabang?
9. Commit/push: seluruhnya hak Safjar; berkas perubahan sesi ini bercampur dengan perubahan lain di `git status`.

---

## 8. Daftar periksa final (urutan kerja yang disarankan untuk agent baru)

1. Baca bagian 1 dan 2; nyalakan API 8040, web 5181 (+ 5175 untuk masuk), masuk lewat tombol Management. Jangan menyalakan worker/emulator.
2. Pastikan `svelte-check` (127 baseline) dan `ruff` bersih sebelum mengubah apa pun.
3. Buka dan lihat langsung tiap halaman setup dari Bagan Akun sampai Tutup Buku. Catat yang tidak sesuai bagian 5.
4. Ganti `begin` numerik dengan kunci langkah (6.4.1); jalankan semua tur satu per satu di layar (28 langkah + 7 tugas cabang). Perbaiki sasaran yang salah dan teks yang tidak cocok.
5. Terapkan `reaches_outlet` pada `/setup-guide/outlets` (6.4.9).
6. Buat cabang uji kedua di database LOKAL (izin lokal bebas) untuk menguji: daftar dua cabang, status berbeda per cabang, tur berpindah cabang, dua cabang bernama sama. Jangan menyentuh produksi.
7. Setelah Safjar memutuskan: riwayat dan koreksi saldo awal (6.1), banner kas (6.2), langkah modal (6.3).
8. (Selesai diperiksa: `cash_float`/`spending_float` adalah rencana per shift, BUKAN saldo awal. Jangan dibawa ke saldo awal.)
9. Bersihkan kode mati (6.4.2), selaraskan Beranda (6.4.3).
10. Uji layar sempit (320 px), pembaca layar/keyboard (Esc, fokus), dan teks diperbesar 200%.
11. Review diri sendiri sesuai 23.2; laporkan hanya yang diverifikasi dan sebut yang belum (aturan 8.11).
12. Pulihkan hash kata sandi `pemilik` setelah Safjar selesai menguji, kecuali ia memutuskan lain.
13. Jangan commit/push. Bila Safjar memerintahkan commit: potongan milik sendiri saja (`git add -p`/`git apply --cached`), tanpa `Co-Authored-By` Claude.

---

## 9. Referensi cepat berkas

Backend: `management/backend/app/setup_guide/{service,routes}.py`, `businesses/{routes,settings_routes}.py`, `opening_balances/service.py`, `financial_statements/setup_steps.py`, `ledger/{posting,routes,daily}.py`.
Web: `management/web/src/mgmt/{text.ts,api.ts,nav.ts}`, `mgmt/setup-guide/{GuideTour.svelte,tour.svelte.ts,api.ts}`, `mgmt/ledger/filter.svelte.ts`, `routes/(app)/{panduan,usaha,usaha/toko/[id],pembukuan/saldo-awal}/+page.svelte`.
Memori (konteks keputusan sebelumnya): `~/.claude/projects/C--project-cashier-Template-Cashier/memory/` — terutama `management-checkpoint-2026-12-06.md`, `evidence-before-building.md`, `test-login-and-db-allowed.md`, `zero-setup-for-owner.md`, `no-locks-from-assumptions.md`, `familiar-professional-ui.md`.
Log percakapan lengkap sesi ini: `C:\Users\User\.claude\projects\C--project-cashier-Template-Cashier\f979122b-6e85-4d90-8df4-63c2cf4311cf.jsonl`.

---

## 10. Peta menu sidebar lengkap dan kecocokannya dengan Panduan (ditambahkan setelah pemeriksaan ulang)

Sumber: `management/web/src/mgmt/nav.ts` (dibaca langsung). Permintaan Safjar yang belum tuntas dari sesi ini: "alur dari semua yang ada di sidebar, apa yang seharusnya, jangan hanya berpatokan pada apa yang ada". Bagian 5 baru menutup setup awal; bagian ini mendaftar SEMUA menu supaya agent baru bisa memeriksa satu per satu. Kolom "Di panduan?" menyatakan apakah menu itu tersentuh `walkthrough`/`stages` sekarang.

| Menu | Rute | Izin | Fungsi seharusnya | Di panduan? |
|---|---|---|---|---|
| Ringkasan Usaha | `/` | business.view | Ringkasan keadaan usaha + hal yang butuh tindakan | Tidak (kartu "Langkah berikutnya" lama masih ada, lihat 6.4.3) |
| Panduan | `/panduan` | business.view | Urutan setup dari kosong | — |
| Laporan Keuangan | `/laporan/laporan-keuangan` | ledger.view | Laba rugi + perubahan modal (+ posisi keuangan, arus kas) dalam satu halaman cetak | Ya (langkah "Baca laporan keuangan") |
| Laba Rugi, Perubahan Modal, Beban Operasional, Laba per Menu, Posisi Keuangan, Arus Kas | `/laporan/*` | ledger.view | Laporan terpisah per jenis | Tidak |
| Proyeksi Kas, Proyeksi Laba | `/laporan/proyeksi-kas`, `/laporan/proyeksi-laba` | ledger.view | Proyeksi ke depan | Tidak |
| Pajak | `/pajak` (+ `/pajak/setor`) | ledger.view | Rekap per masa pajak, simulasi tarif, riwayat setoran, catat setoran | Ya (1 langkah) |
| Pengeluaran | `/pengeluaran` | operating_expense.record | Mencatat dan mengklasifikasi pengeluaran dari POS dan manual | Tidak |
| Kategori Pengeluaran | `/kategori-pengeluaran` | expense_category.manage | Kategori + akun beban | Ya |
| Tagihan | `/tagihan` | payable.record | Tagihan pemasok yang belum dibayar | Ya (tugas cabang) |
| Pemasok | `/pemasok` | supplier.manage | Daftar pemasok (usaha atau cabang) | Ya |
| Penerimaan Lain | `/penerimaan-lain` | other_receipt.record | Uang masuk di luar penjualan POS | Tidak |
| Modal | `/modal` | ledger.view | Setoran/penarikan modal pemilik (`capital_movements`, per cabang) | **Tidak** (lihat 6.3) |
| Pinjaman | `/pinjaman` | ledger.view | Pinjaman berjalan dan cicilannya | Ya (tugas cabang) |
| Proses Gaji | `/penggajian` | payroll.view | Hitung, periksa, setujui gaji | Ya (tugas cabang) |
| Karyawan | `/penggajian/karyawan` | payroll.view | Karyawan dan tarif gaji | Ya (tugas cabang) |
| Komponen (Tunjangan dan Potongan) | `/penggajian/komponen` | payroll.view | Komponen gaji | Ya |
| Catat Jurnal | `/pembukuan/catat-jurnal` | ledger.record | Jurnal manual | Tidak |
| Jurnal Umum | `/pembukuan/jurnal` | ledger.view | Daftar jurnal (otomatis dan manual) | Tidak |
| Buku Besar | `/pembukuan/buku-besar` | ledger.view | Mutasi per akun | Ya (pengecekan kas laci) |
| Neraca Saldo | `/pembukuan/neraca-saldo` | ledger.view | Debit = kredit | Ya (pengecekan) |
| Mutasi Stok | `/pembukuan/mutasi-stok` | ledger.view | Stok bahan: awal, masuk, keluar, akhir, nilai | Ya (pengecekan) |
| Aset Tetap | `/aset` | ledger.view | Aset, penyusutan, pelepasan | Ya (tugas cabang) |
| Hutang dan Piutang | `/hutang-piutang` | ledger.view | Ringkasan kewajiban/tagihan ke usaha | **Tidak** |
| Bagan Akun | `/pembukuan/akun` | ledger.view | Daftar akun | Ya |
| Metode Bayar | `/pembukuan/metode-bayar` | ledger.view | Pemetaan metode bayar POS ke akun, rekening baru | Ya |
| Tutup Buku | `/pembukuan/tutup-buku` | ledger.view | Kunci bulan | Ya |
| Anggota dan Peran | `/anggota` | member.manage | Undang, peran, batas cabang | Ya |
| Pengaturan Usaha | `/usaha` (+ `/usaha/toko/{id}`) | business.manage | Identitas, toko tertaut, detail toko | Ya |
| Akun | `/akun` | (profil) | Profil dan sesi sendiri | Tidak |

**Temuan dari tabel ini [TERBUKTI dari kode, belum dilihat semuanya di layar]:**
1. **Saldo Awal (`/pembukuan/saldo-awal`) tidak ada di sidebar.** Rute dan halamannya ada, tetapi satu-satunya jalan masuk wajar adalah dari detail toko (dan tur). Putuskan dengan Safjar: tetap tersembunyi (alur dikendalikan dari detail toko, sesuai arahannya "saldo awal ada di dalam cabang"), atau diberi tautan di Pembukuan. Jika tetap tersembunyi, pastikan halaman itu tidak bisa dibuka tanpa memilih cabang secara jelas dan bahwa tombol "Panduan" di halaman itu tetap menjelaskan jalan masuknya.
2. **Menu yang tidak tersentuh Panduan:** Pengeluaran, Penerimaan Lain, Modal, Hutang dan Piutang, Catat Jurnal, Jurnal Umum, enam laporan terpisah, dua proyeksi, Akun. Sebagian memang rutin (bukan setup), tetapi "dari kosong sampai berjalan" perlu bagian "Mulai mencatat sehari-hari" (Tahap 8 yang belum ada): bagaimana pengeluaran dari POS terklasifikasi, kapan perlu Catat Jurnal, di mana melihat Hutang dan Piutang, bagaimana Modal dan Penerimaan Lain dicatat. Isi tahapnya harus bersumber dari perilaku halaman, bukan tebakan.
3. **Izin berbeda-beda per menu.** Panduan tampil untuk `business.view`, tetapi langkahnya mengarah ke halaman yang butuh izin lain (mis. `/anggota` butuh `member.manage`, `/usaha` butuh `business.manage`, Tutup Buku `ledger.view`). Bila akuntan tanpa `member.manage` menekan "Tunjukkan caranya" pada langkah anggota, tur akan membawanya ke halaman yang ditolak. Panduan harus menyembunyikan atau menandai langkah di luar izin pemakai (aturan 6.28.1–3). [BELUM dibuat]
4. **Panduan bagi pemakai selain pemilik.** Akuntan bukan pemilik: langkah tautan toko dan lepas tautan hanya milik `business.manage`. Tinjau tampilan Panduan per peran.
5. **Halaman "Hutang dan Piutang" dan "Aset Tetap" berada di grup Pembukuan** padahal Aset adalah dasar cabang (setup) — pertimbangkan apakah letak menu ini sudah sesuai alur yang diinginkan Safjar (pertanyaan terbuka, bukan keputusan).

## 11. Alur masuk (dari POS ke Management), untuk konteks

1. Pemilik membuka web admin sistem POS (`toko-a.localhost:5175/admin/...`) dan menekan tombol "Buka Management" di sidebar.
2. POS membuat tiket; browser dialihkan ke Management (`localhost:5181/masuk?...`); tiket ditukar menjadi sesi (`entry/service.py`, `redeem`).
3. Bila toko belum tertaut ke usaha: halaman "Tautkan toko ke usaha" (`POST /v1/session/link`); pemilik memilih atau membuat usaha tujuan.
4. Setelah tertaut, worker sinkron menarik data POS per cabang tiap 300 detik; status ada di `pos_sync_states`.
5. Halaman `/masuk` tanpa sesi sengaja tanpa kolom login (pesan: "Buka Management lewat tombol Management di web admin"). Safjar menganggap jalur masuk ini sudah jelas (katanya: "antara jalur masuk sudah jelas adanya").
6. Memulai ulang API 8040 memutus sesi; pemakai harus mengulang dari langkah 1.

## 12. Koreksi atas klaim di bagian lain dokumen ini

- Klaim bagian 2 dan 11 "restart API 8040 memutus sesi Management" SALAH (2026-12-14): sesi tersimpan di tabel `account_sessions`, jadi tetap hidup setelah restart. Yang memutus adalah batas menganggur 30 menit (`core/access/sessions.py`).

- Klaim lama "perilaku koreksi setelah bulan tertutup belum diperiksa" sudah diganti dengan hasil membaca `posting.py:169-180` (4.3).
- Klaim lama "cash_float/spending_float mungkin saldo awal" terbukti SALAH (4.2). Aira sempat mengusulkannya ke Safjar sebagai langkah berikutnya; usul itu dicabut.
- Bagian 6.4.9 (pembatasan cabang di `/setup-guide/outlets`) disimpulkan dari: `routes.py` hanya memakai `requires("business.view")`, sedangkan `/me` menyaring dengan `actor.reaches_outlet`. Saya belum menguji dengan anggota berbatas cabang.
- Daftar kolom `outlet_id` di 4.1 diambil dari `information_schema` di database lokal pada 2026-12-13; migrasi yang belum dijalankan di produksi bisa membuatnya berbeda.
- Angka "28 langkah" dan indeks `begin` di bagian 3.3 benar pada saat ditulis; buka `startGuideText` untuk keadaan terkini.
- Kalimat "dua usaha uji punya satu cabang" berlaku untuk database lokal saat ini saja.

## 13. Pembagian kerja dan agent lain (siapa yang mengerjakan apa)

- **Wilayah dokumen ini:** hanya `management/` (backend `app/setup_guide`, `businesses`, `opening_balances`; web `mgmt/setup-guide`, `routes/(app)/panduan`, `routes/(app)/usaha`, `mgmt/ledger/filter.svelte.ts`, `mgmt/text.ts`). Perubahan di `template/` atau `clients/` bukan bagian pekerjaan ini; bila terpaksa menyentuhnya, kabari Safjar lebih dulu (aturan 01.2).
- **Sesi lain yang aktif:** sesi "Template-cashier dan perbaikan iwa geprek" (proyek iwa-geprek) hanya membaca dan menanyakan bentuk tur Panduan karena Safjar ingin memasangnya juga di IWAGEPREK. Jawaban sudah dikirim (berkas tur, tanpa pustaka tambahan, belum stabil, bagian multi-tenant tidak perlu dibawa). Jangan menyunting berkas sesi itu. Setelah langkah tur stabil (butir 4 di daftar periksa), kabari sesi itu lewat SendMessage bahwa berkas siap diambil; yang bisa dipakai ulang hanya `GuideTour.svelte` dan `tour.svelte.ts`.
- **Pertanyaan:** sesi pendamping bertanya ke sesi pilot, bukan ke Safjar (memori `questions-go-to-pilot`). Bila agent ini adalah pilot, bertanya ke Safjar boleh tetapi satu pertanyaan tepat per kali, dengan rekomendasi.
- **Status pekerjaan:** semua yang ada di dokumen ini BELUM final. Hanya agent yang mengerjakan yang boleh menandai bagian selesai (aturan 01.2), dan hanya setelah diverifikasi di layar. Yang diverifikasi di layar pada sesi ini: lihat tanda [TERBUKTI] di bagian 3.
- **Urutan beban kerja yang realistis:** (a) perbaikan yang tidak butuh keputusan Safjar: `begin` → kunci, izin cabang di `/setup-guide/outlets`, izin per peran di Panduan, kode mati `StoreOutlet.opening_*`, uji dua cabang, uji tur satu per satu; (b) yang butuh keputusan: bagian 7.

---

## 14. PERINTAH untuk agent yang melanjutkan (baca ini sebelum bagian lain)

Perintah dari Safjar lewat Aira, 2026-12-13: dokumen ini ditulis oleh sesi yang konteksnya sudah terlalu panjang dan kemungkinan masih ada yang tertinggal atau keliru. Karena itu tugas pertamamu BUKAN langsung membangun, melainkan **memeriksa dokumen ini sendiri, lalu menambah temuanmu di sini juga**.

### 14.1 Yang wajib dilakukan sebelum mengerjakan apa pun

1. **Periksa ulang setiap klaim** di bagian 3 sampai 6 dan 10 terhadap kode dan layar yang sebenarnya. Jangan percaya begitu saja, termasuk label [TERBUKTI]. Khusus yang berlabel [BELUM] atau [STATIS]: buktikan atau bantah.
2. **Audit ulang sendiri, jangan mengandalkan daftar ini.** Jalankan setiap halaman setup dari Bagan Akun sampai Tutup Buku, dan setiap menu di bagian 10, di layar. Lihat alur dari sudut pemilik/akuntan baru yang tidak tahu apa-apa. Cari yang kurang, salah, membingungkan, atau saling bertentangan, termasuk di luar halaman yang disebut dokumen ini.
3. **Jika menemukan masalah**, baik di dokumen maupun di kode atau layar, jangan hanya memperbaikinya diam-diam: **catat di bagian 15** (format di bawah), lalu tangani sesuai aturan (akar masalah dulu, aturan 3).
4. **Jika dokumen ini salah**, perbaiki isinya langsung di bagian yang bersangkutan, dan tulis koreksinya di bagian 12 (bunyi lama, bunyi baru, bukti). Jangan membiarkan dua versi yang bertentangan.
5. **Tambahkan yang kurang.** Bila ada fakta, keputusan, atau jebakan yang agent berikutnya perlu tahu, tulis di bagian yang bertopik sama (bukan menumpuk di akhir). Pertahankan penanda [TERBUKTI]/[STATIS]/[BELUM] dan tanggal.
6. **Jangan menandai selesai** tanpa verifikasi di layar atau di kode. Yang belum diverifikasi disebut terus terang (aturan 8.11).
7. Setelah selesai satu putaran, **laporkan ke Safjar**: apa yang kamu temukan di dokumen ini (benar/salah), temuan baru, apa yang sudah kamu kerjakan, dan keputusan yang masih menunggu dia. Singkat.

### 14.2 Hal yang SECARA KHUSUS perlu dicurigai (karena ditulis tanpa diperiksa penuh)

- Isi teks tur (`walkthrough`/`branchTasks`) cocok dengan perilaku halaman? Jalankan tiap langkah dan klik tombolnya.
- `begin` numerik: apakah setiap tombol "Tunjukkan caranya" mulai dari langkah yang benar setelah perubahan urutan terakhir?
- Pemetaan nomor `stage` kelompok di 3.3 masih sama dengan kode?
- Pemilik, akuntan, dan admin cabang melihat Panduan yang berbeda? Apa yang terjadi bila izin tidak cukup?
- Tur di layar 320 px dan teks diperbesar 200%.
- Semua tabel/kolom yang disebut di bagian 4: apakah ada migrasi yang belum dijalankan di database lokal sehingga berbeda dengan produksi (jangan menyentuh produksi, cukup baca berkas migrasi di `management/backend/alembic/versions`)?
- Apakah `setup_steps.py` (kartu Beranda lama) dan Panduan baru menampilkan status yang saling bertentangan untuk data yang sama?
- Aturan global yang mungkin dilanggar oleh kode baru sesi ini: nama berbahasa Inggris (7.2), komentar maksimal satu kalimat berbahasa Indonesia (7.1.1), satu pernyataan per baris dan format formatter (7.1.6), tipe ketat, tanpa emoji/ikon karakter, teks pengguna hanya lewat `text.ts` (6.23), token warna (6.4), halaman sebagai kanvas (5.4). Lakukan review diri sesuai 23.2 terhadap berkas di bagian 3.
- Aturan 5.13: berkas backend di atas 800 baris tidak ditambah tanggung jawab baru. Periksa `businesses/settings_routes.py` dan berkas lain yang disentuh.

### 14.3 Format temuan (isi di bagian 15)

Satu baris per temuan, urut waktu, jangan dihapus walau sudah selesai (ganti statusnya):

`| No | Tanggal | Oleh | Tingkat (Kritis/Berat/Sedang/Ringan) | Temuan (apa, di mana: file:baris atau halaman) | Akar masalah | Status (Baru/Dikerjakan/Selesai-terverifikasi/Menunggu Safjar) | Bukti |`

---

## 15. Log temuan (agent yang melanjutkan mengisi di sini)

| No | Tanggal | Oleh | Tingkat | Temuan | Akar masalah | Status | Bukti |
|---|---|---|---|---|---|---|---|
| 1 | 2026-12-13 | Aira | Berat | `/setup-guide/outlets` tidak menyaring cabang menurut `actor.reaches_outlet`, berbeda dari `/me` | Endpoint baru hanya memakai `requires("business.view")` (`setup_guide/routes.py:21`) | Dikerjakan (kode diperbaiki 2026-12-13: `outlet_steps(db, actor)` menyaring `reaches_outlet`; ruff lolos; belum diuji di layar dengan akun berbatas cabang) | Kode |
| 2 | 2026-12-13 | Aira | Sedang | Banner halaman Saldo Awal bertentangan dengan kotak isian Kas Laci/Uang Belanja | Kas laci hanya terbentuk dari pergerakan harian; teks banner tidak mencatat pengecualian saldo sebelum data POS | Menunggu Safjar | Layar + `ledger/daily.py`, `opening_balances/service.py:1-6` |
| 3 | 2026-12-13 | Aira | Sedang | Admin cabang (akun berbatas cabang) tidak bisa menyimpan saldo awal | `save()` menolak `actor.outlet_ids` terisi (`opening_balances/service.py:172-175`) | Menunggu Safjar | Kode |
| 4 | 2026-12-13 | Aira | Sedang | Saldo Awal tidak ada di sidebar, hanya terjangkau dari detail toko | Entri nav tidak dibuat (`mgmt/nav.ts`) | Menunggu Safjar | Kode |
| 5 | 2026-12-13 | Aira | Sedang | `begin` memakai indeks angka; mengubah urutan langkah mematahkan tombol diam-diam | Desain `startGuideText` | Selesai-terverifikasi statis (2026-12-13): tiap langkah `walkthrough` punya `id`, `begin` memakai id itu, `Tour.start(stepId)` melempar error bila id tak dikenal; svelte-check tetap 127 baseline; belum dijalankan di layar) | Kode `text.ts`, `tour.svelte.ts` |
| 6 | 2026-12-13 | Aira | Sedang | Tahap "mulai mencatat sehari-hari" belum ada; menu Pengeluaran, Penerimaan Lain, Modal, Hutang dan Piutang, Catat Jurnal, Jurnal Umum, laporan terpisah tidak tersentuh Panduan | Panduan baru memetakan setup, bukan operasi harian | Baru | Bagian 10 |
| 7 | 2026-12-13 | Aira | Ringan | Kode mati `StoreOutlet.opening_*` setelah detail toko pindah ke `/setup-guide/outlets` | Tidak dihapus saat pindah | Selesai-terverifikasi statis (2026-12-13): `opening_*` dan join saldo awal dibuang dari `STORE_OUTLETS`/`StoreOutletOut`/`StoreOutlet`; ruff dan svelte-check bersih; belum dilihat di layar detail toko) | Kode |
| 8 | 2026-12-13 | Aira | Sedang | Status toko menampilkan "belum bisa dibaca" selama worker mati; akar 503 `/daily` (>1000 ms) belum diselidiki | Worker dimatikan sistem karena memori; query POS lambat sekali | Baru | Layar detail toko; `pos_sync_states` |
| 9 | 2026-12-13 | Aira | Sedang | Panduan tampil bagi semua `business.view` tetapi langkahnya mengarah ke halaman beda izin | Item panduan tidak punya `permission` | Baru | Bagian 10 butir 3 |
| 10 | 2026-12-13 | Aira | Ringan | Dua cabang berbeda dapat bernama sama (data uji kedua usaha: "MJA Coffee Renon") dan sulit dibedakan di daftar | Daftar hanya menampilkan nama | Baru | Database lokal |
| 11 | 2026-12-13 | Aira | Ringan | Tidak ada keterangan asal tanggal saldo awal ("dari data POS pertama") di halaman | Teks bantuan hanya "Mengikuti hari sebelum data kasir pertama" | Baru | Layar |
| 12 | 2026-12-13 | Aira | Sedang | Tur tidak bisa ditutup dengan Esc dan fokus tidak pindah ke kartu | `GuideTour.svelte` tanpa penangan Esc dan tanpa fokus | Dikerjakan (2026-12-13: Esc menutup, fokus ke kartu per langkah; terbukti di layar. Sisa: fokus pada langkah PERTAMA belum terpasang karena halaman berpindah; jebakan fokus penuh, pembaca layar, 320 px dan zoom 200% belum diuji) | Layar 5181 |
| 13 | 2026-12-13 | Agent lanjutan | - | Verifikasi: baseline svelte-check 127 error (semua `pos-web`) dan ruff bersih cocok; indeks `begin` dan nomor `stage` 0-12 cocok dengan 28 langkah `walkthrough` | - | Selesai-terverifikasi | Kode `text.ts:1458+` |
| 14 | 2026-12-13 | Agent lanjutan | - | Audit tur di layar: 18 langkah kartu tahap + 10 langkah tugas cabang (28 dari 28) menemukan sasaran yang benar (dicek lewat elemen di tengah cincin) | - | Selesai-terverifikasi | Layar 5181 (MJA, owner) |
| 15 | 2026-12-13 | Agent lanjutan | Sedang | Keterangan "butuh hak akses" (#9) belum dilihat di layar | Perlu akun berizin terbatas | Menunggu akun uji berizin terbatas | Kode `account.canOpen`, `nav.ts` |
| 16 | 2026-12-13 | Agent lanjutan | Ringan | Sesi ini mengganti kata sandi `pemilik` toko-c (d5b6ba6d) tanpa menyimpan hash asli; hash asli toko-a ada di `pemilik-mja-old-hash.txt` | Salah sasaran: `toko-a.localhost:5175` = store b8515721, bukan d5b6ba6d | Menunggu Safjar | DB lokal storecheck |
| 17 | 2026-12-14 | Agent lanjutan | Berat | Pemakai keluar sendiri dari Management setelah 30 menit menganggur, dan harus masuk dua kali (POS lalu Management) | Template POS dan Management belum punya "Ingat saya" (baru ada di IWA Geprek); sesi Management lahir dari tiket POS tanpa membawa pilihan itu | Selesai-terverifikasi di layar lokal: centang Ingat saya -> sesi POS `remembered` 30 hari -> tiket `remembered` -> sesi Management `remembered` 30 hari tanpa batas menganggur; last_seen dimundurkan 3 jam, kedua web tetap masuk. Tanpa centang tetap 30 menit/12 jam. Belum: `clients/mja/base` (snapshot web MJA), PWA, migrasi belum dijalankan lewat alembic (kolom dipasang manual di DB lokal) | `template/backend/app/core/auth.py`, `app/management_link/tickets.py`, `management/backend/app/core/access/sessions.py`, migrasi `j0e2a4c6b91f` dan `m0007` |

(Agent berikutnya: lanjutkan dari nomor 18.)
