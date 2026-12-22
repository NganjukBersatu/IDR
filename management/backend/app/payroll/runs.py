"""Penyusunan gaji per cabang dan periode: draf dihitung dari absensi dan lembur kasir, lalu bisa dihitung ulang selama belum disetujui."""

import json
from datetime import date
from uuid import UUID

from sqlalchemy import Row, text
from sqlalchemy.orm import Session

from app.core import messages
from app.core.access.actor import Actor
from app.core.errors import BAD_REQUEST, CONFLICT, NOT_FOUND, DomainError
from app.core.money import ZERO
from app.core.paging import next_token, position_after
from app.core.versioning import etag, stale
from app.payroll.calculation import calculate
from app.payroll.run_inputs import EmployeeSlip, load
from app.payroll.run_schemas import RunCreate, RunItemOut, RunLineOut, RunOut, RunPage, RunSummary

OUTLET_EXISTS = text("SELECT 1 FROM business_outlets WHERE business_id = :business AND id = :outlet AND archived_at IS NULL")
# Kunci per cabang supaya dua penyusunan untuk periode yang bertumpuk tidak lolos bersamaan.
LOCK_OUTLET = text("SELECT pg_advisory_xact_lock(hashtextextended('payroll_run:' || CAST(:outlet AS text), 0))")
OVERLAP = text("SELECT 1 FROM payroll_runs WHERE business_id = :business AND outlet_id = :outlet AND status <> 'voided' AND period_start <= :end AND period_end >= :start LIMIT 1")
INSERT_RUN = text(
    "INSERT INTO payroll_runs (business_id, outlet_id, created_by_account_id, period_start, period_end) VALUES (:business, :outlet, :account, :start, :end) RETURNING id"
)
LIST = text(
    "SELECT r.id, r.outlet_id, r.period_start, r.period_end, r.status, r.total_net, r.paid_amount, r.calculated_at, r.approved_at, r.version, "
    "(SELECT count(*) FROM payroll_run_lines l WHERE l.business_id = r.business_id AND l.run_id = r.id) AS employee_count, "
    "(SELECT count(*) FROM payroll_run_lines l WHERE l.business_id = r.business_id AND l.run_id = r.id AND cardinality(l.missing) > 0) AS incomplete_count "
    "FROM payroll_runs r WHERE r.business_id = :business AND (cardinality(CAST(:reach AS uuid[])) = 0 OR r.outlet_id = ANY(CAST(:reach AS uuid[]))) "
    "AND (CAST(:outlet AS uuid) IS NULL OR r.outlet_id = CAST(:outlet AS uuid)) "
    "AND (CAST(:after_start AS date) IS NULL OR (r.period_start, r.id) < (CAST(:after_start AS date), CAST(:after_id AS uuid))) "
    "ORDER BY r.period_start DESC, r.id DESC LIMIT :limit"
)
ONE = text(
    "SELECT r.id, r.outlet_id, r.period_start, r.period_end, r.status, r.total_net, r.paid_amount, r.calculated_at, r.approved_at, r.version, "
    "(SELECT count(*) FROM payroll_run_lines l WHERE l.business_id = r.business_id AND l.run_id = r.id) AS employee_count, "
    "(SELECT count(*) FROM payroll_run_lines l WHERE l.business_id = r.business_id AND l.run_id = r.id AND cardinality(l.missing) > 0) AS incomplete_count "
    "FROM payroll_runs r WHERE r.business_id = :business AND r.id = :id AND (cardinality(CAST(:reach AS uuid[])) = 0 OR r.outlet_id = ANY(CAST(:reach AS uuid[])))"
)
LOCK = text(
    "SELECT id, outlet_id, period_start, period_end, status, total_net, paid_amount, version FROM payroll_runs "
    "WHERE business_id = :business AND id = :id AND (cardinality(CAST(:reach AS uuid[])) = 0 OR outlet_id = ANY(CAST(:reach AS uuid[]))) FOR UPDATE"
)
LINES = text(
    "SELECT id, employee_id, employee_name, earnings, deductions, net_pay, missing, inputs FROM payroll_run_lines "
    "WHERE business_id = :business AND run_id = :run ORDER BY employee_name, id"
)
ITEMS = text(
    "SELECT i.line_id, i.code, i.kind, i.label, i.amount, i.quantity, i.component_id FROM payroll_run_items i "
    "JOIN payroll_run_lines l ON l.business_id = i.business_id AND l.id = i.line_id "
    "WHERE i.business_id = :business AND l.run_id = :run ORDER BY i.line_id, i.position"
)
DELETE_LINES = text("DELETE FROM payroll_run_lines WHERE business_id = :business AND run_id = :run")
INSERT_LINE = text(
    "INSERT INTO payroll_run_lines (business_id, run_id, employee_id, earnings, deductions, net_pay, missing, inputs, employee_name) "
    "VALUES (mgmt_business(), :run, :employee, :earnings, :deductions, :net_pay, CAST(:missing AS text[]), CAST(:inputs AS jsonb), :name)"
)
LINE_IDS = text("SELECT id, employee_id FROM payroll_run_lines WHERE business_id = :business AND run_id = :run")
INSERT_ITEM = text(
    "INSERT INTO payroll_run_items (business_id, line_id, component_id, amount, quantity, position, kind, code, label, deduction_account) "
    "VALUES (mgmt_business(), :line, :component, :amount, :quantity, :position, :kind, :code, :label, :deduction_account)"
)
FINISH = text("UPDATE payroll_runs SET total_net = :total_net, calculated_at = now(), updated_at = now(), version = version + 1 WHERE business_id = :business AND id = :id")


def _reach(actor: Actor) -> list[str]:
    return sorted(actor.outlet_ids)


def _summary(row: Row[tuple[object, ...]]) -> RunSummary:
    return RunSummary(
        id=str(row.id),
        outlet_id=str(row.outlet_id),
        period_start=row.period_start,
        period_end=row.period_end,
        status=row.status,
        total_net=row.total_net,
        paid_amount=row.paid_amount,
        employee_count=row.employee_count,
        incomplete_count=row.incomplete_count,
        etag=etag(row.version),
    )


def list_page(db: Session, actor: Actor, *, outlet_id: UUID | None, size: int, page_token: str | None) -> RunPage:
    scope = f"payroll_runs:{actor.business_id}:{outlet_id or ''}:{','.join(_reach(actor))}"
    after = position_after(page_token, scope)
    if after is not None and len(after) != 2:
        raise DomainError(messages.PAGE_POSITION_INVALID, BAD_REQUEST, "PAGE_TOKEN_INVALID", "page_token")
    values = {
        "business": actor.business_id,
        "reach": _reach(actor),
        "outlet": outlet_id,
        "after_start": None if after is None else date.fromisoformat(after[0]),
        "after_id": None if after is None else after[1],
        "limit": size + 1,
    }
    rows = db.execute(LIST, values).all()
    shown = rows[:size]
    token = next_token(scope, [shown[-1].period_start.isoformat(), str(shown[-1].id)]) if len(rows) > size else ""
    return RunPage(runs=[_summary(row) for row in shown], next_page_token=token)


def get(db: Session, actor: Actor, run_id: UUID | str) -> RunOut:
    row = db.execute(ONE, {"business": actor.business_id, "id": run_id, "reach": _reach(actor)}).first()
    if row is None:
        raise DomainError(messages.NOT_FOUND, NOT_FOUND, "PAYROLL_RUN_NOT_FOUND")
    params = {"business": actor.business_id, "run": row.id}
    items: dict[str, list[RunItemOut]] = {}
    for item in db.execute(ITEMS, params):
        items.setdefault(str(item.line_id), []).append(
            RunItemOut(code=item.code, kind=item.kind, label=item.label, amount=item.amount, quantity=item.quantity, component_id=None if item.component_id is None else str(item.component_id))
        )
    lines = [
        RunLineOut(
            id=str(line.id),
            employee_id=str(line.employee_id),
            employee_name=line.employee_name,
            earnings=line.earnings,
            deductions=line.deductions,
            net_pay=line.net_pay,
            missing=list(line.missing),
            inputs=line.inputs,
            items=items.get(str(line.id), []),
        )
        for line in db.execute(LINES, params)
    ]
    return RunOut(**_summary(row).model_dump(), calculated_at=row.calculated_at, approved_at=row.approved_at, lines=lines)


def lock(db: Session, actor: Actor, run_id: UUID | str) -> Row[tuple[object, ...]]:
    row = db.execute(LOCK, {"business": actor.business_id, "id": run_id, "reach": _reach(actor)}).first()
    if row is None:
        raise DomainError(messages.NOT_FOUND, NOT_FOUND, "PAYROLL_RUN_NOT_FOUND")
    return row


def _write_slips(db: Session, actor: Actor, run_id: str, employees: list[EmployeeSlip]) -> None:
    """Menghapus slip lama lalu menulis slip baru; tiga perintah tulis untuk seluruh cabang, bukan satu per karyawan."""
    slips = [(employee, calculate(employee.slip_input)) for employee in employees]
    db.execute(DELETE_LINES, {"business": actor.business_id, "run": run_id})
    if slips:
        db.execute(
            INSERT_LINE,
            [
                {
                    "run": run_id,
                    "employee": employee.employee_id,
                    "earnings": slip.total("earning"),
                    "deductions": slip.total("deduction"),
                    "net_pay": slip.net_pay,
                    "missing": list(slip.missing),
                    "inputs": json.dumps(employee.snapshot),
                    "name": employee.name,
                }
                for employee, slip in slips
            ],
        )
        line_ids = {str(row.employee_id): str(row.id) for row in db.execute(LINE_IDS, {"business": actor.business_id, "run": run_id})}
        items = [
            {
                "line": line_ids[employee.employee_id],
                "component": item.component_id,
                "amount": item.amount,
                "quantity": item.quantity,
                "position": position,
                "kind": item.kind,
                "code": item.code,
                "label": item.label,
                "deduction_account": item.deduction_account,
            }
            for employee, slip in slips
            for position, item in enumerate(slip.items)
        ]
        if items:
            db.execute(INSERT_ITEM, items)
    total = sum((slip.net_pay for _, slip in slips), ZERO)
    db.execute(FINISH, {"business": actor.business_id, "id": run_id, "total_net": total})


def create(db: Session, actor: Actor, body: RunCreate) -> RunOut:
    outlet = str(body.outlet_id)
    if not actor.reaches_outlet(outlet) or db.execute(OUTLET_EXISTS, {"business": actor.business_id, "outlet": outlet}).first() is None:
        raise DomainError(messages.FIELD_INVALID, BAD_REQUEST, "OUTLET_UNKNOWN", "outlet_id")
    db.execute(LOCK_OUTLET, {"outlet": outlet})
    window = {"business": actor.business_id, "outlet": outlet, "start": body.period_start, "end": body.period_end}
    if db.execute(OVERLAP, window).first() is not None:
        raise DomainError(messages.PAYROLL_RUN_OVERLAP, CONFLICT, "PAYROLL_RUN_OVERLAP", "period_start")
    employees = load(db, actor, outlet_id=outlet, start=body.period_start, end=body.period_end)
    run_id = db.execute(INSERT_RUN, {**window, "account": actor.account_id}).scalar_one()
    _write_slips(db, actor, str(run_id), employees)
    db.commit()
    return get(db, actor, run_id)


def recalculate(db: Session, actor: Actor, run_id: UUID, version: int) -> RunOut:
    current = lock(db, actor, run_id)
    if current.version != version:
        raise stale()
    if current.status != "draft":
        raise DomainError(messages.PAYROLL_RUN_NOT_DRAFT, CONFLICT, "PAYROLL_RUN_NOT_DRAFT")
    employees = load(db, actor, outlet_id=str(current.outlet_id), start=current.period_start, end=current.period_end)
    _write_slips(db, actor, str(current.id), employees)
    db.commit()
    return get(db, actor, run_id)
