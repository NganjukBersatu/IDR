"""Rute karyawan dan tarif gaji; gaji termasuk data rahasia, jadi semua jawaban tidak disimpan cache."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.core import messages
from app.core.access.actor import Actor
from app.core.access.guard import requires
from app.core.database import get_db
from app.core.errors import FORBIDDEN, DomainError
from app.core.paging import page_size
from app.core.versioning import expected_version
from app.payroll import employees
from app.payroll.employee_schemas import EmployeeCreate, EmployeeOut, EmployeePage, EmployeePatch, PayTermsList, PayTermsOut, PayTermsWrite, PosCandidatePage

router = APIRouter(prefix="/v1/employees", tags=["employees"])
MANAGE = "payroll.manage"


def reader(actor: Actor = Depends(requires("business.view"))) -> Actor:
    if not (actor.can("payroll.view") or actor.can(MANAGE) or actor.can("payroll.approve")):
        raise DomainError(messages.PERMISSION_DENIED, FORBIDDEN, "PERMISSION_DENIED")
    return actor


def _single(response: Response, employee: EmployeeOut) -> EmployeeOut:
    response.headers["Cache-Control"] = "no-store"
    response.headers["ETag"] = employee.etag
    return employee


@router.get("")
def list_employees(
    response: Response,
    outlet_id: UUID | None = None,
    include_left: bool = False,
    q: str | None = Query(None, max_length=100),
    size: int | None = Query(None, alias="page_size"),
    page_token: str | None = Query(None, max_length=1024),
    actor: Actor = Depends(reader),
    db: Session = Depends(get_db),
) -> EmployeePage:
    response.headers["Cache-Control"] = "no-store"
    return employees.list_page(db, actor, outlet_id=outlet_id, include_left=include_left, search=q, size=page_size(size), page_token=page_token)


@router.get("/pos-candidates")
def list_pos_candidates(
    response: Response,
    size: int | None = Query(None, alias="page_size"),
    page_token: str | None = Query(None, max_length=1024),
    actor: Actor = Depends(requires(MANAGE)),
    db: Session = Depends(get_db),
) -> PosCandidatePage:
    """Pengguna kasir yang belum dicatat sebagai karyawan."""
    response.headers["Cache-Control"] = "no-store"
    return employees.pos_candidates(db, actor, size=page_size(size), page_token=page_token)


@router.get("/{employee_id}")
def get_employee(employee_id: UUID, response: Response, actor: Actor = Depends(reader), db: Session = Depends(get_db)) -> EmployeeOut:
    return _single(response, employees.get(db, actor, employee_id))


@router.post("", status_code=201)
def create_employee(body: EmployeeCreate, response: Response, actor: Actor = Depends(requires(MANAGE)), db: Session = Depends(get_db)) -> EmployeeOut:
    return _single(response, employees.create(db, actor, body))


@router.patch("/{employee_id}")
def update_employee(
    employee_id: UUID, body: EmployeePatch, response: Response, version: int = Depends(expected_version), actor: Actor = Depends(requires(MANAGE)), db: Session = Depends(get_db)
) -> EmployeeOut:
    return _single(response, employees.update(db, actor, employee_id, version, body))


@router.get("/{employee_id}/pay-terms")
def list_pay_terms(employee_id: UUID, response: Response, actor: Actor = Depends(reader), db: Session = Depends(get_db)) -> PayTermsList:
    response.headers["Cache-Control"] = "no-store"
    return employees.pay_terms(db, actor, employee_id)


@router.post("/{employee_id}/pay-terms", status_code=201)
def add_pay_terms(employee_id: UUID, body: PayTermsWrite, response: Response, actor: Actor = Depends(requires(MANAGE)), db: Session = Depends(get_db)) -> PayTermsOut:
    response.headers["Cache-Control"] = "no-store"
    return employees.add_pay_terms(db, actor, employee_id, body)


@router.delete("/{employee_id}", status_code=204)
def delete_employee(employee_id: UUID, version: int = Depends(expected_version), actor: Actor = Depends(requires(MANAGE)), db: Session = Depends(get_db)) -> Response:
    employees.remove(db, actor, employee_id, version)
    return Response(status_code=204)
