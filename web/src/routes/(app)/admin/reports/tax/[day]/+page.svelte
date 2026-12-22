<script lang="ts">
	import { page } from '$app/state';
	import TaxDayView from '$lib/features/tax-report/components/TaxDayView.svelte';
	import { TaxDayState } from '$lib/features/tax-report/tax-day.svelte';

	const day = new TaxDayState(page.params['day'] as string);
</script>

<TaxDayView {day} />
