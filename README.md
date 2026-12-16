# West Bridge Hospital website — Flask prototype

This version keeps the supplied West Bridge Hospital design and adds server-side appointment requests, contact enquiries, an administrator dashboard and a scripted Bridget FAQ assistant.

## Run locally on Windows

1. Extract this ZIP into a folder such as `C:\Users\DELL\Documents\west_bridge_hospital`.
2. Open that folder in VS Code.
3. Open Terminal → New Terminal and run:

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
py -m pip install -r requirements.txt
$env:SECRET_KEY = "replace-this-with-a-long-random-secret"
$env:ADMIN_USERNAME = "admin"
$env:ADMIN_PASSWORD = "replace-this-with-a-strong-unique-password"
py app.py
```

4. Open `http://127.0.0.1:5000`.
5. Administrator page: `http://127.0.0.1:5000/admin/login`.

Keep your administrator password private. The example values above are placeholders; choose your own strong password. The local database file `west_bridge.db` is created automatically.

## Deploying on Render

The existing Render project is a **Static Site**. This Flask version needs a **Web Service**, not a Static Site.

1. Upload the contents of this ZIP to a new GitHub repository (or replace the files in your existing repository after keeping a backup).
2. In Render, create **New → Web Service** and connect that repository.
3. Set **Build Command** to `pip install -r requirements.txt`.
4. Set **Start Command** to `gunicorn app:app`.
5. Add environment variables:
   - `SECRET_KEY` = a long random secret (at least 32 random characters)
   - `ADMIN_USERNAME` = your chosen administrator username
   - `ADMIN_PASSWORD` = a strong, unique password
   - `COOKIE_SECURE` = `1`
6. Deploy, then visit `/admin/login` on the new Web Service URL.

Do not delete the existing Static Site until the new Web Service has been tested. You may keep both running temporarily. The free Render filesystem is not durable: SQLite data may be lost on restart, redeploy or instance replacement. A persistent database is needed before relying on this dashboard for business records.

## Features

- Original one-page responsive design retained.
- Opening hours displayed as 24 hours Monday–Saturday; closed Sunday.
- Appointment request form saves non-urgent enquiries in SQLite. Sunday preferred dates are rejected. A request is not a confirmed booking.
- Contact form saves general enquiries in SQLite.
- Admin login and dashboard to review requests and update statuses.
- Bridget answers general website FAQs through a server endpoint; she is not a clinician, human support agent or emergency service.
- CSRF protection on form submissions and basic session-cookie protections.

## Important safety, privacy and deployment limits

This is a demonstration/prototype, not a production hospital information system. Do not use it to collect or store real patient records, symptoms, medical histories, diagnoses, test results, prescriptions, payment-card details or other sensitive health information. Forms explicitly request minimal contact information only.

The SQLite database is local and may be ephemeral on free hosting. Do not rely on it for durable records. Before any real-world use, arrange appropriate persistent hosting/database, access controls, backups, monitoring, security testing, retention rules, incident response and UK GDPR/Data Protection Act 2018 review. Have a qualified UK healthcare compliance adviser review the service before collecting any personal data.

The hospital's actual existence, CQC registration, address, services, clinician identities/qualifications/registrations, insurance arrangements, prices and operational readiness have not been verified. Verify all details and required CQC registration before representing the site as an operating hospital. The stated opening hours are included as supplied, but individual service availability still needs confirmation. This website is not an emergency service; emergency wording directs users to 999/A&E.

The patient portal is not implemented. Do not add patient login or clinical records to this prototype.
