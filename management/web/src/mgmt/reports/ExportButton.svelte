<script lang="ts">
	import { userMessage } from '$lib/api/user-message';
	import MenuButton from '$lib/components/button/MenuButton.svelte';
	import { toast } from '$lib/components/feedback/toast.svelte';
	import { saveBlob } from '$lib/export/download';
	import { EXPORT_FORMATS, type ExportFormat } from '$lib/export/table';
	import { controlText } from '$lib/text/controls';
	import { format as fillText } from '$lib/text/format';
	import { reportText as text } from '$mgmt/text';

	let { file, disabled = false }: { file: (fileFormat: ExportFormat) => Promise<{ blob: Blob; filename: string }>; disabled?: boolean } = $props();

	let exporting = $state(false);

	async function exportFile(fileFormat: ExportFormat): Promise<void> {
		exporting = true;
		try {
			const made = await file(fileFormat);
			saveBlob(made.blob, made.filename);
		} catch (error) {
			toast.show(userMessage(error, text.exportFailed), 'error');
		} finally {
			exporting = false;
		}
	}

	const items = $derived(EXPORT_FORMATS.map((item) => ({ label: fillText(controlText.downloadKind, { kind: item.label }), icon: item.icon, disabled: exporting, onclick: () => void exportFile(item.format) })));
</script>

<MenuButton label={text.export} icon="download" {items} disabled={disabled || exporting} />
