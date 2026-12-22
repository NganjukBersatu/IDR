<script lang="ts">
	import { format } from '$lib/text/format';
	import { page } from '$app/state';
	import DemoEntry from '$lib/features/demo/components/DemoEntry.svelte';
	import LoginView from '$lib/features/login/components/LoginView.svelte';
	import { LoginState } from '$lib/features/login/login.svelte';
	import { authText } from '$lib/text/auth';

	const login = new LoginState(page.url.searchParams.get('dari'));
</script>

<svelte:head><title>{format(authText.login.pageTitle, { brand: page.data.brand.name })}</title></svelte:head>

<LoginView {login}>
	{#snippet below()}
		<DemoEntry />
	{/snippet}
</LoginView>
