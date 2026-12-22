import { request } from '$mgmt/api';

const GUIDES = '/page-guides';

export type PageGuide = { page_key: string; body: string; etag: string };

const ifMatch = (etag: string): Record<string, string> => ({ 'If-Match': etag });

export const pageGuidesApi = {
	get: (pageKey: string): Promise<PageGuide> => request('GET', `${GUIDES}/${pageKey}`),
	create: (pageKey: string, body: string): Promise<PageGuide> => request('POST', GUIDES, { page_key: pageKey, body }),
	update: (pageKey: string, etag: string, body: string): Promise<PageGuide> => request('PATCH', `${GUIDES}/${pageKey}`, { body }, ifMatch(etag)),
	remove: (pageKey: string, etag: string): Promise<void> => request('DELETE', `${GUIDES}/${pageKey}`, undefined, ifMatch(etag))
};
