import { brandStyleSheet } from '$lib/brand/brand';
import { brandResponse } from '$lib/brand/brand-response.server';
import type { RequestHandler } from './$types';

export const GET: RequestHandler = ({ locals, request }) => brandResponse(request, brandStyleSheet(locals.brand), 'text/css; charset=utf-8');
