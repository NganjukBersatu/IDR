import { request } from '../api';
import { query } from '../ledger/api';

export type TaxPeriod = {
	tax_period: string;
	sales: string;
	service_charges: string;
	tax_collected: string;
	effective_percent: string | null;
	tax_paid: string;
	tax_unpaid: string;
	in_progress: boolean;
	projected_tax: string | null;
};
export type TaxYear = { year: number; periods: TaxPeriod[]; unpaid_balance: string };
export type TaxScenario = {
	percent: string;
	is_current: boolean;
	monthly_tax: string | null;
	yearly_tax: string | null;
	monthly_difference: string | null;
	final_prices: string[];
	absorbed_net_sales: string | null;
	absorbed_reduction: string | null;
	absorbed_net_prices: string[];
};
export type TaxSimulation = { history_sales: string | null; history_months: number; sales: string | null; current_percent: string | null; comparison_percent: string | null; scenarios: TaxScenario[] };
export type TaxPayment = {
	id: string;
	outlet_id: string;
	cash_account_id: string;
	paid_on: string;
	tax_period: string;
	amount: string;
	reference: string;
	voided: boolean;
};
export type TaxPaymentPage = { payments: TaxPayment[]; next_page_token: string };
export type TaxPaymentDraft = { outlet_id: string; cash_account_id: string; paid_on: string; tax_period: string; amount: string; reference: string };

const BASE = '/sales-tax';

export const salesTaxApi = {
	periods: (year: number, outletId: string | null): Promise<TaxYear> => request('GET', `${BASE}/periods?${query({ year: String(year), outlet_id: outletId })}`),
	simulation: (input: { outletId: string | null; monthlySales: string; rates: string[]; menuPrices: string[] }): Promise<TaxSimulation> => {
		const params = new URLSearchParams();
		if (input.outletId) params.set('outlet_id', input.outletId);
		if (input.monthlySales) params.set('monthly_sales', input.monthlySales);
		for (const rate of input.rates) params.append('rates', rate);
		for (const price of input.menuPrices) params.append('menu_prices', price);
		return request('GET', `${BASE}/simulation?${params.toString()}`);
	},
	payments: (outletId: string | null, pageToken: string | null): Promise<TaxPaymentPage> => request('GET', `${BASE}/payments?${query({ outlet_id: outletId, page_token: pageToken })}`),
	/** Kunci idempotensi dibuat sekali per niat pengguna; mengirim ulang dengan kunci yang sama tidak mencatat setoran dua kali. */
	record: (draft: TaxPaymentDraft, idempotencyKey: string): Promise<TaxPayment> => request('POST', `${BASE}/payments`, draft, { 'Idempotency-Key': idempotencyKey }),
	payment: (paymentId: string): Promise<TaxPayment> => request('GET', `${BASE}/payments/${paymentId}`),
	void: (paymentId: string): Promise<TaxPayment> => request('POST', `${BASE}/payments/${paymentId}:void`)
};
