import { request, toQuery } from './http';
import type { SearchInterpretation } from './types';

export const searchApi = {
	interpretation: (q: string): Promise<SearchInterpretation> => request(`/v2/search/interpretation?${toQuery({ q })}`, undefined, false)
};
