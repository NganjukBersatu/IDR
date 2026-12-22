
// Penyaringan di browser, dengan aturan yang sama dengan app.core.search di server.
const MIN_TYPO_LENGTH = 4;
const TWO_TYPO_LENGTH = 8;

/** Teks tanpa beda huruf besar kecil dan aksen. */
export const folded = (text: string): string => text.toLowerCase().normalize('NFD').replace(/\p{M}/gu, '');

/** Kata dipecah seperti di server: huruf dan angka saja, jadi "kasir.uji" menjadi dua kata. */
const wordsOf = (text: string): string[] => folded(text).match(/[\p{L}\p{N}]+/gu) ?? [];

const at = (cells: number[], index: number): number => cells[index] ?? 0;

function distance(a: string, b: string): number {
	let before: number[] = [];
	let previous = Array.from({ length: b.length + 1 }, (_, j) => j);
	for (let i = 1; i <= a.length; i++) {
		const current = [i];
		for (let j = 1; j <= b.length; j++) {
			const cost = a[i - 1] === b[j - 1] ? 0 : 1;
			let best = Math.min(at(previous, j) + 1, at(current, j - 1) + 1, at(previous, j - 1) + cost);
			if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) best = Math.min(best, at(before, j - 2) + 1);
			current.push(best);
		}
		before = previous;
		previous = current;
	}
	return at(previous, b.length);
}

function loosely(word: string, text: string): boolean {
	if (text.includes(word)) return true;
	if (word.length < MIN_TYPO_LENGTH || !/^\p{L}+$/u.test(word)) return false;
	const allowed = word.length < TWO_TYPO_LENGTH ? 1 : 2;
	return text.replaceAll(' ', '').includes(word) || text.split(' ').some((known) => distance(word, known) <= allowed);
}

/** Baris yang memuat semua kata ketikan; bila tidak ada satu pun, baru salah ketik dan spasi yang hilang dimaafkan. */
export function matching<T>(rows: T[], query: string, textOf: (row: T) => string): T[] {
	const words = wordsOf(query);
	if (words.length === 0) return rows;
	const read = rows.map((row) => ({ row, text: wordsOf(textOf(row)).join(' ') }));
	const exact = read.filter(({ text }) => words.every((word) => text.includes(word)));
	const found = exact.length > 0 ? exact : read.filter(({ text }) => words.every((word) => loosely(word, text)));
	return found.map(({ row }) => row);
}
