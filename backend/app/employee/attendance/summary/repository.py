"""Database reads for the monthly summary."""
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.attendance import Attendance
from app.models.schedule import Schedule
from app.models.shift_code import ShiftCode


def records_between(db: Session, user_ids: list[str], first: date, last: date) -> list[Attendance]:
    """The records of all the people asked for in the range: one query, however many people."""
    return list(
        db.scalars(
            select(Attendance)
            .where(Attendance.user_id.in_(user_ids), Attendance.date >= first, Attendance.date <= last)
            .order_by(Attendance.date, Attendance.created_at)
        ).all()
    )


def schedules_between(db: Session, user_ids: list[str], first: date, last: date) -> list[Schedule]:
    return list(
        db.scalars(
            select(Schedule).where(Schedule.user_id.in_(user_ids), Schedule.date >= first, Schedule.date <= last)
        ).all()
    )


def codes_by_id(db: Session, code_ids: set[str]) -> dict[str, ShiftCode]:
    if not code_ids:
        return {}
    return {code.id: code for code in db.scalars(select(ShiftCode).where(ShiftCode.id.in_(code_ids))).all()}


def schedules_by_id(db: Session, schedule_ids: set[str]) -> dict[str, Schedule]:
    if not schedule_ids:
        return {}
    return {schedule.id: schedule for schedule in db.scalars(select(Schedule).where(Schedule.id.in_(schedule_ids))).all()}


def schedules_in(db: Session, first: date, last: date) -> list[Schedule]:
    """Every schedule of the range, whoever it belongs to."""
    return list(db.scalars(select(Schedule).where(Schedule.date >= first, Schedule.date <= last).order_by(Schedule.id)).all())


def recorded_shifts(db: Session, first: date, last: date) -> set[tuple[str, date, str | None]]:
    """The person, day, and shift code of every record in the range."""
    rows = db.execute(select(Attendance.user_id, Attendance.date, Attendance.shift_code_id).where(Attendance.date >= first, Attendance.date <= last)).all()
    return {(row.user_id, row.date, row.shift_code_id) for row in rows}


def first_schedule_day_after(db: Session, day: date) -> date | None:
    """The first scheduled day after `day`, whoever it belongs to."""
    return db.execute(select(func.min(Schedule.date)).where(Schedule.date > day)).scalar()
