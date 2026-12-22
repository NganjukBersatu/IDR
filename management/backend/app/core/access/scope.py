"""Jangkauan cabang untuk laporan dan pencatatan: satu aturan untuk semua modul."""

import uuid

from app.core import messages
from app.core.access.actor import Actor
from app.core.errors import FORBIDDEN, DomainError


def report_outlet(actor: Actor, outlet_id: uuid.UUID | None) -> str | None:
    """Cabang yang boleh dibaca atau ditulis; None berarti gabungan semua cabang.

    Akun yang dibatasi cabang wajib memilih salah satu cabangnya dan tidak pernah melihat gabungan, karena gabungan memuat cabang lain.
    """
    if outlet_id is None:
        if actor.outlet_ids:
            raise DomainError(messages.PERMISSION_DENIED, FORBIDDEN, "OUTLET_REQUIRED", field="outlet_id")
        return None
    if not actor.reaches_outlet(str(outlet_id)):
        raise DomainError(messages.PERMISSION_DENIED, FORBIDDEN, "PERMISSION_DENIED", field="outlet_id")
    return str(outlet_id)
