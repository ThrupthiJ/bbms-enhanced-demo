# BBMS Enhanced Upgrade

This upgrade extends the existing Django Blood Bank Management System. It keeps the original app and database tables and adds the following:
- Edit and delete actions for all four existing modules.
- Staff-only access to donor/component/storage/dispatch records.
- Search in the four record lists.
- Inventory expiry watch and available-unit dashboard indicator.
- Dispatch stock adjustment when a dispatch is marked `Dispatched`; stock is restored if that dispatch is edited away from `Dispatched` or deleted.
- Hospital and public donor account registration, hospital requests, and staff request review.
- Audit log for important actions.
- CSV inventory export (staff only).
- QR SVG label for a storage record (staff only).
- Email alerts for new hospital requests and status changes, plus a management command for expiry notifications.
- Django password-reset pages and configurable email settings.
- Reports page and a simple historical dispatch average indicator (not a validated predictive model).

## Local Windows setup

1. Back up your current project folder and `db.sqlite3`.
2. Extract this ZIP. The Django project root is the `config` folder containing `manage.py`.
3. Open VS Code terminal in that folder.
4. Activate your existing virtual environment, or create one:
   `python -m venv .venv`
   `.venv\Scripts\activate`
5. Install packages:
   `pip install -r requirements.txt`
6. Apply the added database migration:
   `python manage.py migrate`
7. Run checks and tests:
   `python manage.py check`
   `python manage.py test bloodbank`
8. Create an admin account if needed:
   `python manage.py createsuperuser`
9. Start locally:
   `python manage.py runserver`

## First-time permissions

- Use a Django superuser or a user with `is_staff=True` to manage the four operational modules.
- Public registrations are for donor or hospital accounts. Hospital users are not approved automatically.
- To approve a hospital, sign in to `/admin/`, open **User profiles**, and set `approved` to true after verifying the organization.
- Use `/portal/` for the signed-in user portal.
- `/portal/requests/` and `/audit/` are staff-only.

## Inventory expiry notifications\n\nRun `python manage.py notify_expiring_stock` to email staff about available stock expiring in the next seven days. Configure the SMTP environment variables below first. For automatic delivery, schedule this command with a Render Cron Job or another trusted scheduler.\n\n## Password-reset email

In local development, the default email backend writes reset emails to the terminal. On Render, configure a real SMTP provider using environment variables:
- `DJANGO_EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend`
- `EMAIL_HOST`
- `EMAIL_PORT=587`
- `EMAIL_HOST_USER`
- `EMAIL_HOST_PASSWORD`
- `EMAIL_USE_TLS=True`
- `DEFAULT_FROM_EMAIL`

Never put email credentials, Django secrets, or database URLs into source code or GitHub.

## Render environment

Keep the existing `DATABASE_URL` unchanged if it already points to the production PostgreSQL database. Confirm these exact variables:
- `DJANGO_SECRET_KEY`: a long random secret
- `DJANGO_DEBUG=False`
- `DJANGO_ALLOWED_HOSTS=blood-bank-management-system-2gj1.onrender.com`
- `DJANGO_CSRF_TRUSTED_ORIGINS=https://blood-bank-management-system-2gj1.onrender.com`

If your Render hostname differs, use the exact hostname from the live service. After pushing code, watch the Render build logs and confirm migration succeeds.

## Important limitations and operational safety

- QR labels contain only an internal storage ID and batch number; do not encode donor personal or medical details.
- The current forecast number is a basic historical average from dispatch records, not a validated prediction. A proper model needs sufficient historical data and evaluation.
- Hospital request approval does not automatically reserve stock or create a dispatch. Staff must verify compatibility, eligibility, stock status, expiry, and all applicable procedures before dispatch.
- The legacy model tracks storage records and units, not a fully validated unit-level blood product traceability standard. Treat this as an educational project until reviewed by qualified blood-bank professionals.
- Before deployment, run checks and tests, back up production data, and confirm the migration on a staging/test database when possible.

## Ready-made presentation data (local only)

After running migrations, you can create the sample records and three demo accounts automatically—no registration form or manual data entry is required:

```powershell
python manage.py seed_demo_data
```

Demo login details:

| Role | Username | Password |
|---|---|---|
| Blood Bank Staff | `staff_demo` | `BBMSStaff@2026` |
| Hospital User | `hospital_demo` | `BBMSHospital@2026` |
| Public Donor | `donor_demo` | `BBMSDonor@2026` |

Open `http://127.0.0.1:8000/accounts/login/` and sign in with each account to demonstrate its role. The hospital demo account is pre-approved for the presentation. All sample names, phone numbers, hospitals, requests, and records are fictional. The seed command is intentionally restricted to this project's local SQLite `db.sqlite3`; it refuses to run against PostgreSQL or another database. These simple passwords are for local classroom demonstration only and must never be used in production.
