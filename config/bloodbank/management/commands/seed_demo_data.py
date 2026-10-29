"""Create fictional BBMS demo accounts and sample records for local presentation.

Safety: this command only runs against this project's local SQLite db.sqlite3.
It refuses to run against PostgreSQL or another database to protect real data.
"""
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.utils import timezone

from bloodbank.models import (
    AuditEvent,
    ColdStorage,
    ComponentSeparation,
    Dispatch,
    DonorScreening,
    HospitalRequest,
    UserProfile,
)


class Command(BaseCommand):
    help = "Seed fictional staff, hospital, and donor demo accounts plus sample BBMS records."

    def handle(self, *args, **options):
        expected_db = (Path(settings.BASE_DIR) / "db.sqlite3").resolve()
        if connection.vendor != "sqlite" or Path(connection.settings_dict["NAME"]).resolve() != expected_db:
            raise CommandError(
                "Safety stop: demo data can only be added to this project's local SQLite db.sqlite3. "
                "No records were changed."
            )

        User = get_user_model()
        today = timezone.localdate()
        with transaction.atomic():
            staff = self.demo_user(User, "staff_demo", "BBMSStaff@2026", "Demo", "Staff", "staff.demo@example.com", True)
            hospital = self.demo_user(User, "hospital_demo", "BBMSHospital@2026", "Demo", "Hospital", "hospital.demo@example.com", False)
            donor = self.demo_user(User, "donor_demo", "BBMSDonor@2026", "Demo", "Donor", "donor.demo@example.com", False)

            UserProfile.objects.update_or_create(
                user=staff,
                defaults={"role": "staff", "organization_name": "Demo Blood Bank", "phone": "9000000001", "approved": True},
            )
            UserProfile.objects.update_or_create(
                user=hospital,
                defaults={"role": "hospital", "organization_name": "Sunrise Demo Hospital", "phone": "9000000002", "approved": True},
            )
            UserProfile.objects.update_or_create(
                user=donor,
                defaults={"role": "donor", "organization_name": "", "phone": "9000000003", "approved": True},
            )

            donor_rows = [
                (donor, "Demo Donor", 24, "9000000003", "O+", "Eligible"),
                (None, "Aarav Sample", 29, "9000000011", "A+", "Eligible"),
                (None, "Mira Sample", 32, "9000000012", "B+", "Pending"),
                (None, "Rohan Sample", 26, "9000000013", "O-", "Eligible"),
                (None, "Anaya Sample", 35, "9000000014", "AB+", "Ineligible"),
                (None, "Kabir Sample", 22, "9000000015", "A-", "Pending"),
            ]
            donor_objects = {}
            for user, name, age, phone, group, status in donor_rows:
                obj, _ = DonorScreening.objects.update_or_create(
                    phone=phone,
                    defaults={
                        "user": user,
                        "full_name": name,
                        "age": age,
                        "blood_group": group,
                        "screening_date": today - timedelta(days=2),
                        "screening_status": status,
                    },
                )
                donor_objects[phone] = obj

            component_specs = [
                ("DEMO-RBC-001", "RBC", 8, "9000000003"),
                ("DEMO-PLS-002", "Plasma", 6, "9000000011"),
                ("DEMO-PLT-003", "Platelets", 5, "9000000012"),
                ("DEMO-RBC-004", "RBC", 7, "9000000013"),
                ("DEMO-PLS-005", "Plasma", 4, "9000000015"),
            ]
            components = {}
            for batch, component_type, units, phone in component_specs:
                obj, _ = ComponentSeparation.objects.update_or_create(
                    batch_number=batch,
                    defaults={
                        "donor": donor_objects[phone],
                        "component_type": component_type,
                        "quantity_units": units,
                        "separation_date": today - timedelta(days=1),
                    },
                )
                components[batch] = obj

            storage_specs = [
                ("DEMO-FRIDGE-A1", "DEMO-RBC-001", today + timedelta(days=18), 8, "Available"),
                ("DEMO-FRIDGE-A2", "DEMO-PLS-002", today + timedelta(days=120), 6, "Available"),
                ("DEMO-FRIDGE-B1", "DEMO-PLT-003", today + timedelta(days=3), 5, "Available"),
                ("DEMO-FRIDGE-B2", "DEMO-RBC-004", today - timedelta(days=1), 7, "Expired"),
                ("DEMO-FRIDGE-C1", "DEMO-PLS-005", today + timedelta(days=90), 4, "Reserved"),
            ]
            storage_rows = {}
            for location, batch, expiry, units, status in storage_specs:
                obj, _ = ColdStorage.objects.update_or_create(
                    storage_location=location,
                    defaults={"component": components[batch], "expiry_date": expiry, "available_units": units, "status": status},
                )
                storage_rows[location] = obj

            dispatch_specs = [
                ("Sunrise Demo Hospital", "DEMO-FRIDGE-A1", 2, "Dispatched", "Demo Staff"),
                ("City Care Demo Clinic", "DEMO-FRIDGE-A2", 1, "Approved", "Demo Staff"),
                ("Sunrise Demo Hospital", "DEMO-FRIDGE-B1", 1, "Pending", "Demo Staff"),
            ]
            for index, (recipient, location, units, status, authorized) in enumerate(dispatch_specs, start=1):
                dispatch_date = today - timedelta(days=index)
                Dispatch.objects.update_or_create(
                    recipient_hospital=recipient,
                    storage=storage_rows[location],
                    dispatch_date=dispatch_date,
                    defaults={
                        "authorized_by": authorized,
                        "quantity_units": units,
                        "status": status,
                    },
                )

            request_specs = [
                ("DEMO-REQ-001", "O+", "RBC", 2, today + timedelta(days=2), "Urgent", "Pending", ""),
                ("DEMO-REQ-002", "A+", "Plasma", 1, today + timedelta(days=5), "Routine", "Approved", "Demo request approved for presentation."),
                ("DEMO-REQ-003", "B+", "Platelets", 3, today + timedelta(days=1), "Urgent", "Pending", ""),
            ]
            for key, group, component_type, units, needed_by, urgency, status, note in request_specs:
                HospitalRequest.objects.update_or_create(
                    hospital_user=hospital,
                    hospital_name="Sunrise Demo Hospital",
                    blood_group=group,
                    component_type=component_type,
                    needed_by=needed_by,
                    defaults={
                        "hospital_name": "Sunrise Demo Hospital",
                        "blood_group": group,
                        "component_type": component_type,
                        "quantity_units": units,
                        "needed_by": needed_by,
                        "urgency": urgency,
                        "status": status,
                        "reviewed_by": staff if status == "Approved" else None,
                        "review_note": note,
                    },
                )

            audit_specs = [
                (staff, "CREATE", "DonorScreening", "DEMO", "Demo donor records prepared"),
                (staff, "CREATE", "ColdStorage", "DEMO", "Demo cold-storage records prepared"),
                (hospital, "CREATE", "HospitalRequest", "DEMO", "Demo hospital request submitted"),
            ]
            for actor, action, model_name, object_id, description in audit_specs:
                AuditEvent.objects.get_or_create(
                    actor=actor,
                    action=action,
                    model_name=model_name,
                    object_id=object_id,
                    description=description,
                )

        self.stdout.write(self.style.SUCCESS("Fictional BBMS demo data is ready."))
        self.stdout.write("Demo accounts (username / password):")
        self.stdout.write("  Staff:    staff_demo / BBMSStaff@2026")
        self.stdout.write("  Hospital: hospital_demo / BBMSHospital@2026")
        self.stdout.write("  Donor:    donor_demo / BBMSDonor@2026")
        self.stdout.write("These accounts and records are for local presentation only; do not use these passwords in production.")

    @staticmethod
    def demo_user(User, username, password, first_name, last_name, email, is_staff):
        user, created = User.objects.get_or_create(username=username)
        user.first_name = first_name
        user.last_name = last_name
        user.email = email
        user.is_active = True
        user.is_staff = is_staff
        user.is_superuser = False
        user.set_password(password)
        user.save()
        return user
