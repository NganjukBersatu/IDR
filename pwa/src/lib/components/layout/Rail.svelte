<script lang="ts">
	import type { Snippet } from 'svelte';
	import AppIcon from '$lib/components/icon/AppIcon.svelte';
	import type { BottomBarItem } from './types';

	/** Rail kiri untuk layar lebar di atas permukaan: kepala kecil berwarna bingkai toko dengan ikon dan judul, butir menu, lalu keluar. */
	let {
		icon,
		iconDescription,
		title,
		subtitle,
		items,
		collapsed,
		onToggle,
		collapseDescription,
		expandDescription,
		logoutLabel,
		onLogout
	}: {
		icon: string;
		iconDescription: string;
		title: string;
		subtitle: string;
		items: readonly BottomBarItem[];
		collapsed: boolean;
		onToggle: () => void;
		collapseDescription: string;
		expandDescription: string;
		logoutLabel: string;
		onLogout: () => void;
	} = $props();
</script>

<div class="flex h-full flex-col">
	{#if collapsed}
		<div class="chrome mb-2 flex flex-col items-center gap-1 rounded-br-[1.5rem] bg-primary py-3">
			<img src={icon} alt={iconDescription} class="size-9 rounded-field object-cover" />
			<button type="button" onclick={onToggle} aria-label={expandDescription} class="flex size-[var(--space-touch)] items-center justify-center rounded-full">
				<AppIcon icon="ChevronRight" tint="on-primary-muted" size={20} />
			</button>
		</div>
	{:else}
		<div class="chrome mb-2 flex items-center gap-3 rounded-br-[2.5rem] bg-primary py-4 pr-4 pl-3">
			<img src={icon} alt={iconDescription} class="size-9 rounded-field object-cover" />
			<div class="min-w-0 flex-1">
				<p class="text-body m-0 truncate font-bold text-on-primary">{title}</p>
				<p class="text-label m-0 truncate text-on-primary-muted">{subtitle}</p>
			</div>
			<button type="button" onclick={onToggle} aria-label={collapseDescription} class="flex size-[var(--space-touch)] items-center justify-center rounded-full">
				<AppIcon icon="ChevronLeft" tint="on-primary-muted" size={20} />
			</button>
		</div>
	{/if}

	<div class="flex flex-1 flex-col gap-1 px-2">
		<!-- Butir terpilih berupa pil gelap bertulisan warna utama, sama dengan menu samping web. -->
		{#each items as item (item.href)}
			{@const color = item.selected ? 'nav-active-text' : 'content'}
			<a
				href={item.href}
				aria-current={item.selected ? 'page' : undefined}
				class="flex min-h-[var(--space-touch)] w-full items-center rounded-field px-3 py-2 {collapsed ? 'justify-center' : 'gap-3'} {item.selected ? 'bg-nav-active' : ''}"
			>
				<AppIcon icon={item.icon} tint={color} label={collapsed ? item.label : undefined} />
				{#if !collapsed}
					<span class="text-body min-w-0 flex-1 truncate {item.selected ? 'font-bold text-nav-active-text' : 'text-content'}">{item.label}</span>
				{/if}
			</a>
		{/each}
	</div>

	<div class="border-t border-divider p-2">
		<button type="button" onclick={onLogout} class="flex min-h-[var(--space-touch)] w-full items-center rounded-field px-3 py-2 {collapsed ? 'justify-center' : 'gap-3'}">
			<AppIcon icon="Logout" tint="content" label={collapsed ? logoutLabel : undefined} />
			{#if !collapsed}<span class="text-body min-w-0 flex-1 truncate text-content">{logoutLabel}</span>{/if}
		</button>
	</div>
</div>
