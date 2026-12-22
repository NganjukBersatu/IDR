<script lang="ts">
	/** Foto satu benda (menu, bahan, nota, bukti) di halaman detail: bingkai selebar kartu dengan tinggi tetap, foto utuh di tengahnya; tanpa foto tampil tanda kosong. */
	let {
		src,
		alt,
		empty,
		openLabel,
		fit = 'contain'
	}: {
		src: string | null | undefined;
		alt: string;
		empty: string;
		/** Bila diisi, foto bisa diklik untuk dibuka utuh di tab baru; isinya nama tautan untuk pembaca layar. */
		openLabel?: string;
		/** cover memenuhi bingkai dan boleh terpotong; bawaannya contain, foto utuh di tengah bingkai selebar kartu. */
		fit?: 'cover' | 'contain';
	} = $props();
</script>

<div class="flex h-64 w-full items-center justify-center overflow-hidden rounded-lg bg-brand-tint tablet:h-80">
	{#if src && openLabel}
		<a href={src} target="_blank" rel="noopener" class="size-full" aria-label={openLabel}>
			<img {src} {alt} class="size-full {fit === 'contain' ? 'object-contain' : 'object-cover'}" />
		</a>
	{:else if src}
		<img {src} {alt} class="size-full {fit === 'contain' ? 'object-contain' : 'object-cover'}" />
	{:else}
		<span class="flex flex-col items-center gap-2 text-xs text-brand-deep">
			<i class="ti ti-photo text-display" aria-hidden="true"></i>
			{empty}
		</span>
	{/if}
</div>
