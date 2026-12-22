import { put, request, requestBlob, upload } from './http';
import type { CafeSettings, CafeSettingsInput } from './types';

const BASE = '/web/management/cafe-settings';
const LOGO = `${BASE}/receipt-logo`;
const LOGO_FIELD = 'file';

function logoForm(file: Blob): FormData {
	const body = new FormData();
	body.append(LOGO_FIELD, file);
	return body;
}

export const cafeSettingsApi = {
	read: (): Promise<CafeSettings> => request(BASE),
	update: (body: CafeSettingsInput): Promise<CafeSettings> => put(BASE, body),
	/** The saved receipt logo of the branch, as the printer prints it. */
	receiptLogo: (): Promise<Blob> => requestBlob(LOGO),
	/** What a picture becomes on the receipt, without saving it. */
	previewReceiptLogo: (file: Blob): Promise<Blob> => requestBlob(`${LOGO}/preview`, { method: 'POST', body: logoForm(file) }),
	saveReceiptLogo: (file: Blob): Promise<CafeSettings> => upload(LOGO, LOGO_FIELD, file, 'PUT'),
	removeReceiptLogo: (): Promise<CafeSettings> => request(LOGO, { method: 'DELETE' })
};
