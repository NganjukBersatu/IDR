<script lang="ts">
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import { onMount, tick } from 'svelte';
	import { ApiError } from '$lib/api/http';
	import { userMessage } from '$lib/api/user-message';
	import Button from '$lib/components/button/Button.svelte';
	import Banner from '$mgmt/banner/Banner.svelte';
	import Card from '$lib/components/card/Card.svelte';
	import CheckRow from '$lib/components/form/CheckRow.svelte';
	import SelectField from '$lib/components/form/SelectField.svelte';
	import TextField from '$lib/components/form/TextField.svelte';
	import { controlText } from '$lib/text/controls';
	import { format } from '$lib/text/format';
	import { managementApi, type Business, type EntryChoice, type LinkOffer } from '$mgmt/api';
	import { managementText as text } from '$mgmt/text';

	// Tautan masuk toko di alamat bersama membawa kode tokonya, misalnya /masuk?toko=kode.
	const STORE_PARAM = 'toko';
	const ADMIN_PARAM = 'admin';
	const ORIGIN = /^https?:\/\/[a-z0-9.-]+(:\d+)?$/;
	const STORE_REQUIRED = 'STORE_REQUIRED';
	const UNAUTHENTICATED = 401;
	const MAX_CREDENTIAL_LENGTH = 128;
	const MAX_STORE_LENGTH = 64;

	let phase = $state<'working' | 'form' | 'choosing' | 'linking'>('working');
	let username = $state('');
	let password = $state('');
	let remember = $state(false);
	let store = $state(page.url.searchParams.get(STORE_PARAM) ?? '');
	// Alamat web admin kasir dari tautan menu Management di kasir; bentuk lain diabaikan supaya tidak menggagalkan masuk.
	const claimedAdmin = page.url.searchParams.get(ADMIN_PARAM) ?? '';
	const adminUrl = claimedAdmin.length <= 300 && ORIGIN.test(claimedAdmin) ? claimedAdmin : null;
	let storeAsked = $state(page.url.searchParams.has(STORE_PARAM));
	let usernameError = $state('');
	let passwordError = $state('');
	let storeError = $state('');
	let submitting = $state(false);
	let usernameField = $state<{ focus(): void }>();
	let passwordField = $state<{ focus(): void }>();
	let storeField = $state<{ focus(): void }>();
	const NEW_BUSINESS = 'new';
	let problem = $state('');
	let signedInAs = $state('');
	let storeName = $state('');
	let choiceToken = '';
	let linkToken = '';
	let businesses = $state<Business[]>([]);
	let target = $state(NEW_BUSINESS);
	let newName = $state('');
	let newNameError = $state('');
	let linkBusy = $state(false);
	const targetOptions = $derived([...businesses.map((business) => ({ value: business.id, label: business.name })), { value: NEW_BUSINESS, label: text.linkNewOption }]);

	async function currentName(): Promise<string | null> {
		try {
			return (await managementApi.me()).display_name;
		} catch (error) {
			if (error instanceof ApiError && error.status === UNAUTHENTICATED) return null;
			throw error;
		}
	}

	// Halaman dimuat ulang penuh setelah sesi dimulai, supaya palet toko tempat masuk terpasang (brand.css dimuat sekali per dokumen).
	function openOverview(): void {
		window.location.replace('/');
	}

	function offerLink(offer: LinkOffer): void {
		linkToken = offer.link_token;
		storeName = offer.store_name;
		businesses = offer.businesses;
		target = offer.businesses[0]?.id ?? NEW_BUSINESS;
		newName = offer.store_name;
		phase = 'linking';
	}

	async function link(): Promise<void> {
		newNameError = target === NEW_BUSINESS && !newName.trim() ? text.linkNameRequired : '';
		if (newNameError) return;
		linkBusy = true;
		problem = '';
		try {
			await managementApi.linkStore(linkToken, target === NEW_BUSINESS ? { newName: newName.trim() } : { businessId: target });
			openOverview();
		} catch (error) {
			problem = userMessage(error);
		} finally {
			linkBusy = false;
		}
	}

	async function answer(attach: boolean): Promise<void> {
		phase = 'working';
		try {
			const offer = await managementApi.answerChoice(choiceToken, attach);
			if (offer === undefined) openOverview();
			else offerLink(offer);
		} catch (error) {
			phase = 'form';
			problem = userMessage(error);
		}
	}

	async function proceed(entered: EntryChoice | LinkOffer | undefined): Promise<void> {
		if (entered === undefined) {
			openOverview();
			return;
		}
		if ('link_token' in entered) {
			offerLink(entered);
			return;
		}
		choiceToken = entered.choice_token;
		storeName = entered.store_name;
		signedInAs = (await currentName()) ?? '';
		phase = 'choosing';
	}

	async function signIn(event: SubmitEvent): Promise<void> {
		event.preventDefault();
		usernameError = username.trim() ? '' : text.usernameRequired;
		passwordError = password ? '' : text.passwordRequired;
		storeError = !storeAsked || store.trim() ? '' : text.storeCodeRequired;
		const invalid = usernameError ? usernameField : passwordError ? passwordField : storeError ? storeField : undefined;
		if (invalid) {
			invalid.focus();
			return;
		}
		problem = '';
		submitting = true;
		try {
			await proceed(await managementApi.startSession({ username: username.trim(), password, remember, store: storeAsked ? store.trim() : null, admin_url: adminUrl }));
			password = '';
		} catch (error) {
			if (error instanceof ApiError && error.code === STORE_REQUIRED) {
				storeAsked = true;
				storeError = text.storeCodeRequired;
				await tick();
				storeField?.focus();
				return;
			}
			problem = userMessage(error);
		} finally {
			submitting = false;
		}
	}

	onMount(async () => {
		try {
			if ((await currentName()) !== null) await goto('/', { replaceState: true });
			else phase = 'form';
		} catch (error) {
			phase = 'form';
			problem = userMessage(error);
		}
	});
</script>

<svelte:head><title>{format(controlText.pageTitleWithBrand, { title: text.signInTitle, brand: page.data.brand.name })}</title></svelte:head>

<main class="flex min-h-screen items-center justify-center bg-brand-soft p-4 text-brand-ink">
	<Card class="w-full max-w-md">
		{#if phase === 'working'}
			<div class="flex items-center gap-3" role="status">
				<i class="ti ti-loader-2 animate-spin text-2xl text-brand motion-reduce:animate-none" aria-hidden="true"></i>
				<p class="text-base font-semibold">{text.signingIn}</p>
			</div>
		{:else if phase === 'choosing'}
			<h1 class="text-xl font-bold">{format(text.attachTitle, { store: storeName })}</h1>
			<p class="mt-3 text-base">{format(text.attachBody, { name: signedInAs, store: storeName })}</p>
			<p class="mt-2 text-sm text-brand-muted">{text.attachHint}</p>
			<div class="mt-5 flex flex-wrap gap-2">
				<Button label={text.attachConfirm} variant="primary" onclick={() => void answer(true)} />
				<Button label={text.attachSeparate} onclick={() => void answer(false)} />
			</div>
		{:else if phase === 'linking'}
			<h1 class="text-xl font-bold">{format(text.linkTitle, { store: storeName })}</h1>
			<p class="mt-3 text-base">{text.linkBody}</p>
			<div class="mt-4 flex flex-col gap-4">
				<SelectField label={text.linkTarget} bind:value={target} options={targetOptions} required />
				{#if target === NEW_BUSINESS}
					<TextField label={text.linkNewName} bind:value={newName} maxlength={120} required error={newNameError} />
				{/if}
				{#if problem}<Banner tone="danger" icon="alert-triangle">{problem}</Banner>{/if}
			</div>
			<p class="mt-3 text-sm text-brand-muted">{text.linkHint}</p>
			<div class="mt-5"><Button label={text.linkConfirm} variant="primary" loading={linkBusy} onclick={() => void link()} /></div>
		{:else}
			<form onsubmit={signIn} novalidate class="flex flex-col gap-4">
				<div>
					<h1 class="text-xl font-bold">{text.signInTitle}</h1>
					<p class="mt-1 text-base text-brand-muted">{text.signInHint}</p>
				</div>
				{#if storeAsked}
					<TextField bind:this={storeField} label={text.storeCode} placeholder={text.storeCodePlaceholder} hint={text.storeCodeHint} maxlength={MAX_STORE_LENGTH} autocomplete="off" required large error={storeError} oninput={() => (storeError = '')} bind:value={store} />
				{/if}
				<TextField bind:this={usernameField} label={text.username} placeholder={text.usernamePlaceholder} maxlength={MAX_CREDENTIAL_LENGTH} autocomplete="username" required large error={usernameError} oninput={() => (usernameError = '')} bind:value={username} />
				<TextField bind:this={passwordField} label={text.password} type="password" placeholder={text.passwordPlaceholder} maxlength={MAX_CREDENTIAL_LENGTH} autocomplete="current-password" required large error={passwordError} oninput={() => (passwordError = '')} bind:value={password} />
				<CheckRow label={text.remember} hint={text.rememberHint} checked={remember} disabled={submitting} onchange={() => (remember = !remember)} />
				<div aria-live="polite" class="empty:hidden">
					{#if problem}<Banner tone="danger" icon="alert-triangle">{problem}</Banner>{/if}
				</div>
				<Button type="submit" variant="primary" label={submitting ? text.signingInBusy : text.signIn} disabled={submitting} class="h-12! w-full justify-center text-base!" />
				<p class="border-t border-brand-line pt-4 text-sm font-normal text-brand-muted">{text.forgotPassword}</p>
			</form>
		{/if}
	</Card>
</main>
