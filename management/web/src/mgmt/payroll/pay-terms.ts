import { formatRupiah } from '$lib/format/currency';
import { format } from '$lib/text/format';
import { payBasisUnitText } from '../text';
import type { PayTerms } from './api';

/** Tarif yang dibaca pengguna, misalnya "Rp 3.000.000 sebulan". */
export function payTermsLabel(terms: PayTerms): string {
	return format(payBasisUnitText[terms.pay_basis] ?? '{amount}', { amount: formatRupiah(terms.base_amount) });
}
