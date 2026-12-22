import { request } from '../api';
import type { CashAccount } from '../ledger/api';
import { query } from '../ledger/api';

export type RunStatus = 'draft' | 'approved' | 'voided';
export type MissingInput = 'pay_terms';
export type RunItem = { code: string; kind: 'earning' | 'deduction'; label: string; amount: string; quantity: string | null; component_id: string | null };
export type RunLine = {
	id: string;
	employee_id: string;
	employee_name: string;
	earnings: string;
	deductions: string;
	net_pay: string;
	missing: MissingInput[];
	items: RunItem[];
};
export type RunSummary = {
	id: string;
	outlet_id: string;
	period_start: string;
	period_end: string;
	status: RunStatus;
	total_net: string;
	paid_amount: string;
	employee_count: number;
	incomplete_count: number;
	etag: string;
};
export type RunPage = { runs: RunSummary[]; next_page_token: string };
export type Run = RunSummary & { calculated_at: string; approved_at: string | null; lines: RunLine[] };
export type RunDraft = { outlet_id: string; period_start: string; period_end: string };
export type RunPayment = { id: string; run_id: string; cash_account_id: string; paid_on: string; amount: string; voided: boolean };
export type RunPaymentDraft = { cash_account_id: string; paid_on: string; amount: string };

const RUNS = '/payroll-runs';
const ifMatch = (etag: string): Record<string, string> => ({ 'If-Match': etag });

export const payrollRunsApi = {
	list: (outletId: string | null, pageToken: string | null): Promise<RunPage> => request('GET', `${RUNS}?${query({ outlet_id: outletId, page_token: pageToken })}`),
	get: (id: string): Promise<Run> => request('GET', `${RUNS}/${id}`),
	/** Periode yang bertumpuk ditolak server, jadi kiriman ganda tidak membuat dua draf. */
	create: (draft: RunDraft): Promise<Run> => request('POST', RUNS, draft),
	recalculate: (id: string, etag: string): Promise<Run> => request('POST', `${RUNS}/${id}:recalculate`, undefined, ifMatch(etag)),
	approve: (id: string, etag: string): Promise<Run> => request('POST', `${RUNS}/${id}:approve`, undefined, ifMatch(etag)),
	void: (id: string, etag: string): Promise<Run> => request('POST', `${RUNS}/${id}:void`, undefined, ifMatch(etag)),
	payments: (id: string): Promise<{ payments: RunPayment[] }> => request('GET', `${RUNS}/${id}/payments`),
	pay: (id: string, draft: RunPaymentDraft, idempotencyKey: string): Promise<RunPayment> => request('POST', `${RUNS}/${id}/payments`, draft, { 'Idempotency-Key': idempotencyKey }),
	voidPayment: (id: string, paymentId: string): Promise<RunPayment> => request('POST', `${RUNS}/${id}/payments/${paymentId}:void`),
	fundAccounts: (): Promise<CashAccount[]> => request('GET', `${RUNS}/fund-accounts`)
};

export type PayBasis = 'monthly' | 'daily' | 'hourly';
export type PayTerms = { id: string; effective_from: string; pay_basis: PayBasis; base_amount: string; overtime_hourly_amount: string | null; absence_daily_amount: string | null };
export type PayTermsDraft = { effective_from: string; pay_basis: PayBasis; base_amount: string; overtime_hourly_amount: string | null; absence_daily_amount: string | null };
export type Employee = {
	id: string;
	outlet_id: string;
	pos_user_id: string | null;
	name: string;
	joined_on: string | null;
	left_on: string | null;
	current_pay_terms: PayTerms | null;
	etag: string;
};
export type EmployeePage = { employees: Employee[]; next_page_token: string };
export type PosCandidate = { pos_user_id: string; outlet_id: string | null; name: string; joined_on: string | null };
export type EmployeeDraft = { pos_user_id?: string; outlet_id?: string; name?: string; joined_on?: string | null };
export type EmployeeChange = { outlet_id?: string; name?: string; joined_on?: string | null; left_on?: string | null };

const EMPLOYEES = '/employees';

export const employeesApi = {
	list: (outletId: string | null, includeLeft: boolean, search: string, pageToken: string | null): Promise<EmployeePage> =>
		request('GET', `${EMPLOYEES}?${query({ outlet_id: outletId, include_left: includeLeft ? 'true' : null, q: search, page_token: pageToken })}`),
	candidates: (pageToken: string | null): Promise<{ candidates: PosCandidate[]; next_page_token: string }> => request('GET', `${EMPLOYEES}/pos-candidates?${query({ page_token: pageToken, page_size: '100' })}`),
	get: (id: string): Promise<Employee> => request('GET', `${EMPLOYEES}/${id}`),
	create: (draft: EmployeeDraft): Promise<Employee> => request('POST', EMPLOYEES, draft),
	update: (id: string, etag: string, change: EmployeeChange): Promise<Employee> => request('PATCH', `${EMPLOYEES}/${id}`, change, ifMatch(etag)),
	remove: (id: string, etag: string): Promise<void> => request<void>('DELETE', `${EMPLOYEES}/${id}`, undefined, ifMatch(etag)),
	payTerms: (id: string): Promise<{ pay_terms: PayTerms[] }> => request('GET', `${EMPLOYEES}/${id}/pay-terms`),
	addPayTerms: (id: string, draft: PayTermsDraft): Promise<PayTerms> => request('POST', `${EMPLOYEES}/${id}/pay-terms`, draft)
};

export type ComponentKind = 'allowance' | 'deduction';
export type AmountType = 'fixed_amount' | 'per_attendance_day' | 'percent_of_base';
export type DeductionAccount = 'employee_receivables' | 'other_income' | 'social_security_payable' | 'employee_income_tax_payable';
export type PayrollComponent = {
	id: string;
	name: string;
	kind: ComponentKind;
	amount_type: AmountType;
	deduction_account: DeductionAccount | null;
	archived: boolean;
	etag: string;
};
export type ComponentDraft = { name: string; kind: ComponentKind; amount_type: AmountType; deduction_account: DeductionAccount | null };
export type ComponentChange = { name?: string };
export type Assignment = { id: string; employee_id: string; component_id: string; effective_from: string; effective_until: string | null; amount: string | null; rate_percent: string | null; etag: string };
export type AssignmentDraft = { component_id: string; effective_from: string; effective_until: string | null; amount: string | null; rate_percent: string | null };

const COMPONENTS = '/payroll-components';

export const componentsApi = {
	list: (archived: boolean, pageToken: string | null, pageSize?: number): Promise<{ components: PayrollComponent[]; next_page_token: string }> =>
		request('GET', `${COMPONENTS}?${query({ archived: archived ? 'true' : null, page_token: pageToken, page_size: pageSize ? String(pageSize) : null })}`),
	get: (id: string): Promise<PayrollComponent> => request('GET', `${COMPONENTS}/${id}`),
	create: (draft: ComponentDraft): Promise<PayrollComponent> => request('POST', COMPONENTS, draft),
	update: (id: string, etag: string, change: ComponentChange): Promise<PayrollComponent> => request('PATCH', `${COMPONENTS}/${id}`, change, ifMatch(etag)),
	remove: (id: string, etag: string): Promise<void> => request<void>('DELETE', `${COMPONENTS}/${id}`, undefined, ifMatch(etag)),
	archive: (id: string, etag: string): Promise<PayrollComponent> => request('POST', `${COMPONENTS}/${id}:archive`, undefined, ifMatch(etag)),
	restore: (id: string, etag: string): Promise<PayrollComponent> => request('POST', `${COMPONENTS}/${id}:restore`, undefined, ifMatch(etag)),
	assignments: (employeeId: string): Promise<{ components: Assignment[] }> => request('GET', `${EMPLOYEES}/${employeeId}/components`),
	assign: (employeeId: string, draft: AssignmentDraft): Promise<Assignment> => request('POST', `${EMPLOYEES}/${employeeId}/components`, draft),
	changeAssignment: (employeeId: string, id: string, etag: string, change: { effective_until: string | null }): Promise<Assignment> =>
		request('PATCH', `${EMPLOYEES}/${employeeId}/components/${id}`, change, ifMatch(etag))
};
