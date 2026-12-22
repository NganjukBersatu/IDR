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
}

export {};
