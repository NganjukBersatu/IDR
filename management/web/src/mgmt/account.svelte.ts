import { page } from '$app/state';
import { managementApi, type Me } from './api';
import { permissionForHref } from './nav';

/** Akun yang sedang masuk dan usaha aktifnya; dimuat sekali oleh kerangka halaman dan dimuat ulang setelah berpindah usaha. */
class Account {
	me = $state<Me | null>(null);
	permissions = $derived(new Set(this.me?.permissions ?? []));
	business = $derived(this.me?.businesses.find((business) => business.id === this.me?.active_business_id) ?? null);

	/** Rute tanpa syarat izin dianggap terbuka; server tetap menolak data bagi yang tidak berizin. */
	canOpen(href: string): boolean {
		const permission = permissionForHref(href);
		return permission === undefined || this.permissions.has(permission);
	}

	async load(): Promise<void> {
		this.me = await managementApi.me();
	}

	async switchTo(businessId: string): Promise<void> {
		const brandBefore = JSON.stringify(this.me?.store_brand ?? null);
		await managementApi.switchBusiness(businessId);
		await this.load();
		// Halaman rincian menunjuk data usaha sebelumnya, jadi dibuka ulang dari ringkasan usaha yang baru.
		if (Object.keys(page.params).length > 0) {
			window.location.assign('/');
			return;
		}
		// brand.css dimuat sekali per dokumen, jadi palet toko yang lain baru terpasang lewat muat ulang.
		if (JSON.stringify(this.me?.store_brand ?? null) !== brandBefore) window.location.reload();
	}
}

export const account = new Account();
