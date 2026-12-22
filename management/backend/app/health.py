"""Pemeriksaan hidup untuk Railway: hanya proses, bukan ketergantungan luar (aturan 18.6)."""

from fastapi import APIRouter

router = APIRouter()


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
