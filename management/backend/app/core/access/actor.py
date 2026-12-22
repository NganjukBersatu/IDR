"""Siapa yang sedang meminta: akun, usaha aktifnya, izin perannya, dan cabang yang boleh disentuh."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Actor:
    account_id: str
    session_id: str
    business_id: str | None
    permissions: frozenset[str]
    # Kosong berarti semua cabang usaha aktif.
    outlet_ids: frozenset[str]

    def can(self, permission: str) -> bool:
        return permission in self.permissions

    def reaches_outlet(self, outlet_id: str) -> bool:
        return not self.outlet_ids or outlet_id in self.outlet_ids
