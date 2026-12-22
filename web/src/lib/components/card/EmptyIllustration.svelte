<script module lang="ts">
	/** Topik keadaan kosong; setiap topik punya berkas lib/assets/illustrations/empty-<topik>.svg dari unDraw (undraw.co, bebas dipakai tanpa atribusi). */
	export type EmptyIllustrationKind =
		| 'list'
		| 'chart'
		| 'busy-hours'
		| 'favorites'
		| 'calculator'
		| 'choices'
		| 'add-ons'
		| 'store'
		| 'device'
		| 'people'
		| 'permissions'
		| 'budget'
		| 'payment'
		| 'delivery'
		| 'stock'
		| 'organizing'
		| 'waste'
		| 'barista'
		| 'menu'
		| 'categories'
		| 'calendar';

	// Dimuat per gambar saat dibutuhkan, supaya 21 ilustrasi tidak ikut membebani setiap halaman.
	const LOADERS = import.meta.glob<string>('../../assets/illustrations/empty-*.svg', { query: '?raw', import: 'default' });

	function illustration(kind: EmptyIllustrationKind): Promise<string> {
		const load = LOADERS[`../../assets/illustrations/empty-${kind}.svg`];
		// Topik tanpa berkas hanya mungkin bila tipe dan folder tidak sejalan; ruangnya dibiarkan kosong karena gambar hanya hiasan.
		return load ? load() : Promise.resolve('');
	}
</script>

<script lang="ts">
	let { kind = 'list', class: className = '' }: { kind?: EmptyIllustrationKind; class?: string } = $props();
</script>

<!-- Ukuran tetap supaya tata letak tidak bergeser saat gambar selesai dimuat; gagal memuat cukup menyisakan ruang kosong karena gambar hanya hiasan. -->
<span class="block h-28 w-36 shrink-0 [&>svg]:size-full {className}" aria-hidden="true">
	{#await illustration(kind) then svg}
		<!-- {@html} aman di sini: isinya hanya berkas SVG milik repo yang dibundel saat build, tanpa skrip dan tanpa masukan pengguna; inline supaya warnanya mengikuti token merek. -->
		{@html svg}
	{:catch}
		<!-- Gagal memuat (misalnya koneksi putus): ruang tetap kosong, karena gambar hanya hiasan dan teks di sebelahnya sudah menjelaskan. -->
	{/await}
</span>
