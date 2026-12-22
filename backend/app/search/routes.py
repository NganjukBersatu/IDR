"""Bacaan pencarian untuk semua layar: teks pengganti yang dipakai server."""
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from app.core import search
from app.core.auth import current_user
from app.models.user import User

router = APIRouter(prefix="/search", tags=["search"])


class InterpretationOut(BaseModel):
    corrected: str | None


# Tidak di-cache: dihitung dari kamus di memori.
@router.get("/interpretation", response_model=InterpretationOut)
def interpretation(q: str = Query(max_length=100), _: User = Depends(current_user)):
    return InterpretationOut(corrected=search.corrected(q))
