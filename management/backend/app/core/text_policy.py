"""Satu kebijakan teks (aturan 21.3): teks simpanan dinormalkan NFC, dan pencocokan tanpa beda huruf memakai bentuk lipat yang sama saat menulis dan mencari."""

import re
import unicodedata

_SPACES = re.compile(r"\s+")


def tidy(value: str) -> str:
    """Bentuk simpanan: NFC, spasi beruntun menjadi satu, tanpa spasi di tepi."""
    return _SPACES.sub(" ", unicodedata.normalize("NFC", value)).strip()


def folded(value: str) -> str:
    """Kunci pencocokan untuk kolom *_folded; casefold bisa menghasilkan bentuk tak ternormal, jadi dinormalkan ulang."""
    return unicodedata.normalize("NFC", tidy(value).casefold())


def search_key(value: str | None) -> str | None:
    """Kata cari yang sudah dilipat; kosong berarti daftar tidak disaring."""
    return folded(value or "") or None
