import { clearSession, loadSession, profileOf, replaceUser, saveSession, type LoginSession, type UserProfile } from './session';
import { ApiCaller } from '$lib/api/http';
import { applyColorMode } from '$lib/brand/color-mode';
import type { UserOut } from '$lib/api/types';

const LOGOUT_PATH = '/v2/auth/logout';
const ME_PATH = '/v2/auth/me';

/** Sesi yang sedang berlaku; satu-satunya tempat halaman membaca siapa yang masuk dan memanggil API atas namanya. */
class CurrentSession {
	session = $state<LoginSession | null>(null);
	/** Benar setelah sesi tersimpan selesai dibaca, sebelum itu layar pembuka belum boleh membuka isi. */
	restored = $state(false);

	async restore(): Promise<void> {
		this.session = loadSession() ?? (await this.fromCookie());
		this.restored = true;
	}

	/** No usable copy on this device (storage refused in private browsing, cleared, or from an earlier release): the cookie may still sign this browser in. */
	private async fromCookie(): Promise<LoginSession | null> {
		const result = await new ApiCaller().read<UserOut>(ME_PATH);
		if (result.kind !== 'success') return null;
		const user = profileOf(result.value);
		applyColorMode(user.colorMode);
		return { user };
	}

	signIn(session: LoginSession, expiresInSeconds: number): void {
		this.session = session;
		saveSession(session, expiresInSeconds);
		applyColorMode(session.user.colorMode);
	}

	/** Data akun yang berubah di server (misalnya mode tampilan) dipakai halaman ini dan salinan perangkat. */
	updateUser(user: UserProfile): void {
		if (!this.session) return;
		this.session = { ...this.session, user };
		replaceUser(user);
	}

	/** Melupakan sesi di halaman saja, misalnya setelah server menolaknya. */
	signOut(): void {
		this.session = null;
		clearSession();
	}

	/** Keluar atas pilihan karyawan: halaman baru melupakan sesi setelah server mencabutnya atau sudah menolaknya, jadi cookie tidak pernah tertinggal hidup; false bila gagal. */
	async logOut(): Promise<boolean> {
		const result = await new ApiCaller().write('POST', LOGOUT_PATH);
		if (result.kind === 'failure') return false;
		this.signOut();
		return true;
	}

	/** Pemanggil API untuk sesi ini; hanya dipakai saat sudah masuk. */
	api(): ApiCaller {
		if (!this.session) throw new Error('Belum masuk');
		return new ApiCaller();
	}
}

export const current = new CurrentSession();
