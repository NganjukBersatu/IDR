"""Satu pintu kabar "data usaha berubah" ke layar Management yang terbuka.

Yang dikirim hanya sinyal per usaha, tidak pernah data; layar lalu membaca ulang lewat rute biasa yang memeriksa izin. Tidak ada
penarikan berkala: penarik data kasir (follower dan tombol Ambil data awal) menerbitkan sinyal setelah datanya tersimpan.
shortcut: hub hanya di dalam satu proses karena Management berjalan satu replika; bila replika lebih dari satu, sinyal lewat kanal Redis seperti app/core/live.py kasir.
"""

import asyncio
import signal
import threading
from collections.abc import AsyncIterator
from typing import Final

# Sinyal tidak membawa isi, jadi satu sinyal yang menunggu sudah mewakili semua perubahan sesudahnya; slot kedua untuk tanda berhenti.
QUEUE_SIZE: Final = 2
CHANGED: Final = "changed"
STOP: Final = "stop"
# Detak bernama, bukan komentar, supaya layar bisa membedakan "tidak ada perubahan" dari koneksi yang mati diam-diam.
HEARTBEAT_SECONDS: Final = 15
# Aliran ditutup berkala supaya sesi diperiksa lagi saat layar menyambung ulang; sesi yang sudah keluar tidak menerima sinyal lagi.
STREAM_SECONDS: Final = 600
STREAM_HEADERS: Final = {"Cache-Control": "no-store", "Connection": "keep-alive", "X-Accel-Buffering": "no"}


class LiveHub:
    """Antrean per layar terbuka, dikelompokkan per usaha; diterbitkan dari thread mana pun, dibaca di event loop."""

    def __init__(self) -> None:
        self._streams: dict[asyncio.Queue[str], str] = {}
        self._loop: asyncio.AbstractEventLoop | None = None
        self._closed = False

    def bind(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

    def subscribe(self, business_id: str) -> asyncio.Queue[str]:
        queue: asyncio.Queue[str] = asyncio.Queue(maxsize=QUEUE_SIZE)
        if self._closed:
            queue.put_nowait(STOP)
        self._streams[queue] = business_id
        return queue

    def unsubscribe(self, queue: asyncio.Queue[str]) -> None:
        self._streams.pop(queue, None)

    def publish(self, business_id: str) -> None:
        """Aman dipanggil dari thread penarik data; tanpa event loop (misalnya proses sekali jalan) sinyal dibuang karena tidak ada layar."""
        loop = self._loop
        if loop is None or loop.is_closed():
            return
        loop.call_soon_threadsafe(self._deliver, business_id)

    def close(self) -> None:
        """Mengakhiri semua aliran; dijalankan di event loop sebelum uvicorn menunggu koneksi terbuka selesai."""
        self._closed = True
        for queue in list(self._streams):
            while not queue.empty():
                queue.get_nowait()
            queue.put_nowait(STOP)

    def _deliver(self, business_id: str) -> None:
        for queue, owner in list(self._streams.items()):
            if owner == business_id and queue.empty():
                queue.put_nowait(CHANGED)


hub = LiveHub()


def close_on_shutdown_signal(loop: asyncio.AbstractEventLoop) -> None:
    """Uvicorn menunggu koneksi terbuka sebelum lifespan berhenti, jadi aliran diakhiri saat sinyal berhenti tiba; penangan uvicorn tetap jalan sesudahnya."""
    if threading.current_thread() is not threading.main_thread():
        return
    for number in (signal.SIGINT, signal.SIGTERM):
        previous = signal.getsignal(number)

        def handler(received: int, frame: object, previous: object = previous) -> None:
            loop.call_soon_threadsafe(hub.close)
            if callable(previous):
                previous(received, frame)

        signal.signal(number, handler)


def _event(name: str) -> str:
    return f"event: {name}\ndata: {{}}\n\n"


async def stream(business_id: str) -> AsyncIterator[str]:
    """Salam `resync` lalu `changed` setiap data usaha itu berubah, dengan detak; selesai setelah STREAM_SECONDS atau saat server berhenti."""
    queue = hub.subscribe(business_id)
    loop = asyncio.get_running_loop()
    deadline = loop.time() + STREAM_SECONDS
    try:
        yield _event("resync")
        while True:
            remaining = deadline - loop.time()
            if remaining <= 0:
                return
            try:
                item = await asyncio.wait_for(queue.get(), timeout=min(HEARTBEAT_SECONDS, remaining))
            except TimeoutError:
                yield _event("beat")
                continue
            if item == STOP:
                return
            yield _event(CHANGED)
    finally:
        hub.unsubscribe(queue)
