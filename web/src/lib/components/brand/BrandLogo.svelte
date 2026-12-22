<script lang="ts">
	import { onImageFailure } from './image-failure';
	import buildLogo from '$lib/assets/logo/brand-logo.png';
	import buildLogoDark from '$lib/assets/logo/brand-logo-dark.png';

	/** Logo toko untuk mode terang dan gelap; keduanya dimuat, CSS yang memilih, jadi pergantian mode langsung tanpa memuat ulang. */
	let { light, dark, alt, width, height, class: className = '' }: { light: string; dark: string; alt: string; width: number; height: number; class?: string } = $props();

	// Alamat yang gagal dimuat diganti sekali ke logo build; bila logo build ikut gagal, alamatnya sama lagi sehingga tidak berputar.
	let failedLight = $state<string | null>(null);
	let failedDark = $state<string | null>(null);
	const lightSource = $derived(failedLight === light ? buildLogo : light);
	const darkSource = $derived(failedDark === dark ? buildLogoDark : dark);
</script>

<img src={lightSource} {alt} {width} {height} class="object-contain dark:hidden {className}" use:onImageFailure={() => (failedLight = light)} />
<img src={darkSource} {alt} {width} {height} class="hidden object-contain dark:block {className}" use:onImageFailure={() => (failedDark = dark)} />
