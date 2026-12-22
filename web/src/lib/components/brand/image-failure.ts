import type { Action } from 'svelte/action';

/** Memanggil handler saat gambar gagal dimuat, termasuk yang sudah gagal sebelum handler terpasang (render server atau muat sangat cepat). */
export const onImageFailure: Action<HTMLImageElement, () => void> = (image, handler) => {
	let current = handler;
	const report = (): void => current();
	if (image.complete && image.naturalWidth === 0 && image.getAttribute('src')) report();
	image.addEventListener('error', report);
	return {
		update(next) {
			current = next;
		},
		destroy() {
			image.removeEventListener('error', report);
		}
	};
};
