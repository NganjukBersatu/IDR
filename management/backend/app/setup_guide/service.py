"""Status langkah panduan awal, dihitung hanya dari data yang benar-benar ada; langkah yang tidak bisa dihitung dilaporkan tanpa status."""

from typing import Literal

from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.access.actor import Actor

StepKey = Literal["link_store", "members", "expense_categories", "suppliers", "close_books"]

LINKED = text(
    "SELECT EXISTS (SELECT 1 FROM store_links l JOIN pos_sync_states s ON s.store_link_id = l.id AND s.last_success_at IS NOT NULL WHERE l.business_id = mgmt_business() AND l.unlinked_at IS NULL)"
)
MEMBERS = text("SELECT count(*) > 1 FROM business_members WHERE business_id = mgmt_business() AND revoked_at IS NULL")
HAS_CATEGORIES = text("SELECT EXISTS (SELECT 1 FROM expense_categories WHERE business_id = mgmt_business() AND archived_at IS NULL)")
HAS_SUPPLIERS = text("SELECT EXISTS (SELECT 1 FROM suppliers WHERE business_id = mgmt_business() AND archived_at IS NULL)")
HAS_CLOSED_PERIOD = text("SELECT EXISTS (SELECT 1 FROM ledger_periods WHERE business_id = mgmt_business())")
OUTLET_STEPS = text(
    "SELECT o.id, o.name, "
    "(SELECT count(*) FROM pos_payment_methods m WHERE m.business_id = o.business_id AND m.outlet_id = o.id) AS methods_total, "
    "(SELECT count(*) FROM pos_payment_methods m WHERE m.business_id = o.business_id AND m.outlet_id = o.id "
    "AND NOT EXISTS (SELECT 1 FROM payment_method_accounts p WHERE p.business_id = m.business_id AND p.payment_method_id = m.id)) AS methods_unmapped, "
    "EXISTS (SELECT 1 FROM opening_balance_lines l WHERE l.business_id = o.business_id AND l.outlet_id = o.id) AS has_opening, "
    "(SELECT count(*) FROM employees e WHERE e.business_id = o.business_id AND e.outlet_id = o.id AND e.left_on IS NULL) AS employees_total, "
    "(SELECT count(*) FROM employees e WHERE e.business_id = o.business_id AND e.outlet_id = o.id AND e.left_on IS NULL "
    "AND NOT EXISTS (SELECT 1 FROM employee_pay_terms t WHERE t.business_id = e.business_id AND t.employee_id = e.id)) AS employees_without_terms, "
    "(SELECT count(*) FROM fixed_assets a WHERE a.business_id = o.business_id AND a.outlet_id = o.id) AS assets, "
    "(SELECT count(*) FROM loans n WHERE n.business_id = o.business_id AND n.outlet_id = o.id) AS loans, "
    "(SELECT count(*) FROM payables b WHERE b.business_id = o.business_id AND b.outlet_id = o.id) AS payables, "
    "EXISTS (SELECT 1 FROM payroll_runs r WHERE r.business_id = o.business_id AND r.outlet_id = o.id AND r.approved_at IS NOT NULL AND r.voided_at IS NULL) AS has_payroll "
    "FROM business_outlets o JOIN store_links l ON l.id = o.store_link_id AND l.unlinked_at IS NULL "
    "WHERE o.business_id = mgmt_business() AND o.archived_at IS NULL ORDER BY o.name, o.id"
)


class GuideStep(BaseModel):
    key: StepKey
    done: bool
    # Jumlah yang belum beres bila langkahnya berhitung (metode bayar, karyawan), selainnya 0.
    count: int


def guide_steps(db: Session) -> list[GuideStep]:
    return [
        GuideStep(key="link_store", done=bool(db.execute(LINKED).scalar()), count=0),
        GuideStep(key="members", done=bool(db.execute(MEMBERS).scalar()), count=0),
        GuideStep(key="expense_categories", done=bool(db.execute(HAS_CATEGORIES).scalar()), count=0),
        GuideStep(key="suppliers", done=bool(db.execute(HAS_SUPPLIERS).scalar()), count=0),
        GuideStep(key="close_books", done=bool(db.execute(HAS_CLOSED_PERIOD).scalar()), count=0),
    ]


class OutletStep(BaseModel):
    key: Literal["payment_methods", "opening_balances", "employees", "fixed_assets", "loans", "payables", "payroll_run"]
    done: bool
    # Metode bayar belum dipetakan dan karyawan tanpa tarif bila ada; selainnya jumlah yang terdaftar.
    count: int


class OutletSteps(BaseModel):
    outlet_id: str
    name: str
    steps: list[OutletStep]


def outlet_steps(db: Session, actor: Actor) -> list[OutletSteps]:
    return [
        OutletSteps(
            outlet_id=str(row.id),
            name=row.name,
            steps=[
                OutletStep(key="payment_methods", done=row.methods_total > 0 and row.methods_unmapped == 0, count=row.methods_unmapped),
                OutletStep(key="opening_balances", done=row.has_opening, count=0),
                OutletStep(key="employees", done=row.employees_total > 0 and row.employees_without_terms == 0, count=row.employees_without_terms),
                OutletStep(key="fixed_assets", done=row.assets > 0, count=row.assets),
                OutletStep(key="loans", done=row.loans > 0, count=row.loans),
                OutletStep(key="payables", done=row.payables > 0, count=row.payables),
                OutletStep(key="payroll_run", done=row.has_payroll, count=0),
            ],
        )
        for row in db.execute(OUTLET_STEPS)
        if actor.reaches_outlet(str(row.id))
    ]
