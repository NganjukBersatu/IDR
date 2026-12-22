<script lang="ts">
	import Button from '$lib/components/button/Button.svelte';
	import { reportText as text } from '$mgmt/text';

	let { disabled = false }: { disabled?: boolean } = $props();
</script>

<Button label={text.print} icon="printer" {disabled} onclick={() => window.print()} />
