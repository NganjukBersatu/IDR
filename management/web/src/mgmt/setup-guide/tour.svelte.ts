import { ledgerFilter } from '$mgmt/ledger/filter.svelte';
import { startGuideText } from '$mgmt/text';

export type TourStep = { id: string; stage: number; href: string; target?: string; title: string; body: string };

/** Langkah demi langkah panduan interaktif; satu sumber teks bersama halaman Panduan. */
export const tourSteps: readonly TourStep[] = startGuideText.walkthrough;

/** Rentang langkah satu tahap; tur hanya berjalan di dalam satu tahap, tidak beruntun ke tahap berikutnya. */
export function stageRange(stage: number): { first: number; last: number } {
	const indexes = tourSteps.flatMap((step, index) => (step.stage === stage ? [index] : []));
	return { first: indexes[0] ?? 0, last: indexes[indexes.length - 1] ?? 0 };
}

class Tour {
	active = $state(false);
	index = $state(0);

	get step(): TourStep | undefined {
		return tourSteps[this.index];
	}

	get range(): { first: number; last: number } {
		return stageRange(this.step?.stage ?? 0);
	}

	/** Dengan outletId, halaman pembukuan yang dibuka tur langsung memakai cabang itu. */
	start(stepId: string, outletId?: string): void {
		const at = tourSteps.findIndex((step) => step.id === stepId);
		if (at < 0) throw new Error(`Unknown tour step: ${stepId}`);
		if (outletId) ledgerFilter.outletId = outletId;
		this.index = at;
		this.active = true;
	}

	next(): boolean {
		if (this.index >= this.range.last) {
			this.stop();
			return false;
		}
		this.index += 1;
		return true;
	}

	previous(): void {
		this.index = Math.max(this.index - 1, this.range.first);
	}

	stop(): void {
		this.active = false;
	}
}

export const tour = new Tour();
