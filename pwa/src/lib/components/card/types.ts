import type { Snippet } from 'svelte';

/** Satu baris kartu rincian: nilai berupa teks atau konten bebas (misalnya lencana). */
export type DetailListRow = { label: string; value?: string | null; valueContent?: Snippet };
