import type { Schemas } from '../contract';

/** Keadaan mode demo dari GET/POST /v2/demo. */
export type DemoStatus = Schemas['DemoStatusOut'];
/** Langkah penyiapan mode demo, urut seperti yang dijalankan server. */
export type DemoStage = DemoStatus['stage'];
