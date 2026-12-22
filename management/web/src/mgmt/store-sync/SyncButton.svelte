<script lang="ts">
	import { userMessage } from '$lib/api/user-message';
	import Button from '$lib/components/button/Button.svelte';
	import { toast } from '$lib/components/feedback/toast.svelte';
	import { syncStores } from '$mgmt/store-sync/sync-stores';
	import { businessText as text } from '$mgmt/text';

	/** Mengambil data toko dari POS hanya saat ditekan; server menjawab per langkah sampai selesai. */
	let { linkIds, onsynced }: { linkIds: string[]; onsynced: () => void } = $props();

	let busy = $state(false);

	async function sync(): Promise<void> {
		if (busy) return;
		busy = true;
		try {
			await syncStores(linkIds);
			toast.show(text.syncDone, 'ok');
		} catch (error) {
			toast.show(userMessage(error), 'error');
		} finally {
			busy = false;
			onsynced();
		}
	}
</script>

<Button label={text.syncNow} icon="refresh" variant="primary" loading={busy} onclick={() => void sync()} />
