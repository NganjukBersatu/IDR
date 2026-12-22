"""Rute komponen gaji dan pemasangannya ke karyawan; jawaban tidak disimpan cache karena memuat data gaji."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.core.access.actor import Actor
from app.core.access.guard import requires
from app.core.database import get_db
from app.core.paging import page_size
from app.core.versioning import expected_version
from app.payroll import components
from app.payroll.component_schemas import (
    ComponentCreate,
    ComponentOut,
    ComponentPage,
    ComponentPatch,
    EmployeeComponentCreate,
    EmployeeComponentList,
    EmployeeComponentOut,
    EmployeeComponentPatch,
)
from app.payroll.employee_routes import MANAGE, reader

router = APIRouter(prefix="/v1", tags=["payroll-components"])


def _single(response: Response, component: ComponentOut) -> ComponentOut:
    response.headers["Cache-Control"] = "no-store"
    response.headers["ETag"] = component.etag
    return component


def _assignment(response: Response, assignment: EmployeeComponentOut) -> EmployeeComponentOut:
    response.headers["Cache-Control"] = "no-store"
    response.headers["ETag"] = assignment.etag
    return assignment


@router.get("/payroll-components")
def list_components(
    response: Response,
    archived: bool = False,
    size: int | None = Query(None, alias="page_size"),
    page_token: str | None = Query(None, max_length=1024),
    actor: Actor = Depends(reader),
    db: Session = Depends(get_db),
) -> ComponentPage:
    response.headers["Cache-Control"] = "no-store"
    return components.list_page(db, actor, archived=archived, size=page_size(size), page_token=page_token)


@router.get("/payroll-components/{component_id}")
def get_component(component_id: UUID, response: Response, actor: Actor = Depends(reader), db: Session = Depends(get_db)) -> ComponentOut:
    return _single(response, components.get(db, actor, component_id))


@router.post("/payroll-components", status_code=201)
def create_component(body: ComponentCreate, response: Response, actor: Actor = Depends(requires(MANAGE)), db: Session = Depends(get_db)) -> ComponentOut:
    return _single(response, components.create(db, actor, body))


@router.patch("/payroll-components/{component_id}")
def update_component(
    component_id: UUID, body: ComponentPatch, response: Response, version: int = Depends(expected_version), actor: Actor = Depends(requires(MANAGE)), db: Session = Depends(get_db)
) -> ComponentOut:
    return _single(response, components.update(db, actor, component_id, version, body))


@router.post("/payroll-components/{component_id}:archive")
def archive_component(component_id: UUID, response: Response, version: int = Depends(expected_version), actor: Actor = Depends(requires(MANAGE)), db: Session = Depends(get_db)) -> ComponentOut:
    return _single(response, components.set_archived(db, actor, component_id, version, archive=True))


@router.post("/payroll-components/{component_id}:restore")
def restore_component(component_id: UUID, response: Response, version: int = Depends(expected_version), actor: Actor = Depends(requires(MANAGE)), db: Session = Depends(get_db)) -> ComponentOut:
    return _single(response, components.set_archived(db, actor, component_id, version, archive=False))


@router.delete("/payroll-components/{component_id}", status_code=204)
def delete_component(component_id: UUID, version: int = Depends(expected_version), actor: Actor = Depends(requires(MANAGE)), db: Session = Depends(get_db)) -> Response:
    components.remove(db, actor, component_id, version)
    return Response(status_code=204)


@router.get("/employees/{employee_id}/components")
def list_assignments(employee_id: UUID, response: Response, actor: Actor = Depends(reader), db: Session = Depends(get_db)) -> EmployeeComponentList:
    response.headers["Cache-Control"] = "no-store"
    return components.assignments(db, actor, employee_id)


@router.post("/employees/{employee_id}/components", status_code=201)
def assign_component(employee_id: UUID, body: EmployeeComponentCreate, response: Response, actor: Actor = Depends(requires(MANAGE)), db: Session = Depends(get_db)) -> EmployeeComponentOut:
    return _assignment(response, components.assign(db, actor, employee_id, body))


@router.patch("/employees/{employee_id}/components/{assignment_id}")
def change_assignment(
    employee_id: UUID,
    assignment_id: UUID,
    body: EmployeeComponentPatch,
    response: Response,
    version: int = Depends(expected_version),
    actor: Actor = Depends(requires(MANAGE)),
    db: Session = Depends(get_db),
) -> EmployeeComponentOut:
    return _assignment(response, components.change_assignment(db, actor, employee_id, assignment_id, version, body))
