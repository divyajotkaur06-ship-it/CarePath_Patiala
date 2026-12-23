"""Staff dashboard: operational figures derived only from application records."""

from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core import clock
from app.models import AppointmentSlot, AppointmentStatus, Doctor, SlotStatus, Specialty, User
from app.services.access import ensure_hospital_access
from app.services.queue_service import list_queues, staff_appointments


def dashboard(db: Session, user: User, hospital_id: int, day: date | None = None) -> dict:
    hospital = ensure_hospital_access(db, user, hospital_id)
    day = day or clock.local_today()
    appts = staff_appointments(db, user, hospital_id, day)
    by_status = {s.value: 0 for s in AppointmentStatus}
    for a in appts:
        by_status[a.status.value] += 1

    week_start, _ = clock.local_day_bounds_utc(day)
    week_end = week_start + timedelta(days=7)
    upcoming = db.execute(
        select(Specialty.id, Specialty.name, AppointmentSlot.status, func.count(AppointmentSlot.id))
        .join(Specialty, Specialty.id == AppointmentSlot.specialty_id)
        .where(AppointmentSlot.hospital_id == hospital_id, AppointmentSlot.start_at >= max(week_start, clock.now_utc()),
               AppointmentSlot.start_at < week_end, AppointmentSlot.status != SlotStatus.CANCELLED)
        .group_by(Specialty.id, Specialty.name, AppointmentSlot.status)
    ).all()
    schedule: dict[int, dict] = {}
    for spec_id, name, status, count in upcoming:
        row = schedule.setdefault(spec_id, {"specialty_id": spec_id, "specialty_name": name,
                                            "AVAILABLE": 0, "BOOKED": 0, "BLOCKED": 0})
        row[status.value] = count

    queues = list_queues(db, user, hospital_id, day)
    return {
        "hospital": {"id": hospital.id, "name": hospital.name, "address": hospital.address,
                     "telephone": hospital.telephone},
        "date": day,
        "is_today": day == clock.local_today(),
        "appointments_by_status": by_status,
        "appointments_total": len(appts),
        "checked_in_total": by_status["CHECKED_IN"] + by_status["IN_CONSULTATION"] + by_status["COMPLETED"],
        "waiting_now": sum(q["counts"]["WAITING"] for q in queues),
        "queues": [
            {"id": q["id"], "specialty": q["specialty"], "doctor": q["doctor"], "now_serving": q["now_serving"],
             "waiting": q["counts"]["WAITING"], "completed": q["counts"]["COMPLETED"],
             "next_token": next((t["token_number"] for t in q["tokens"] if t["status"] == "WAITING"), None)}
            for q in queues
        ],
        "next_7_days_schedule": sorted(schedule.values(), key=lambda r: r["specialty_name"]),
        "active_doctors": db.scalar(select(func.count()).select_from(Doctor).where(
            Doctor.hospital_id == hospital_id, Doctor.is_active.is_(True))) or 0,
    }
