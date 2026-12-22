import { parseBrand, type Brand } from './brand';

const BRAND_PATH = '/v2/brand';
const STORE_HOST_HEADER = 'x-store-host';
const STORE_PROXY_KEY_HEADER = 'x-store-proxy-key';
const NOT_FOUND = 404;
const FORBIDDEN = 403;
const SUSPENDED_CODE = 'STORE_SUSPENDED';
const FRESH_MILLIS = 60_000;
// Host tak dikenal dan toko yang ditangguhkan diingat lebih singkat, supaya toko yang diaktifkan kembali cepat terbuka.
const REFUSED_MILLIS = 10_000;
// Merek yang terakhir sah tetap dipakai selama ini bila backend terganggu, sama dengan stale-if-error dari backend.
const STALE_MILLIS = 86_400_000;
const JITTER_RATIO = 0.03;
const TIMEOUT_MILLIS = 3_000;
// Satu entri per host yang pernah dibuka; batas ini menjaga host acak kiriman klien tidak menghabiskan memori proses.
const MAX_ENTRIES = 1_000;

/** Host ini tidak terdaftar sebagai toko mana pun. */
export class StoreUnknownError extends Error {
	override name = 'StoreUnknownError';
}

/** Toko pemilik host ini sedang ditangguhkan operator. */
export class StoreSuspendedError extends Error {
	override name = 'StoreSuspendedError';
}

/** Merek belum bisa dibaca dari backend dan tidak ada salinan sah yang masih boleh dipakai. */
export class BrandUnavailableError extends Error {
	override name = 'BrandUnavailableError';
}

async function codeOf(response: Response): Promise<string | null> {
	const body: unknown = await response.json().catch(() => null);
	return body !== null && typeof body === 'object' && 'code' in body && typeof body.code === 'string' ? body.code : null;
}

type Outcome = Brand | 'unknown' | 'suspended';
type Entry = { outcome: Outcome; freshUntil: number; staleUntil: number };
type Connection = { backend: () => string; proxyKey: () => string };

/** Merek toko per host dari backend, disimpan sebentar di proses ini supaya setiap halaman tidak memanggil backend berulang. */
export class BrandSource {
	readonly #connection: Connection;
	readonly #entries = new Map<string, Entry>();
	readonly #loading = new Map<string, Promise<Outcome>>();

	constructor(connection: Connection) {
		this.#connection = connection;
	}

	async forHost(host: string): Promise<Brand> {
		const now = performance.now();
		const entry = this.#entries.get(host);
		const outcome = entry && entry.freshUntil > now ? entry.outcome : await this.#load(host);
		if (outcome === 'unknown') throw new StoreUnknownError(host);
		if (outcome === 'suspended') throw new StoreSuspendedError(host);
		return outcome;
	}

	#load(host: string): Promise<Outcome> {
		const running = this.#loading.get(host);
		if (running) return running;
		const loading = this.#fetch(host)
			.then((outcome) => this.#remember(host, outcome))
			.catch((error: unknown) => this.#staleOr(host, error))
			.finally(() => this.#loading.delete(host));
		this.#loading.set(host, loading);
		return loading;
	}

	async #fetch(host: string): Promise<Outcome> {
		const backend = this.#connection.backend();
		if (!backend) throw new BrandUnavailableError('BACKEND_URL is not set');
		const headers: Record<string, string> = { [STORE_HOST_HEADER]: host };
		const key = this.#connection.proxyKey();
		if (key) headers[STORE_PROXY_KEY_HEADER] = key;
		const response = await fetch(`${backend}${BRAND_PATH}`, { headers, signal: AbortSignal.timeout(TIMEOUT_MILLIS) });
		if (response.status === NOT_FOUND) return 'unknown';
		if (response.status === FORBIDDEN && (await codeOf(response)) === SUSPENDED_CODE) return 'suspended';
		if (!response.ok) throw new BrandUnavailableError(`brand answered ${response.status}`);
		return parseBrand(await response.json());
	}

	#remember(host: string, outcome: Outcome): Outcome {
		const now = performance.now();
		const life = typeof outcome === 'string' ? REFUSED_MILLIS : FRESH_MILLIS * (1 + (Math.random() * 2 - 1) * JITTER_RATIO);
		this.#entries.delete(host);
		this.#entries.set(host, { outcome, freshUntil: now + life, staleUntil: now + STALE_MILLIS });
		// Map menyimpan urutan masuk, jadi entri pertama adalah yang paling lama tidak diperbarui.
		if (this.#entries.size > MAX_ENTRIES) this.#entries.delete(this.#entries.keys().next().value ?? host);
		return outcome;
	}

	#staleOr(host: string, error: unknown): Outcome {
		const entry = this.#entries.get(host);
		if (entry && typeof entry.outcome !== 'string' && entry.staleUntil > performance.now()) {
			console.warn(`Merek ${host} memakai salinan terakhir karena backend tidak menjawab:`, error);
			return entry.outcome;
		}
		throw error instanceof BrandUnavailableError ? error : new BrandUnavailableError(`brand for ${host} could not be read`, { cause: error });
	}
}
