import { brandStyleSheet } from '$lib/brand/brand';
import { brandResponse } from '$lib/brand/brand-response.server';
import type { RequestHandler } from './$types';

// Palet mengikuti toko tempat sesi masuk, jadi cache bersama wajib membedakan jawabannya per cookie.
export const GET: RequestHandler = async ({ locals, request }) => {
	const response = await brandResponse(request, brandStyleSheet(locals.brand), 'text/css; charset=utf-8');
	response.headers.set('vary', 'cookie');
	return response;
};
