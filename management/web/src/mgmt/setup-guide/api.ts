import { request } from '../api';

export type GuideStepKey = 'link_store' | 'members' | 'expense_categories' | 'suppliers' | 'close_books';
export type GuideStep = { key: GuideStepKey; done: boolean; count: number };

export type OutletStepKey = 'payment_methods' | 'opening_balances' | 'employees' | 'fixed_assets' | 'loans' | 'payables' | 'payroll_run';
export type OutletStep = { key: OutletStepKey; done: boolean; count: number };
export type OutletSteps = { outlet_id: string; name: string; steps: OutletStep[] };

export const setupGuideApi = {
	steps: (): Promise<GuideStep[]> => request('GET', '/setup-guide/steps'),
	outlets: (): Promise<OutletSteps[]> => request('GET', '/setup-guide/outlets')
};
