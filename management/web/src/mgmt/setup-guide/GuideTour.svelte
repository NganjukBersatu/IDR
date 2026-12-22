<script lang="ts">
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import { tick, untrack } from 'svelte';
	import Button from '$lib/components/button/Button.svelte';
	import { format } from '$lib/text/format';
	import { tour } from '$mgmt/setup-guide/tour.svelte';
	import { startGuideText as text } from '$mgmt/text';

	const RING_PADDING = 6;
	const CARD_WIDTH = 320;
	const CARD_GAP = 16;
	const EDGE = 12;

	let rect = $state<DOMRect | null>(null);
	let cardHeight = $state(0);
	let card = $state<HTMLElement | null>(null);

	const step = $derived(tour.step);
	const position = $derived(tour.index - tour.range.first + 1);
	const total = $derived(tour.range.last - tour.range.first + 1);
	const last = $derived(tour.index === tour.range.last);

	function advance(): void {
		if (!tour.next()) void goto('/panduan');
	}

	const TARGET_KINDS = 'button, a[href], label, h1, h2, h3, [role=tab], th';
	const WAIT_MS = 4000;

	function normalized(value: string | null): string {
		return (value ?? '').replace(/\s+/g, ' ').trim();
	}

	function sidebarLink(href: string): HTMLElement | null {
		return document.querySelector<HTMLElement>(`aside a[href="${href}"], nav a[href="${href}"]`);
	}

	// Label dilingkari lewat isiannya; elemen lain dilingkari apa adanya.
	function resolve(current: { href: string; target?: string }): HTMLElement | null {
		if (!current.target) return sidebarLink(current.href);
		const root = document.querySelector('main') ?? document.body;
		const wanted = current.target;
		const hit = [...root.querySelectorAll<HTMLElement>(TARGET_KINDS)].find((element) => !element.closest('aside, nav') && element.offsetParent !== null && normalized(element.textContent).startsWith(wanted));
		if (!hit) return null;
		if (hit instanceof HTMLLabelElement) return hit.control ?? hit;
		return hit;
	}

	function locate(): void {
		const target = step ? resolve(step) : null;
		target?.scrollIntoView({ block: 'center', behavior: 'instant' });
		rect = target?.getBoundingClientRect() ?? null;
	}

	// Halaman memuat datanya setelah dibuka, jadi sasaran ditunggu sampai muncul atau waktunya habis.
	function locateWhenReady(): () => void {
		locate();
		if (rect) return () => undefined;
		const observer = new MutationObserver(() => {
			locate();
			if (rect) observer.disconnect();
		});
		observer.observe(document.body, { childList: true, subtree: true });
		const timer = window.setTimeout(() => observer.disconnect(), WAIT_MS);
		return () => {
			observer.disconnect();
			window.clearTimeout(timer);
		};
	}

	$effect(() => {
		if (!tour.active || !step) return;
		const href = step.href;
		let stop: () => void = () => undefined;
		let cancelled = false;
		void (async () => {
			if (untrack(() => page.url.pathname) !== href) await goto(href);
			await tick();
			if (!cancelled) stop = locateWhenReady();
		})();
		return () => {
			cancelled = true;
			stop();
		};
	});

	$effect(() => {
		if (!tour.active) return;
		const refresh = (): void => locate();
		window.addEventListener('resize', refresh);
		window.addEventListener('scroll', refresh, true);
		return () => {
			window.removeEventListener('resize', refresh);
			window.removeEventListener('scroll', refresh, true);
		};
	});

	// Fokus pindah ke kartu setiap langkah supaya pembaca layar dan keyboard mengikuti tur.
	$effect(() => {
		void tour.index;
		if (tour.active && card) card.focus();
	});

	function closeOnEscape(event: KeyboardEvent): void {
		if (tour.active && event.key === 'Escape') tour.stop();
	}

	const holeStyle = $derived.by(() => {
		if (!rect) return '';
		const left = Math.max(rect.left - RING_PADDING, 0);
		const top = Math.max(rect.top - RING_PADDING, 0);
		const right = rect.right + RING_PADDING;
		const bottom = rect.bottom + RING_PADDING;
		return `clip-path:polygon(evenodd,0 0,100% 0,100% 100%,0 100%,0 0,${left}px ${top}px,${left}px ${bottom}px,${right}px ${bottom}px,${right}px ${top}px,${left}px ${top}px)`;
	});

	// Kartu di kanan penanda; bila tidak muat atau penanda tidak ada, di tengah layar.
	const cardStyle = $derived.by(() => {
		if (!rect) return 'left:50%;top:50%;transform:translate(-50%,-50%)';
		const fitsRight = rect.right + CARD_GAP + CARD_WIDTH + EDGE <= window.innerWidth;
		const left = fitsRight ? rect.right + CARD_GAP : Math.min(Math.max(rect.left, EDGE), window.innerWidth - CARD_WIDTH - EDGE);
		const rawTop = fitsRight ? rect.top - 8 : rect.bottom + CARD_GAP;
		const top = rawTop + cardHeight + EDGE > window.innerHeight ? Math.max(rect.top - cardHeight - CARD_GAP, EDGE) : Math.max(rawTop, EDGE);
		return `left:${left}px;top:${top}px`;
	});
</script>

<svelte:window onkeydown={closeOnEscape} />

{#if tour.active && step}
	<!-- Latar dikaburkan dan digelapkan kecuali lubang di sekeliling sasaran, supaya perhatian tertuju ke sana. -->
	<div class="pointer-events-none fixed inset-0 z-[60] bg-black/25 backdrop-blur-sm" style={holeStyle} aria-hidden="true"></div>
	{#if rect}
		<div class="pointer-events-none fixed z-[61] rounded-lg border-4 border-warning-500" style="left:{rect.left - RING_PADDING}px;top:{rect.top - RING_PADDING}px;width:{rect.width + RING_PADDING * 2}px;height:{rect.height + RING_PADDING * 2}px" aria-hidden="true"></div>
		<span class="pointer-events-none fixed z-[61] flex h-7 w-7 items-center justify-center rounded-full bg-brand text-sm font-bold text-white" style="left:{rect.left - RING_PADDING - 14}px;top:{rect.top - RING_PADDING - 14}px" aria-hidden="true">{position}</span>
	{/if}
	<div bind:this={card} bind:clientHeight={cardHeight} tabindex="-1" role="dialog" aria-live="polite" aria-label={step.title} class="fixed z-[62] flex flex-col outline-none gap-3 rounded-xl border border-brand-line bg-white p-4 shadow-xl" style="width:{CARD_WIDTH}px;max-width:calc(100vw - 24px);{cardStyle}">
		<p class="text-xs font-semibold text-brand-muted">{format(text.tourCounter, { current: String(position), total: String(total) })}</p>
		<p class="text-base font-bold text-brand-ink">{step.title}</p>
		<p class="text-sm text-brand-muted">{step.body}</p>
		<div class="flex items-center justify-between gap-2">
			<Button label={text.tourStop} variant="tertiary" small onclick={() => tour.stop()} />
			<div class="flex gap-2">
				{#if tour.index > tour.range.first}<Button label={text.tourPrevious} variant="secondary" small onclick={() => tour.previous()} />{/if}
				<Button label={last ? text.tourFinish : text.tourNext} variant="primary" small onclick={advance} />
			</div>
		</div>
	</div>
{/if}
