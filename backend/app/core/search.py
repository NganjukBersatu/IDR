"""Satu-satunya aturan pencarian teks: setiap kata yang diketik wajib ada (urutan bebas), dengan spasi yang hilang dan salah ketik pada kata yang tidak dikenal; indeks GIN trigram melayani pencocokan potongan kata."""
import unicodedata
from collections.abc import Callable

from rapidfuzz import process
from rapidfuzz.distance import DamerauLevenshtein
from sqlalchemy import ColumnElement, and_, bindparam, or_, text, true
from sqlalchemy.engine import Connection

from app.core import search_terms


def trigram_opclass(bind: Connection) -> str:
    """gin_trgm_ops dengan skema pemilik ekstensinya, supaya indeks trigram bisa dibuat dari skema mana pun, termasuk skema demo yang hanya melihat dirinya."""
    schema = bind.scalar(text("SELECT quote_ident(n.nspname) FROM pg_extension e JOIN pg_namespace n ON n.oid = e.extnamespace WHERE e.extname = 'pg_trgm'"))
    if schema is None:
        raise RuntimeError("Ekstensi pg_trgm belum terpasang; migrasi d4f6a8c0e215 memasangnya.")
    return f"{schema}.gin_trgm_ops"


Has = Callable[..., ColumnElement[bool]]
MIN_TYPO_LENGTH = 4
TWO_TYPO_LENGTH = 8
MAX_CORRECTIONS = 5
# shortcut: hanya 10 kata pertama yang dipakai, naikkan bila ada pencarian wajar yang lebih panjang.
MAX_WORDS = 10


def _fragment(column, typed: str) -> ColumnElement[bool]:
    escaped = typed.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return column.ilike(bindparam(None, f"%{escaped}%", unique=True), escape="\\")


def words_of(text: str) -> list[str]:
    """Kata dipecah dengan aturan yang sama dengan kamus, sehingga "kasir.uji" dan "kair.uji" diperlakukan seperti kata yang dipisah spasi."""
    return list(dict.fromkeys(search_terms.WORD.findall(unicodedata.normalize("NFC", text).lower())))[:MAX_WORDS]


def contains(column, text: str) -> ColumnElement[bool]:
    """Setiap kata yang diketik wajib ada di kolom (urutan bebas); kata yang tidak dikenal ikut dicocokkan dengan ejaan terdekat atau gabungan dua kata."""
    return across(text, lambda has: has(column))


def across(text: str, where: Callable[[Has], ColumnElement[bool]]) -> ColumnElement[bool]:
    """Setiap kata boleh ditemukan di kolom mana pun yang disebut `where`, tetapi semua kata wajib ditemukan."""
    terms = search_terms.current()
    return and_(true(), *(where(_finder(word, terms)) for word in words_of(text)))


def _finder(word: str, terms: search_terms.Terms) -> Has:
    options = _options(word, terms)
    # Nilai dikirim terikat dengan karakter pola diloloskan, dan indeks GIN trigram melayani kata minimal tiga huruf.
    return lambda column: or_(*(and_(*(_fragment(column, part) for part in option)) for option in options))


def corrected(text: str) -> str | None:
    """Teks pengganti untuk ditampilkan ke pengguna, kosong bila ketikannya dipakai apa adanya."""
    terms = search_terms.current()
    words = words_of(text)
    # Pengganti terbaik berada tepat setelah ketikan asli.
    replaced = [" ".join((options[1:] or options)[0]) for options in (_options(word, terms) for word in words)]
    return " ".join(replaced) if replaced != words else None


def _options(word: str, terms: search_terms.Terms) -> list[tuple[str, ...]]:
    """Ketikan asli selalu ikut, dan kata yang tidak dikenal ditambah penggantinya: gabungan dua kata atau ejaan terdekat."""
    typed = [(word,)]
    if len(word) < MIN_TYPO_LENGTH or not word.isalpha() or any(known.startswith(word) for known in terms.words):
        return typed
    if word in terms.joined:
        return [*typed, terms.joined[word]]
    allowed = 1 if len(word) < TWO_TYPO_LENGTH else 2
    found = process.extract(word, terms.words, scorer=DamerauLevenshtein.distance, score_cutoff=allowed, limit=None)
    if not found:
        return typed
    best = min(distance for _, distance, _ in found)
    closest = sorted((known for known, distance, _ in found if distance == best), key=lambda known: (-terms.frequency[known], known))
    return [*typed, *((known,) for known in closest[:MAX_CORRECTIONS])]
