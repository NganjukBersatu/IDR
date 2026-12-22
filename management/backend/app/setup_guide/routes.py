"""Panduan awal: status langkah dari kosong sampai berjalan."""

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.core.access.actor import Actor
from app.core.access.guard import requires
from app.core.database import get_db
from app.setup_guide.service import GuideStep, OutletSteps, guide_steps, outlet_steps

router = APIRouter(prefix="/v1/setup-guide", tags=["setup-guide"])


@router.get("/steps")
def list_steps(response: Response, _: Actor = Depends(requires("business.view")), db: Session = Depends(get_db)) -> list[GuideStep]:
    response.headers["Cache-Control"] = "no-store"
    return guide_steps(db)


@router.get("/outlets")
def list_outlet_steps(response: Response, actor: Actor = Depends(requires("business.view")), db: Session = Depends(get_db)) -> list[OutletSteps]:
    response.headers["Cache-Control"] = "no-store"
    return outlet_steps(db, actor)
