// Susunan proyek Railway IDR: kasir (backend, web, PWA), Management, dan landing page, dengan Postgres, Redis, dan bucket yang saling tersambung.
import { bucket, defineRailway, github, postgres, project, redis, preserve, service } from "railway/iac";

const REPOSITORY = "NganjukBersatu/IDR";
// Port tetap supaya web dan PWA bisa menyebut alamat privat backend tanpa menebak.
const BACKEND_PORT = "8000";
const BACKEND_URL = "http://${{backend.RAILWAY_PRIVATE_DOMAIN}}:${{backend.PORT}}";
// Railway mengakhiri TLS di tepi, jadi skema dan host asli dibaca dari header yang diteruskannya.
// Proses yang jatuh dinyalakan lagi, paling banyak tiga kali, supaya kerusakan tetap tidak berputar tanpa akhir.
const RESTART = { restartPolicyType: "ON_FAILURE", restartPolicyMaxRetries: 3 } as const;
// Push hanya men-deploy layanan yang berkasnya berubah; pola dihitung dari akar repo.
const watch = (folder: "backend" | "web" | "pwa" | "landing") => ({ watchPatterns: [`/${folder}/**`] });
const NODE_SERVER = { NODE_ENV: "production", HOST: "0.0.0.0", PROTOCOL_HEADER: "x-forwarded-proto", HOST_HEADER: "x-forwarded-host" };
// Satu sumber untuk web dan PWA: nilainya diisi sekali di backend, keduanya merujuk ke sana.
const STORE_FROM_BACKEND = {
  STORE_PROXY_KEY: "${{backend.STORE_PROXY_KEY}}",
  BRAND_ASSET_BASE_URL: "${{backend.BRAND_ASSET_BASE_URL}}",
};
// Web Management memakai web/ sebagai pustakanya, jadi kedua layanan Management dibangun dari akar repo lewat docker/*.Dockerfile.
const dockerfile = (app: "management-api" | "management-web", sources: string[]) => ({
  builder: "DOCKERFILE" as const,
  dockerfilePath: `docker/${app}.Dockerfile`,
  watchPatterns: [...sources, `/docker/${app}.Dockerfile`, "/.dockerignore"],
});
const MANAGEMENT_API_PORT = "8000";
const MANAGEMENT_API_URL = "http://${{management-api.RAILWAY_PRIVATE_DOMAIN}}:${{management-api.PORT}}";
// Database Management menumpang di server Postgres kasir; pra-deploy Management membuatnya bila belum ada.
// Bagian alamat dikirim terpisah dan dirangkai backend, supaya kata sandi berisi @ : / # tidak merusak alamat.
const MANAGEMENT_DATABASE = {
  DATABASE_HOST: "${{postgres.PGHOST}}",
  DATABASE_PORT: "${{postgres.PGPORT}}",
  DATABASE_USER: "${{postgres.PGUSER}}",
  DATABASE_PASSWORD: "${{postgres.PGPASSWORD}}",
  DATABASE_NAME: "management",
};

export default defineRailway(() => {
  const database = postgres("postgres");
  const cache = redis("redis");
  const files = bucket("files", { region: "sin" });

  const backend = service("backend", {
    source: github(REPOSITORY, { rootDirectory: "backend" }),
    build: watch("backend"),
    // Satu soket IPv4 dan IPv6: jaringan privat Railway (web, PWA) memakai IPv6, cek kesehatan dan domain publik memakai IPv4.
    start: "python serve.py",
    // Migrasi dan penjaga data berjalan sebelum versi baru menerima permintaan; gagal berarti deploy dihentikan.
    preDeploy: "python scripts/pra_deploy.py",
    healthcheck: "/health",
    healthcheckTimeout: 300,
    deploy: RESTART,
    env: {
      PORT: BACKEND_PORT,
      DATABASE_URL: database.env.DATABASE_URL,
      REDIS_URL: cache.env.REDIS_URL,
      PUBLIC_URL: "https://${{RAILWAY_PUBLIC_DOMAIN}}",
      // Rahasia tidak ditulis di repositori; nilainya diisi sekali di Railway dan dipertahankan di sini.
      JWT_SECRET_KEY: preserve(),
      // Kata sandi role app_runtime (pra_deploy memasangnya); tanpa nilai ini backend menolak jalan di Railway. Minimal 32 karakter.
      APP_DB_PASSWORD: preserve(),
      // Kunci yang membuktikan host toko diteruskan web atau PWA; minimal 32 karakter, dirujuk keduanya.
      STORE_PROXY_KEY: preserve(),
      // Asal https gambar merek toko (bucket publik atau CDN); boleh kosong selama memakai gambar bawaan build.
      BRAND_ASSET_BASE_URL: preserve(),
      // Bucket tidak punya pengakses env di DSL, jadi variabelnya dirujuk dengan sintaks rujukan Railway.
      BUCKET: "${{files.BUCKET}}",
      ENDPOINT: "${{files.ENDPOINT}}",
      ACCESS_KEY_ID: "${{files.ACCESS_KEY_ID}}",
      SECRET_ACCESS_KEY: "${{files.SECRET_ACCESS_KEY}}",
      REGION: "${{files.REGION}}",
      // Aplikasi di bawah versi ini diminta memperbarui lewat halaman unduhan web admin; naikkan bersama versi rilis.
      MIN_VERSION_APK: "1.0.0",
      MIN_VERSION_PWA: "1.0.0",
      DOWNLOAD_URL: "https://${{web.RAILWAY_PUBLIC_DOMAIN}}/unduh",
      // Tombol demo di layar masuk mengganti data seluruh sistem, jadi dimatikan di produksi.
      DEMO_ENABLED: "false",
      // Kunci bersama dengan layanan Management (POS_SERVICE_KEY di sana); minimal 32 karakter, diisi sekali di Railway.
      MANAGEMENT_SERVICE_KEY: preserve(),
      MANAGEMENT_WEB_URL: "https://${{management-web.RAILWAY_PUBLIC_DOMAIN}}",
    },
  });

  const web = service("web", {
    source: github(REPOSITORY, { rootDirectory: "web" }),
    build: { buildCommand: "npm run build", ...watch("web") },
    start: "node build",
    deploy: RESTART,
    // Foto dari APK dikirim lewat server ini (/api), jadi batas isi permintaan dinaikkan.
    env: { ...NODE_SERVER, ...STORE_FROM_BACKEND, BACKEND_URL, PUBLIC_PWA_URL: "https://${{pwa.RAILWAY_PUBLIC_DOMAIN}}", BODY_SIZE_LIMIT: "100M" },
  });

  const pwa = service("pwa", {
    source: github(REPOSITORY, { rootDirectory: "pwa" }),
    build: { buildCommand: "npm run build", ...watch("pwa") },
    start: "node build",
    healthcheck: "/health",
    healthcheckTimeout: 120,
    deploy: RESTART,
    // Foto absen dikirim lewat server ini, jadi batas isi permintaan dinaikkan.
    env: { ...NODE_SERVER, ...STORE_FROM_BACKEND, BACKEND_URL, BODY_SIZE_LIMIT: "100M" },
  });

  const managementApi = service("management-api", {
    source: github(REPOSITORY),
    build: dockerfile("management-api", ["/management/backend/**"]),
    preDeploy: "python scripts/predeploy.py",
    healthcheck: "/health",
    healthcheckTimeout: 120,
    deploy: RESTART,
    env: {
      ...MANAGEMENT_DATABASE,
      PORT: MANAGEMENT_API_PORT,
      // Redis kasir dipakai bersama untuk cache saldo laporan; kunci Management berawalan mgmt: supaya tidak bertabrakan.
      REDIS_URL: cache.env.REDIS_URL,
      // Kata sandi role mgmt_runtime (dipasang pra-deploy); tanpanya API menolak jalan di Railway. Minimal 32 karakter.
      APP_DB_PASSWORD: preserve(),
      // Kunci tanda tangan token halaman daftar; minimal 32 karakter.
      PAGE_TOKEN_KEY: preserve(),
      POS_API_URL: BACKEND_URL,
      POS_SERVICE_KEY: "${{backend.MANAGEMENT_SERVICE_KEY}}",
    },
  });

  const managementWeb = service("management-web", {
    source: github(REPOSITORY),
    build: dockerfile("management-web", ["/management/web/**", "/web/**", "!/web/apk/**", "/.copier-answers.yml"]),
    healthcheck: "/health",
    healthcheckTimeout: 120,
    deploy: RESTART,
    env: { ...NODE_SERVER, MANAGEMENT_API_URL, BRAND_ASSET_BASE_URL: STORE_FROM_BACKEND.BRAND_ASSET_BASE_URL },
  });

  // Situs statis Vite disajikan Caddy bawaan Railpack; mode SPA mengarahkan alamat yang tidak dikenal ke index.html untuk vue-router.
  const landing = service("landing", {
    source: github(REPOSITORY, { rootDirectory: "landing" }),
    build: watch("landing"),
    deploy: RESTART,
    env: { RAILPACK_SPA_OUTPUT_DIR: "dist" },
  });

  return project("idr", {
    resources: [database, cache, files, backend, web, pwa, managementApi, managementWeb, landing],
  });
});
