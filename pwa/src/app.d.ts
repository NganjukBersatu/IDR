import type { Brand } from '$lib/brand/brand';

declare global {
	namespace App {
		interface Locals {
			brand: Brand;
		}
		interface PageData {
			brand: Brand;
		}
	}
	const __APP_VERSION__: string;
}

export {};
