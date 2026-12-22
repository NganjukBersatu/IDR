import type { Schemas } from '../contract';

/** Satu cetakan Mode Kasir: aktif atau tidak, dan apakah printernya punya pemotong otomatis. */
export type CashierPrintSlot = {
	enabled: boolean;
	has_cutter: boolean;
	/** Hanya dari server: keadaan printer slot aktif; kosong bila slot nonaktif. */
	printer_state?: 'ready' | 'printer_missing' | 'printer_disconnected' | null;
	printer_name?: string | null;
};
/** Empat cetakan tetap Mode Kasir; tidak terkait bagian penyiapan Mode Station. */
export type CashierPrints = { receipt: CashierPrintSlot; bar: CashierPrintSlot; kitchen: CashierPrintSlot; waiter: CashierPrintSlot };
/** Kategori menu yang tiketnya dicetak ke Bar dan ke Dapur di satu cabang; satu kategori tidak boleh di dua sisi. */
export type CashierPrintCategories = { bar: string[]; kitchen: string[] };

export type Device = Schemas['DeviceOut'] & { cashier_prints?: CashierPrints | null };
export type DeviceDetail = Schemas['DeviceDetailOut'] & { cashier_prints?: CashierPrints | null };
export type DeviceCode = Schemas['DeviceCodeOut'];
export type DeviceCreate = Schemas['DeviceCreateIn'] & { cashier_prints?: CashierPrints };
export type DeviceUpdate = Schemas['DeviceUpdateIn'] & { cashier_prints?: CashierPrints };
export type StationOption = Schemas['StationOptionOut'];
