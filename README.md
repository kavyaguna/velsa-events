# Velsa Events

The site runs as a Flask application. Customer, vendor, and admin pages are protected by server-side role checks. Passwords are stored as Werkzeug hashes, vendor accounts begin pending, and there is no public admin registration route.

## Run locally

Open PowerShell in this project folder and run:

```powershell
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `.env` and replace `SECRET_KEY` with a private random value. To generate one:

```powershell
python -c "import secrets; print(secrets.token_hex(32))"
```

Set `SECRET_KEY` in `.env` to the generated value. SQLite is used locally unless `DATABASE_URL` is configured.

Initialize the database and create the private admin account:

```powershell
python -m flask --app app init-db
python -m flask --app app create-admin
```

The admin command prompts for the admin's name, email, and password. It does not create an account from the public website.

Start the site:

```powershell
python app.py
```

Open <http://127.0.0.1:5000>. Keep the terminal open while using the site; press **Ctrl+C** there to stop the server.

## MySQL

Create a MySQL database and user, then set `DATABASE_URL` in `.env`:

```text
mysql+pymysql://velsa_user:your-password@127.0.0.1/velsa_events?charset=utf8mb4
```

Use a private `SECRET_KEY`, set `APP_ENV=production`, and enable secure session cookies with `COOKIE_SECURE=1` when deploying behind HTTPS. Do not commit `.env` or database credentials.

## Role flows

- Customer registration activates a customer account; the customer dashboard supports profile updates, wishlists, service booking requests, and booking status.
- Vendor registration creates a pending account. An admin must approve it before vendor sign-in is allowed. Vendors can submit services and images for review and update bookings assigned to their services.
- Admin sign-in is at `/admin/login`. Admin accounts are created only with the private `create-admin` command. The admin dashboard manages customer access, vendor and service approvals, packages, bookings, and enquiries.

The first database schema is created with `init-db`. Back up the database and uploaded files when deploying.
