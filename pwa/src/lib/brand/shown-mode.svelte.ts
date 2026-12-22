import { browser } from '$app/environment';
import type { ColorMode } from './color-mode';

/** Mode yang sedang tampil di halaman ini; gambar yang punya versi per mode (logo) dipilih dari sini supaya ikut berganti tanpa muat ulang. */
export const shownMode = $state<{ value: ColorMode }>({ value: browser && document.documentElement.dataset.mode === 'dark' ? 'dark' : 'light' });
