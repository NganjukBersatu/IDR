"""Langkah pengaturan yang masih kosong, hanya dari data yang benar-benar belum ada; tidak ada angka tebakan dan semuanya opsional."""

from datetime import timedelta
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.clock import today
from app.core.money import ZERO
from app.ledger import queries

StepKey = Literal["opening_balances", "capital", "pay_terms"]
BUSINESS = text("SELECT time_zone FROM businesses WHERE id = mgmt_business()")
OPENING_SET = text("SELECT 1 FROM opening_balance_sets WHERE business_id = mgmt_business() LIMIT 1")
# Karyawan yang masih bekerja dan belum punya satu pun tarif gaji.
WITHOUT_TERMS = text(
    "SELECT count(*) FROM employees e WHERE e.business_id = mgmt_business() AND e.left_on IS NULL "
    "AND (CAST(:outlet AS uuid) IS NULL OR e.outlet_id = CAST(:outlet AS uuid)) "
    "AND NOT EXISTS (SELECT 1 FROM employee_pay_terms t WHERE t.business_id = e.business_id AND t.employee_id = e.id)"
)


class SetupStep(BaseModel):
    key: StepKey
    # Jumlah yang belum diatur bila langkahnya berhitung (karyawan), selainnya 0.
    count: int


def setup_steps(db: Session, *, outlet_id: str | None) -> list[SetupStep]:
    steps: list[SetupStep] = []
    if db.execute(OPENING_SET).first() is None:
        steps.append(SetupStep(key="opening_balances", count=0))
    on = today(db.execute(BUSINESS).scalar_one())
    day_after = on + timedelta(days=1)
    capital: Decimal = -sum((balance.opening for balance in queries.balances(db, start=day_after, end=day_after, outlet_id=outlet_id) if balance.system_key == "owner_capital"), ZERO)
    if capital == ZERO:
        steps.append(SetupStep(key="capital", count=0))
    missing = db.execute(WITHOUT_TERMS, {"outlet": outlet_id}).scalar_one()
    if missing > 0:
        steps.append(SetupStep(key="pay_terms", count=missing))
    return steps
