"""Gambar dari tautan luar di slide SOP disalin ke media SOP toko, sehingga slide hanya memuat berkas milik sistem.

Hanya baris gambar `![alt](https://...)` yang berdiri sendiri, bentuk yang sama dengan yang dibaca markdown.ts di web dan PWA.
Baris video (dikenali dari ekstensinya) dibiarkan apa adanya sampai jalurnya diputuskan.
"""
import re
from collections.abc import Sequence

from sqlalchemy.orm import Session

from app.core.errors import DomainError
from app.core.http import public_base_url, sop_media_names, sop_media_url
from app.core.remote_media.fetch import RemoteFetchError
from app.core.remote_media.importer import downloaded_image, downloaded_images
from app.core.uploads import UploadedFile
from web.management.sop import media, messages

IMAGE_LINE = re.compile(r"^(?P<indent>\s*)!\[(?P<alt>[^\]]*)\]\((?P<url>https?://\S+)\)(?P<trail>\s*)$")
VIDEO_FILE = re.compile(r"\.(?:mp4|mov|m4v|webm)(?:[?#]\S*)?$", re.IGNORECASE)
MAX_LINKS_PER_SAVE = 10
# Kode berbeda dari pengumuman: kalimatnya menyebut nomor slide, jadi web menampilkan kalimat server, bukan kalimat umum kode itu.
IMAGE_LINK_UNREADABLE_CODE = "SOP_IMAGE_LINK_UNREADABLE"
TOO_MANY_IMAGE_LINKS_CODE = "TOO_MANY_IMAGE_LINKS"
# Satu tautan tanpa nomor slide: kalimat umum kode ini di web sama artinya dengan pengumuman.
ONE_IMAGE_LINK_UNREADABLE_CODE = "IMAGE_LINK_UNREADABLE"


def _remote_url(line: str) -> str | None:
    found = IMAGE_LINE.match(line)
    if found is None:
        return None
    url = found.group("url")
    if VIDEO_FILE.search(url) or sop_media_names(url):
        return None
    return url


def remote_links(bodies: Sequence[str]) -> list[tuple[int, str]]:
    """(nomor slide mulai 1, tautan) untuk setiap gambar luar yang belum disalin, tanpa ganda, urut kemunculan."""
    seen: set[str] = set()
    found: list[tuple[int, str]] = []
    for index, body in enumerate(bodies, start=1):
        for line in body.splitlines():
            url = _remote_url(line)
            if url is not None and url not in seen:
                seen.add(url)
                found.append((index, url))
    return found


def _rewritten(body: str, addresses: dict[str, str]) -> str:
    lines = []
    for line in body.splitlines(keepends=True):
        content = line.rstrip("\r\n")
        url = _remote_url(content)
        if url in addresses:
            found = IMAGE_LINE.match(content)
            line = f"{found['indent']}![{found['alt']}]({addresses[url]}){found['trail']}{line[len(content):]}"
        lines.append(line)
    return "".join(lines)


def copied_bodies(db: Session, bodies: Sequence[str], limit: int = MAX_LINKS_PER_SAVE) -> list[str]:
    """Isi slide dengan setiap gambar luar diganti salinannya; DomainError menyebut slide yang tautannya gagal.

    Semua gambar diambil lebih dulu, baru disimpan, sehingga satu tautan yang gagal tidak meninggalkan salinan setengah jadi.
    """
    links = remote_links(bodies)
    if not links:
        return list(bodies)
    if len(links) > limit:
        raise DomainError(messages.TOO_MANY_IMAGE_LINKS.format(limit=limit), code=TOO_MANY_IMAGE_LINKS_CODE)
    results = downloaded_images(db, [url for _, url in links])
    for slide, url in links:
        if isinstance(results[url], RemoteFetchError):
            raise DomainError(messages.IMAGE_LINK_UNREADABLE.format(slide=slide), code=IMAGE_LINK_UNREADABLE_CODE) from results[url]
    return _saved(db, bodies, {url: file for url, file in results.items() if isinstance(file, UploadedFile)})


def copied_where_possible(db: Session, bodies: Sequence[str], limit: int) -> tuple[list[str], list[int]]:
    """Untuk data lama: setiap gambar yang bisa diambil disalin, sisanya dibiarkan; mengembalikan isi baru dan nomor slide yang gagal."""
    links = remote_links(bodies)[:limit]
    results = downloaded_images(db, [url for _, url in links]) if links else {}
    failed = sorted({slide for slide, url in links if isinstance(results[url], RemoteFetchError)})
    return _saved(db, bodies, {url: file for url, file in results.items() if isinstance(file, UploadedFile)}), failed


def copied_link(db: Session, url: str) -> str:
    """Satu tautan gambar yang baru ditempel di editor, disalin menjadi media SOP; mengembalikan nama berkasnya."""
    try:
        file = downloaded_image(db, url)
    except RemoteFetchError as error:
        raise DomainError(messages.ONE_IMAGE_LINK_UNREADABLE, code=ONE_IMAGE_LINK_UNREADABLE_CODE) from error
    return media.save(db, file)


def _saved(db: Session, bodies: Sequence[str], downloaded: dict[str, UploadedFile]) -> list[str]:
    base = public_base_url()
    addresses = {url: sop_media_url(base, media.save(db, file)) for url, file in downloaded.items()}
    return [_rewritten(body, addresses) for body in bodies]
