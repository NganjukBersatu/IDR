import { sveltekit } from '@sveltejs/kit/vite';
import adapter from '@sveltejs/adapter-node';
import tailwindcss from '@tailwindcss/vite';
import { existsSync, realpathSync } from 'node:fs';
import { defineConfig } from 'vite';
import { policy, REPORT_GROUP, REPORT_PATH } from './pos-web/src/lib/security/csp.ts';
import { announcerStyleHash } from './pos-web/scripts/csp-hash.ts';

// $lib adalah pustaka web admin POS hasil render (pos-web/src/lib): komponen, token warna, teks, dan gerak dipakai langsung, bukan disalin.
// Kode khusus Management tinggal di src/mgmt dan diimpor lewat $mgmt.
export default defineConfig({
	// pos-web adalah tautan ke hasil render; font dan ikonnya disajikan dari lokasi aslinya, dan logo klien dari folder clients, jadi lokasi itu diizinkan.
	server: { port: 5180, strictPort: true, fs: { allow: [realpathSync('pos-web'), realpathSync('src'), ...(existsSync('../../clients') ? [realpathSync('../../clients')] : [])] } },
	plugins: [
		tailwindcss(),
		sveltekit({
			compilerOptions: {
				runes: ({ filename }) => (filename.split(/[/\\]/).includes('node_modules') ? undefined : true)
			},
			adapter: adapter(),
			files: { lib: 'pos-web/src/lib', assets: 'pos-web/static' },
			alias: { $mgmt: 'src/mgmt' },
			csp: { mode: 'auto', directives: { ...policy, 'style-src-attr': ['unsafe-hashes', announcerStyleHash()], 'report-uri': [REPORT_PATH], 'report-to': [REPORT_GROUP] } }
		})
	]
});
