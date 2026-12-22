import type { LayoutServerLoad } from './$types';

/** Merek toko ikut terkirim bersama kerangka, supaya layar di browser memakai merek yang sama dengan halaman dari server. */
export const load: LayoutServerLoad = ({ locals }) => ({ brand: locals.brand });
