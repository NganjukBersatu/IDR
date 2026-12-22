import { untrack } from 'svelte';
import { FieldErrors } from '$lib/components/form/field-errors.svelte';

/**
 * Pesan per kolom untuk satu form: `find` menghitung masalah dari isian saat ini, jadi setelah Simpan ditolak
 * pesan ikut hilang begitu kolomnya sah, tanpa menunggu Simpan lagi. Dibuat di dalam komponen form.
 */
export class FormValidation {
	readonly #errors: FieldErrors;
	#server = $state<Record<string, string>>({});
	#submitted = $state(false);

	constructor(private readonly find: () => Record<string, string>) {
		this.#errors = new FieldErrors({}, () => this.#server);
		$effect(() => {
			if (!this.#submitted) return;
			const found = this.find();
			untrack(() => {
				this.#server = {};
				this.#errors.refresh(found);
			});
		});
	}

	get(field: string): string | undefined {
		return this.#errors.get(field);
	}

	/** True bila semua kolom sah; bila tidak, pesan tampil dan kursor pindah ke kolom pertama yang ditolak. */
	submit(): boolean {
		this.#submitted = true;
		return this.#errors.check(this.find());
	}

	/** Kolom yang ditolak server; hilang begitu isian diubah. */
	reject(fields: Record<string, string>): void {
		this.#server = fields;
		this.#errors.refresh({});
	}
}
