<script lang="ts">
	import { page } from '$app/state';
	import { logoSource } from '$lib/brand/brand-images';
	import { blockedText } from './blocked';

	const text = blockedText(page.data.brand.name);
</script>

<!-- Cadangan untuk kerangka yang tersimpan di perangkat; isinya sama dengan halaman penolakan dari server. -->
<div class="fixed inset-0 z-[100] flex items-center justify-center bg-background p-6">
	<main class="flex w-full max-w-[360px] flex-col items-center gap-4 text-center">
		<img src={logoSource(page.data.brand)} alt="" class="w-36" />
		<h1 class="text-headline text-content">{text.title}</h1>
		<p class="text-body text-content-muted">{text.body}</p>
	</main>
</div>
