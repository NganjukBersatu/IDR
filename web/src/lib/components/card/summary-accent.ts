export type SummaryAccent = 'primary' | 'accent' | 'ink' | 'plain' | 'soft' | 'green' | 'amber' | 'red';

/** One colour pair per summary card: the card surface, and the solid fill that its icon and change badge share. */
export const summaryAccents: Record<SummaryAccent, { surface: string; solid: string }> = {
	primary: { surface: 'border-brand-tint bg-brand-page', solid: 'bg-brand-fill text-brand-on' },
	accent: { surface: 'border-brand-accent-line bg-brand-accent-soft', solid: 'bg-brand-accent text-brand-on-accent' },
	ink: { surface: 'border-brand-ink-line bg-brand-ink-soft', solid: 'bg-brand-ink text-brand-surface' },
	green: { surface: 'border-success-200 bg-success-50', solid: 'bg-success-50 text-success-700 ring-1 ring-inset ring-success-200' },
	/* Peringatan memakai warna status, bukan aksen merek: aksen merek bisa berwarna apa saja (misalnya hijau) dan menyesatkan maknanya. */
	amber: { surface: 'border-warning-200 bg-warning-50', solid: 'bg-warning-50 text-warning-700 ring-1 ring-inset ring-warning-200' },
	red: { surface: 'border-danger-200 bg-danger-50', solid: 'bg-danger-50 text-danger-700 ring-1 ring-inset ring-danger-200' },
	plain: { surface: 'border-brand-line bg-brand-surface', solid: 'bg-brand-page text-brand' },
	soft: { surface: 'border-brand-tint bg-brand-soft', solid: 'bg-brand-tint text-brand-ink' }
};
