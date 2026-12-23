"""Seed DEVELOPMENT operational data (never source data).

Creates local-only demo accounts and demo department slots for a few real imported
hospitals. Every slot is flagged is_demo=True and labelled in the UI as development
data that is NOT published by the hospital. No doctor records are created: real
clinicians must be added by authorised staff.

Usage (from backend/, after migrate + import):
    python -m app.scripts.seed_demo            # idempotent
    python -m app.scripts.seed_demo --reset    # remove demo slots/appointments/queues first
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, time, timedelta

from sqlalchemy import delete, select

from app.core import clock
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.core.security import hash_password
from app.db.session import session_factory
from app.models import (
    Appointment,
    AppointmentSlot,
    Hospital,
    HospitalSpecialty,
    PatientProfile,
    QueueDay,
    QueueToken,
    Specialty,
    StaffHospitalAssignment,
    User,
    UserRole,
)
from app.services.slot_service import bulk_create_slots

DEMO_NOTE = "DEMO: development availability, not published by the hospital"

# Local-only credentials, documented in README ("Development Demo Accounts").
DEMO_USERS = [
    {"email": "admin.demo@example.com", "password": "demo-admin-pass", "name": "Demo Administrator", "role": UserRole.ADMIN,
     "hospitals": []},
    {"email": "staff.demo@example.com", "password": "demo-staff-pass", "name": "Demo Hospital Staff",
     "role": UserRole.HOSPITAL_STAFF, "hospitals": ["Park Hospital, Patiala", "Sodhi eye hospital"]},
    {"email": "staff2.demo@example.com", "password": "demo-staff-pass", "name": "Demo Staff (Rajindra)",
     "role": UserRole.HOSPITAL_STAFF, "hospitals": ["Rajindra Hospital, Patiala"]},
    {"email": "patient.demo@example.com", "password": "demo-patient-pass", "name": "Demo Patient", "role": UserRole.PATIENT,
     "hospitals": []},
    {"email": "patient2.demo@example.com", "password": "demo-patient-pass", "name": "Second Demo Patient",
     "role": UserRole.PATIENT, "hospitals": []},
]

# (hospital name, specialty slug, staff email, daily window)
DEMO_SLOTS = [
    ("Park Hospital, Patiala", "cardiology", "staff.demo@example.com", (time(10, 0), time(13, 0))),
    ("Park Hospital, Patiala", "orthopaedics", "staff.demo@example.com", (time(10, 0), time(13, 0))),
    ("Park Hospital, Patiala", "general-medicine", "staff.demo@example.com", (time(9, 0), time(12, 0))),
    ("Sodhi eye hospital", "ophthalmology", "staff.demo@example.com", (time(10, 0), time(12, 0))),
    ("Rajindra Hospital, Patiala", "general-medicine", "staff2.demo@example.com", (time(9, 0), time(11, 0))),
    ("Rajindra Hospital, Patiala", "paediatrics", "staff2.demo@example.com", (time(9, 0), time(11, 0))),
]
DAYS_AHEAD = 5
SLOT_MINUTES = 30
TODAY_SLOT_MINUTES = 15


def reset_demo(db) -> dict:
    demo_slot_ids = list(db.scalars(select(AppointmentSlot.id).where(AppointmentSlot.is_demo.is_(True))))
    appt_ids = list(db.scalars(select(Appointment.id).where(Appointment.slot_id.in_(demo_slot_ids)))) if demo_slot_ids else []
    tokens = db.execute(delete(QueueToken).where(QueueToken.appointment_id.in_(appt_ids))).rowcount if appt_ids else 0
    appts = db.execute(delete(Appointment).where(Appointment.id.in_(appt_ids))).rowcount if appt_ids else 0
    empty_queues = [q.id for q in db.scalars(select(QueueDay)) if not q.tokens]
    queues = db.execute(delete(QueueDay).where(QueueDay.id.in_(empty_queues))).rowcount if empty_queues else 0
    slots = db.execute(delete(AppointmentSlot).where(AppointmentSlot.id.in_(demo_slot_ids))).rowcount if demo_slot_ids else 0
    db.commit()
    return {"slots": slots, "appointments": appts, "tokens": tokens, "queues": queues}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--reset", action="store_true", help="Delete demo slots/appointments/tokens before seeding")
    args = parser.parse_args(argv)
    settings = get_settings()
    configure_logging("WARNING")
    if settings.environment == "production":
        print("Refusing to seed demo data in production.", file=sys.stderr)
        return 2

    with session_factory()() as db:
        if db.scalar(select(Hospital.id).limit(1)) is None:
            print("No hospitals found. Run `python -m app.scripts.import_hospitals` first.", file=sys.stderr)
            return 1
        if args.reset:
            print("Reset demo operational data:", reset_demo(db))

        hospitals = {h.name: h for h in db.scalars(select(Hospital))}
        users: dict[str, User] = {}
        for spec in DEMO_USERS:
            user = db.scalar(select(User).where(User.email == spec["email"]))
            if user is None:
                user = User(email=spec["email"], full_name=spec["name"], password_hash=hash_password(spec["password"]),
                            role=spec["role"], is_active=True)
                if spec["role"] == UserRole.PATIENT:
                    user.patient_profile = PatientProfile(phone=None)
                db.add(user)
                db.flush()
                print(f"created user   {spec['email']:28} ({spec['role'].value})")
            for name in spec["hospitals"]:
                hospital = hospitals.get(name)
                if hospital is None:
                    print(f"  ! hospital '{name}' not found; skipping assignment", file=sys.stderr)
                    continue
                exists = db.scalar(select(StaffHospitalAssignment.id).where(
                    StaffHospitalAssignment.user_id == user.id, StaffHospitalAssignment.hospital_id == hospital.id))
                if exists is None:
                    db.add(StaffHospitalAssignment(user_id=user.id, hospital_id=hospital.id))
            users[spec["email"]] = user
        db.commit()

        specialties = {s.slug: s for s in db.scalars(select(Specialty))}
        today = clock.local_today()
        now_local = clock.to_local(clock.now_utc())
        total_created = total_skipped = 0
        for hospital_name, slug, staff_email, (start_t, end_t) in DEMO_SLOTS:
            hospital = hospitals.get(hospital_name)
            specialty = specialties.get(slug)
            if hospital is None or specialty is None:
                print(f"  ! skipping {hospital_name} / {slug}: not found", file=sys.stderr)
                continue
            linked = db.scalar(select(HospitalSpecialty.id).where(HospitalSpecialty.hospital_id == hospital.id,
                                                                  HospitalSpecialty.specialty_id == specialty.id))
            if linked is None:
                print(f"  ! {hospital_name} does not list {specialty.name}; skipping", file=sys.stderr)
                continue
            staff = users[staff_email]
            for offset in range(0, DAYS_AHEAD + 1):
                day = today + timedelta(days=offset)
                window, minutes = (start_t, end_t), SLOT_MINUTES
                if offset == 0:
                    # Today: a short run of 15-minute slots starting at the next quarter hour at least 15 minutes
                    # from now (until 23:45), so same-day check-in can be demonstrated whenever the seed runs.
                    start_dt = (now_local + timedelta(minutes=29)).replace(second=0, microsecond=0)
                    start_dt -= timedelta(minutes=start_dt.minute % 15)
                    end_dt = min(start_dt + timedelta(hours=3), datetime.combine(day, time(23, 45), tzinfo=clock.local_tz()))
                    if start_dt.date() != day or end_dt - start_dt < timedelta(minutes=TODAY_SLOT_MINUTES):
                        continue
                    window, minutes = (start_dt.time(), end_dt.time()), TODAY_SLOT_MINUTES
                result = bulk_create_slots(db, staff, hospital_id=hospital.id, specialty_id=specialty.id, doctor_id=None,
                                           day=day, start_time=window[0], end_time=window[1],
                                           duration_minutes=minutes, is_demo=True, note=DEMO_NOTE)
                total_created += len(result["created"])
                total_skipped += len(result["skipped"])
            print(f"demo slots     {hospital_name} / {specialty.name}")
        print(f"\nDemo slots created: {total_created}; skipped (already present or in the past): {total_skipped}")
        print("No doctor records were created (doctors must be added by authorised staff).")
        print("\nDevelopment demo accounts (local only):")
        for spec in DEMO_USERS:
            print(f"  {spec['role'].value:15} {spec['email']:28} password: {spec['password']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
