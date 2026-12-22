<script lang="ts">
	/** Judul bagian halaman di atas sekelompok isi, dengan batang warna utama di depannya seperti judul kartu web. */
	let { text, padded = true, class: className = '' }: { text: string; padded?: boolean; class?: string } = $props();
</script>

<p class="text-label m-0 flex items-center gap-2 text-content {padded ? 'pt-6 pb-2' : ''} {className}"><span class="h-4 w-1.5 shrink-0 rounded-full bg-mark" aria-hidden="true"></span>{text}</p>
