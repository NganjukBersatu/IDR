<script lang="ts">
	import { page } from '$app/state';
	import SessionDayView from '$lib/features/session-days/components/SessionDayView.svelte';
	import { SessionDayState } from '$lib/features/session-days/session-day.svelte';

	const day = new SessionDayState(page.params['day'] as string);
</script>

<SessionDayView {day} />
