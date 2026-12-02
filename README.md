# attendance-system

## Smart Attendance Management System

A Flask-based attendance management platform for an engineering college. It
includes an administrative dashboard and a staff account request and approval
workflow, built on Flask, SQLAlchemy, Flask-Migrate, Flask-Login, and CSRF
protection.

## Technology stack

- Python 3.11
- Flask with server-rendered Jinja templates
- SQLAlchemy and Flask-Migrate
- Flask-Login for session-based authentication support
- Flask-WTF for CSRF protection
- SQLite by default, with PostgreSQL supported through `DATABASE_URL`
- HTML, CSS, and JavaScript for the frontend; Chart.js can be added with the
  analytics stage

## Project structure

```text
.
├── admin/                 # College administration package
├── attendance/            # Shared attendance workflows
├── auth/                  # Authentication package
├── faculty/               # Faculty package
├── instance/              # Local database and instance-only files (not tracked)
├── migrations/            # Versioned database schema revisions
├── models/                # User, staff request, and student models
├── static/
│   ├── css/
│   ├── images/
│   └── js/
├── student/               # Student package
├── templates/             # Jinja templates
├── tests/                 # Automated tests
├── app.py                 # Flask application factory and development entrypoint
├── config.py              # Environment-based application configuration
├── extensions.py          # Shared Flask extensions
└── requirements.txt       # Python dependencies
```

## Environment setup (Windows PowerShell)

From the project directory, create and activate a virtual environment if you
do not already have one:

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

Install the project dependencies:

```powershell
python -m pip install -r requirements.txt
```

Set a session secret for the current PowerShell session before enabling
sessions or CSRF-protected forms:

```powershell
$env:SECRET_KEY = (python -c "import secrets; print(secrets.token_hex(32))")
```

Do not commit secrets. Set `SECRET_KEY` through the deployment platform's
environment configuration in production. Without it, the application logs a
warning but can still serve the current public homepage.

The database defaults to `instance/attendance.db`. To use PostgreSQL, set
`DATABASE_URL` to a PostgreSQL connection URL; the application uses the
installed Psycopg 3 driver:

```powershell
$env:DATABASE_URL = "postgresql://USER:PASSWORD@HOST:5432/DATABASE"
```

Use the real database credentials only in your local environment or secret
manager, not in source files. Set `SESSION_COOKIE_SECURE=1` when serving the
application over HTTPS. `FLASK_DEBUG=1` enables Flask debug mode for local
development only.

## Run the application

With the virtual environment activated:

```powershell
python app.py
```

Alternatively, run through the Flask CLI:

```powershell
flask --app app run
```

Open `http://127.0.0.1:5000/` for the welcome page,
`http://127.0.0.1:5000/admin` for the dashboard preview, or
`http://127.0.0.1:5000/auth/request-access` to request staff access. Dashboard
attendance summaries remain empty until attendance and community data sources
are implemented.

## Student management access control

The `/admin/students` route and its URL subtree are guarded server-side. Only
authenticated accounts with the persisted role `super_admin`, `college_admin`,
`hod`, `faculty`, or `college_staff` are authorized. Student and anonymous
requests are denied. Authorized staff can add, list, search, edit, and delete
student records. USNs are normalized to uppercase and protected by a
case-insensitive database uniqueness constraint. Student create, edit, delete,
and sign-out forms use CSRF protection.

Staff applicants choose only Faculty, HOD, or College Staff. Requests are
created as pending, with an inactive account and a Werkzeug password hash.
Only a Super Admin or College Admin can review, approve, or reject a request.
Approval activates the account and assigns its requested role; rejection keeps
it inactive. The reviewer's user ID and decision time are stored. No public
registration route exists for administrator roles. Admins should independently
verify an applicant's college affiliation before approval.

## Database migration and first administrator

The initial migration creates the `users` and `staff_requests` tables; the
following migration adds the `students` table without removing existing data.
After setting `SECRET_KEY` and configuring `DATABASE_URL` if needed, apply
pending migrations:

```powershell
flask --app app db upgrade
```

Create the first Super Admin from a trusted local or deployment shell. This
one-time command prompts interactively for account details and a hidden,
confirmed password; it does not accept credentials as command-line arguments
and refuses to run again when a Super Admin already exists:

```powershell
flask --app app bootstrap-super-admin
```

There is deliberately no public administrator registration endpoint. Never
commit the session secret, real credentials, or database secrets.

## Test the staff approval workflow

1. Run the migrations and bootstrap the first Super Admin as described above.
2. Start the server with `python app.py`.
3. Open `http://127.0.0.1:5000/auth/request-access` and submit a Faculty, HOD,
   or College Staff request.
4. Confirm the new account cannot sign in while pending.
5. Sign in as the bootstrapped administrator at
   `http://127.0.0.1:5000/auth/login`, then open
   `http://127.0.0.1:5000/admin/staff-requests`.
6. Approve or reject the request. Approved accounts can sign in; rejected
   accounts cannot. Only Super Admin and College Admin roles can review.
7. Run the automated workflow and access-control tests:

   ```powershell
   python -m unittest discover -s tests -v
   ```

The current Student Management page is available at
`http://127.0.0.1:5000/admin/students` after an authorized user signs in.

Run the automated application and access-control tests with:

```powershell
python -m unittest discover -s tests -v
```
