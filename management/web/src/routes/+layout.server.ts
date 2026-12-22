import type { LayoutServerLoad } from './$types';

/** Merek platform ikut terkirim bersama kerangka, supaya header dan judul halaman memakai merek yang sama dengan halaman dari server. */
export const load: LayoutServerLoad = ({ locals }) => ({ brand: locals.brand });
