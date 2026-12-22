import { browser } from '$app/environment';

const STREAM_PATH = '/api/v1/live';
// Satu simpan di kasir bisa menyentuh beberapa hari sekaligus; sinyal beruntun menjadi satu muat ulang per halaman.
const DEBOUNCE_MILLISECONDS = 400;
// Server berdetak tiap 15 detik; selama ini tanpa detak berarti koneksi mati diam-diam.
const SILENCE_MILLISECONDS = 40_000;
// Jeda sambung ulang berlipat dengan separuh acak sampai plafon; setelah percobaan terakhir menunggu tab dibuka lagi atau kembali daring.
const RETRY_BASE_MILLISECONDS = 1000;
const RETRY_CEILING_MILLISECONDS = 30_000;
const MAX_ATTEMPTS = 8;

type Listener = { run: () => void; timer?: ReturnType<typeof setTimeout> };

/**
 * Satu pintu data live Management: server hanya memberi tahu bahwa data usaha berubah, lalu halaman memuat ulang lewat rute biasa
 * dengan tenang (tanpa skeleton). Tidak ada penarikan berkala; koneksi dibuka selama masih ada halaman yang mendengarkan.
 *
 *   onMount(() => live.on(() => void load(true)));
 *
 * shortcut: satu koneksi per tab, tanpa berbagi antartab seperti live.ts web POS; cukup selama Management disajikan lewat HTTP/2.
 */
class Live {
	private listeners = new Set<Listener>();
	private source: EventSource | null = null;
	private watchdog: ReturnType<typeof setTimeout> | undefined;
	private retryTimer: ReturnType<typeof setTimeout> | undefined;
	private attempts = 0;
	private dropped = false;

	on(run: () => void): () => void {
		const listener: Listener = { run };
		this.listeners.add(listener);
		this.connect();
		return () => {
			clearTimeout(listener.timer);
			this.listeners.delete(listener);
			if (this.listeners.size === 0) this.disconnect();
		};
	}

	/** Tab kembali terlihat atau daring: sambung ulang seketika dengan jatah percobaan baru. */
	reconnect(): void {
		if (this.listeners.size === 0 || this.source) return;
		clearTimeout(this.retryTimer);
		this.attempts = 0;
		this.connect();
	}

	private connect(): void {
		if (!browser || this.source) return;
		// Sesi ikut lewat cookie yang dikirim peramban sendiri, jadi tidak ada token di alamat.
		const source = new EventSource(STREAM_PATH);
		this.source = source;
		this.beat();
		source.addEventListener('resync', () => {
			// Salam pertama bukan kabar; setelah putus, perubahan selama putus tidak diketahui, jadi semua halaman memuat ulang.
			if (this.dropped) this.fire();
			this.dropped = false;
			this.attempts = 0;
			this.beat();
		});
		source.addEventListener('beat', () => this.beat());
		source.addEventListener('changed', () => {
			this.beat();
			this.fire();
		});
		// Putus, penolakan, maupun server yang sedang dirilis ulang disambung ulang oleh kita dengan jeda dan jatah percobaan, bukan oleh peramban.
		source.onerror = () => this.lose();
	}

	private lose(): void {
		this.dropped = true;
		this.closeSource();
		if (this.listeners.size === 0 || this.attempts >= MAX_ATTEMPTS) return;
		const ceiling = Math.min(RETRY_CEILING_MILLISECONDS, RETRY_BASE_MILLISECONDS * 2 ** this.attempts);
		this.attempts += 1;
		clearTimeout(this.retryTimer);
		this.retryTimer = setTimeout(() => this.connect(), ceiling / 2 + Math.random() * (ceiling / 2));
	}

	private closeSource(): void {
		clearTimeout(this.watchdog);
		this.source?.close();
		this.source = null;
	}

	private disconnect(): void {
		clearTimeout(this.retryTimer);
		this.attempts = 0;
		this.dropped = false;
		this.closeSource();
	}

	private beat(): void {
		clearTimeout(this.watchdog);
		this.watchdog = setTimeout(() => this.lose(), SILENCE_MILLISECONDS);
	}

	private fire(): void {
		for (const listener of this.listeners) {
			clearTimeout(listener.timer);
			listener.timer = setTimeout(listener.run, DEBOUNCE_MILLISECONDS);
		}
	}
}

export const live = new Live();

if (browser) {
	const reopen = () => {
		if (document.visibilityState === 'visible') live.reconnect();
	};
	document.addEventListener('visibilitychange', reopen);
	window.addEventListener('online', reopen);
}
