<script lang="ts">
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import { toast } from '$lib/components/feedback/toast.svelte';
	import MemberForm from '$mgmt/members/MemberForm.svelte';
	import { membersText as text } from '$mgmt/text';
</script>

<MemberForm
	personId={page.url.searchParams.get('orang') ?? ''}
	onsaved={() => {
		toast.show(text.saved, 'ok');
		void goto('/anggota', { replaceState: true });
	}}
	onclose={() => void goto('/anggota')}
/>
