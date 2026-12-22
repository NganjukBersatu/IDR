<script lang="ts">
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import { toast } from '$lib/components/feedback/toast.svelte';
	import RoleForm from '$mgmt/members/RoleForm.svelte';
	import { membersText as text } from '$mgmt/text';
</script>

<RoleForm
	roleId={page.params.id}
	onsaved={() => {
		toast.show(text.saved, 'ok');
		void goto('/anggota?tab=roles', { replaceState: true });
	}}
	onclose={() => void goto('/anggota?tab=roles')}
/>
