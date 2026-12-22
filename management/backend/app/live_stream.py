"""Aliran sinyal perubahan data usaha untuk layar Management yang terbuka (app.core.live)."""

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from app.core import live, messages
from app.core.access.actor import Actor
from app.core.access.guard import signed_in_briefly
from app.core.errors import FORBIDDEN, DomainError

router = APIRouter(prefix="/v1", tags=["live"])


@router.get("/live")
def live_stream(actor: Actor = Depends(signed_in_briefly)) -> StreamingResponse:
    """Hanya sinyal tanpa data; setiap anggota usaha aktif boleh mendengar, karena layar membaca datanya lewat rute yang memeriksa izin."""
    if actor.business_id is None:
        raise DomainError(messages.BUSINESS_UNKNOWN, FORBIDDEN, "NO_ACTIVE_BUSINESS")
    return StreamingResponse(live.stream(str(actor.business_id)), media_type="text/event-stream", headers=live.STREAM_HEADERS)
