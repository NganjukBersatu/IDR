<script lang="ts">
	import MoreButton from '$lib/components/button/MoreButton.svelte';
	import ReportShell from '$lib/features/report/ReportShell.svelte';
	import { taxColumns, taxExportLines } from '$lib/features/tax-report/columns';
	import TaxReportView from '$lib/features/tax-report/components/TaxReportView.svelte';
	import { TaxReportState } from '$lib/features/tax-report/tax-report.svelte';
	import { taxReportText as text } from '$lib/text/tax-report';

	const report = new TaxReportState();
</script>

<ReportShell {report} title={text.title} description={text.description}>
	{#snippet extra()}
		<MoreButton exporter={{ title: text.exportTitle, columns: taxColumns, rows: async () => taxExportLines(report) }} />
	{/snippet}
	{#snippet children(data)}
		<TaxReportView {data} {report} />
	{/snippet}
</ReportShell>
