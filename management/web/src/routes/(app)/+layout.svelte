<script lang="ts">
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import { onMount } from 'svelte';
	import { ApiError } from '$lib/api/http';
	import { userMessage } from '$lib/api/user-message';
	import Banner from '$mgmt/banner/Banner.svelte';
	import Button from '$lib/components/button/Button.svelte';
	import ConfirmDialog from '$lib/components/dialog/ConfirmDialog.svelte';
	import ToastView from '$lib/components/feedback/ToastView.svelte';
	import { toast } from '$lib/components/feedback/toast.svelte';
	import { setHeaderExtra } from '$lib/components/header/header-extra';
	import MobileHeader from '$lib/components/header/MobileHeader.svelte';
	import { pageSize } from '$lib/components/pager/size.svelte';
	import NavProgress from '$lib/components/motion/NavProgress.svelte';
	import Sidebar from '$lib/components/sidebar/Sidebar.svelte';
	import SkeletonPage from '$lib/components/skeleton/SkeletonPage.svelte';
	import { scrollShadow } from '$lib/motion/actions';
	import { setMemoryOwner } from '$lib/stores/memory';
	import { account } from '$mgmt/account.svelte';
	import { managementApi } from '$mgmt/api';
	import BetaNotice from '$mgmt/beta-notice/BetaNotice.svelte';
	import BusinessPicker from '$mgmt/BusinessPicker.svelte';
	import { managementBrand, managementProfile, navWithCashier, visibleFor } from '$mgmt/nav';
	import PageGuide from '$mgmt/page-guides/PageGuide.svelte';
	import GuideTour from '$mgmt/setup-guide/GuideTour.svelte';
	import { managementText as text } from '$mgmt/text';

	let { children } = $props();

	setHeaderExtra(guide);

	const SIGN_IN_PATH = '/masuk';
	const UNAUTHENTICATED = 401;

	let phase = $state<'loading' | 'ready' | 'failed'>('loading');
	let problem = $state('');
	let collapsed = $state(false);
	let mobileOpen = $state(false);
	let confirmingSignOut = $state(false);
	let signingOut = $state(false);

	const brand = $derived(managementBrand(page.data.brand, account.business?.name ?? null));
	const visible = $derived(visibleFor(account.permissions));
	const profile = $derived(managementProfile(account.me?.display_name));

	async function load(): Promise<void> {
		phase = 'loading';
		try {
			await account.load();
			setMemoryOwner(`${account.me?.account_id}.${account.business?.id}`);
			pageSize.restore();
			phase = 'ready';
		} catch (error) {
			if (error instanceof ApiError && error.status === UNAUTHENTICATED) {
				await goto(SIGN_IN_PATH, { replaceState: true });
				return;
			}
			problem = userMessage(error, text.loadFailed);
			phase = 'failed';
		}
	}

	async function signOut(): Promise<void> {
		signingOut = true;
		try {
			await managementApi.endSession();
			account.me = null;
			confirmingSignOut = false;
			await goto(SIGN_IN_PATH, { replaceState: true });
		} catch (error) {
			toast.show(userMessage(error), 'error');
		} finally {
			signingOut = false;
		}
	}

	onMount(() => void load());
</script>

{#snippet guide()}<PageGuide />{/snippet}

{#snippet businessTop(mobile: boolean)}
	<BusinessPicker {mobile} />
{/snippet}

{#if phase === 'ready'}
	<div data-app-frame class="flex h-screen supports-[height:100dvh]:h-dvh flex-col overflow-hidden bg-brand-soft text-brand-ink tablet:flex-row">
		<Sidebar
			entries={navWithCashier(account.me?.pos_admin_url)}
			{brand}
			path={page.url.pathname}
			{visible}
			{profile}
			top={businessTop}
			storageKey="management-sidebar"
			onsignout={() => (confirmingSignOut = true)}
			bind:collapsed
			bind:mobileOpen
		/>
		<MobileHeader {brand} bind:menuOpen={mobileOpen} />
		<main class="flex min-w-0 flex-1 flex-col overflow-hidden">
			<div use:scrollShadow={'[data-mobile-header]'} class="relative flex-1 overflow-y-auto p-3 hp-besar:p-4 tablet:p-6 laptop:p-8" data-page-scroll>
				<div class="page-transition mx-auto w-full max-w-(--page-max)">
					<p class="mb-2 hidden text-lg font-bold print:block">{account.business?.name ?? ''}</p>
					{#key account.business?.id}{@render children()}{/key}
				</div>
			</div>
		</main>
	</div>
	<ToastView />
	<GuideTour />
	<BetaNotice />
	<ConfirmDialog open={confirmingSignOut} title={text.signOutTitle} confirmLabel={text.signOutConfirm} busy={signingOut} onconfirm={() => void signOut()} oncancel={() => (confirmingSignOut = false)}>
		{text.signOutBody}
	</ConfirmDialog>
{:else if phase === 'failed'}
	<main class="flex min-h-screen items-center justify-center bg-brand-soft p-4">
		<div class="flex w-full max-w-md flex-col gap-3">
			<Banner tone="danger" icon="alert-triangle">{problem}</Banner>
			<div><Button label={text.reload} icon="refresh" variant="primary" onclick={() => void load()} /></div>
		</div>
	</main>
{:else}
	<main class="bg-brand-soft p-3 tablet:p-6 laptop:p-8"><SkeletonPage /></main>
{/if}
<NavProgress />
