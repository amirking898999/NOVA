# NOVA®: a 3D business website with a real admin panel

A reusable website system for agencies, consultants, architects, studios and other service businesses.
The public site has a procedural 3D hero, services, portfolio, process, trust sections, FAQ and a contact form
that stores leads in a database. A secure admin panel edits everything.

**NOVA® is a fictional demonstration studio.** The seeded projects are labelled *concept projects*, there are no
testimonials, client logos or statistics, and trust sections stay hidden until you add real content.

## What is verified, and what is not

| Area | Status |
|---|---|
| Backend, auth, CSRF, admin CRUD, uploads, leads, SEO output, security headers | Automated tests (`pytest`, 115 tests) |
| Migrations apply and create every table | Automated test |
| Navigation, project filter, form error handling, no-WebGL fallback | Node/jsdom smoke test (`tests/frontend`) |
| Real WebGL rendering, visual design, mobile layout, Lighthouse scores | **Not verified.** Needs a real browser: follow `docs/QA_CHECKLIST.md` |
| Windows `.bat` scripts | **Not executed on Windows.** The equivalent Python and Flask commands were run on Linux |

## Quick start on Windows

Requirements: Python 3.10 or newer ([python.org](https://www.python.org/downloads/), tick "Add python.exe to PATH").
Open Command Prompt in the project folder and run:

```bat
setup.bat
create-admin.bat
seed-demo.bat
run.bat
```

- `setup.bat` creates `.venv`, installs dependencies, writes `.env` with a new random `SECRET_KEY`, and creates the database.
- `create-admin.bat` asks for your email and a password (at least 12 characters). There is no default password.
- `seed-demo.bat` is optional and adds labelled demonstration content.
- `run.bat` starts the site at <http://127.0.0.1:5000>. The admin is at <http://127.0.0.1:5000/admin/login>.
- `test.bat` runs the automated tests.

### The same steps by hand (any OS)

```bat
py -3 -m venv .venv
.venv\Scripts\activate
pip install -r requirements-dev.txt
copy .env.example .env
python scripts\make_env.py
set FLASK_APP=wsgi.py
flask db upgrade
flask create-admin
flask seed-demo
flask run --debug
```

On macOS or Linux use `python3 -m venv .venv`, `source .venv/bin/activate`, `cp` and `export FLASK_APP=wsgi.py`.

## Admin panel

Sign in at `/admin/login`.

- **Dashboard**: lead counts and a launch checklist (contact email, site URL, SEO description, published content).
- **Leads**: search, filter by status, read, archive, delete, export CSV.
- **Services, Projects, FAQ, Testimonials**: create, edit, delete, publish or move to draft, search, filter, pagination.
  Draft items never appear publicly. Projects support cover images with validation and a concept-project flag.
- **Settings**: business info, hero text and button labels, accent colour, contact email and messaging link, social links,
  founder, credentials and expectations, budget ranges, SEO title and description, site URL, analytics, lead retention.
- **Account**: change password.

### Admin setup

The first admin is created with `flask create-admin` (prompts for email and password).
For non-interactive deployments set `NOVA_ADMIN_EMAIL` and `NOVA_ADMIN_PASSWORD` in the environment and run the same command,
then remove the password from the environment. Forgotten password: `flask reset-password`.

## Customising for a client

1. Run `flask db upgrade` and `flask create-admin`. Skip `seed-demo` for a real client.
2. In **Settings**: business name, hero text, contact email, site URL, SEO description, accent colour, social links.
3. Add real services and projects. Untick "concept project" only for real, permitted client work.
4. Add testimonials and credentials only when real and supplied. Empty sections stay hidden.
5. Turn off the demonstration notice (Settings, Business) when sample content is gone.
6. Review `app/templates/public/privacy.html` with the client. It is a sensible default, not legal advice.

Colours and type live in `:root` at the top of `app/static/css/site.css`. The accent colour is also a setting.
The 3D sculpture is in `app/static/js/hero3d.js` (about 150 lines).

## Configuration (`.env`)

| Variable | Purpose |
|---|---|
| `NOVA_ENV` | `development`, `production` or `testing` |
| `SECRET_KEY` | Required in production. The app refuses to start without it |
| `DATABASE_URL` | Empty uses SQLite. Example: `postgresql://user:pass@host:5432/nova` |
| `UPLOAD_DIR` | Where uploaded images live (default `instance/uploads`) |
| `TRUSTED_PROXY_COUNT` | Number of reverse proxies in front of the app (for client IP and HTTPS detection) |
| `SESSION_COOKIE_SECURE` | `true` in production (default). Set `false` only for plain-http local testing |
| `RATELIMIT_STORAGE_URI` | `memory://` or Redis (`redis://host:6379`) when running several workers |
| `MAIL_*`, `LEAD_NOTIFY_EMAIL` | Optional email notification for new leads. Off unless both server and recipient are set |

`.env.example` contains placeholders only. `.env` is git-ignored.

## Security summary

- Passwords hashed with Werkzeug (scrypt); minimum 12 characters; no default account; generic login errors; login rate limit.
- CSRF protection on every POST (Flask-WTF), including login, logout, deletes and the public form.
- Server-side validation for every field. Links must be `http` or `https`. Colours and domains are pattern-checked.
- All admin routes sit behind one login guard. Sessions are `HttpOnly`, `SameSite=Lax`, `Secure` in production, 8 hours.
- Uploads: extension allow-list, real image decode, pixel limit, size limit, metadata removed by re-encoding to WebP,
  random file names, served only through a strict file-name pattern.
- Content-Security-Policy with per-request nonces (no `unsafe-inline`, no `unsafe-eval`), plus frame, referrer,
  content-type and permissions headers; HSTS in production over HTTPS.
- Contact form: honeypot field, signed minimum-time check, rate limit (5 per minute per IP), consent checkbox.
- Logs never contain form contents or credentials. Production error pages do not show tracebacks.
- CSV export neutralises spreadsheet formulas. Database access goes through the ORM.

## Privacy and retention

Leads store name, email, company, project type, budget, message and consent. No IP addresses are stored.
Default retention is 365 days (Settings, Privacy). Deletion is automatic only if you schedule it:

```bat
flask purge-leads --dry-run
flask purge-leads
```

Schedule `flask purge-leads` daily with Windows Task Scheduler or cron. Individual leads can be deleted in the admin panel.
Analytics is off until you enter a Plausible domain; the privacy page updates itself accordingly.

## Tests

```bat
test.bat
```

Covers public pages, draft visibility, contact validation, lead storage, honeypot, rate limits, CSRF, authentication,
unauthorised access, open-redirect protection, admin CRUD, uploads, settings, CSV export, XSS and injection checks,
security headers, production configuration, migrations and persistence.
Manual checks for desktop, mobile, keyboard, 3D fallback and forms: `docs/QA_CHECKLIST.md`.

## Project structure

```
nova/
├── app/
│   ├── __init__.py          app factory, security headers, error handlers
│   ├── config.py            settings from environment
│   ├── extensions.py        db, migrate, csrf, login, limiter, compression
│   ├── models.py            User, SiteSetting, Service, Project, FAQItem, Testimonial, Lead
│   ├── forms.py             all forms and validators
│   ├── cli.py               create-admin, reset-password, seed-demo, purge-leads
│   ├── seed.py              labelled demo content
│   ├── blueprints/          public.py, auth.py, admin.py
│   ├── services/            settings.py, uploads.py, seo.py, notify.py
│   ├── templates/           base.html, public/, partials/, admin/
│   └── static/              css/, js/, fonts/, img/, vendor/three/
├── migrations/              Alembic migration for the schema
├── tests/                   pytest suite and frontend/ smoke test
├── docs/QA_CHECKLIST.md
├── scripts/make_env.py
├── setup.bat  run.bat  create-admin.bat  seed-demo.bat  test.bat  run-production.bat
├── requirements.txt  requirements-dev.txt  requirements-prod.txt
├── .env.example  .gitignore  Procfile  wsgi.py
```

Three.js r170 (MIT) and the Instrument Serif and Inter fonts (SIL OFL) are vendored in `app/static`, so the site makes no
third-party requests. There is no build step and no Node dependency.

## Deployment

1. Provision PostgreSQL and set `DATABASE_URL`. Generate `SECRET_KEY`. Set `NOVA_ENV=production`.
2. `pip install -r requirements-prod.txt`, then `flask db upgrade`, then `flask create-admin`.
3. Run behind HTTPS with a reverse proxy (nginx, Caddy or your platform's router) and set `TRUSTED_PROXY_COUNT=1`.
   - Linux: `gunicorn wsgi:app --workers 3 --bind 127.0.0.1:8000`
   - Windows: `run-production.bat` (waitress on 127.0.0.1:8000)
   - Platforms such as Render or Railway: the `Procfile` runs migrations and gunicorn.
4. Persist `UPLOAD_DIR` (a mounted volume). Container filesystems are usually wiped on deploy.
5. With more than one worker, set `RATELIMIT_STORAGE_URI` to Redis so rate limits are shared.
6. Back up the database and the upload folder. Schedule `flask purge-leads`.
7. In Settings set the public site URL, then submit `/sitemap.xml` to search engines.

## Known limitations

- Real-browser rendering of the 3D scene, layout and Lighthouse scores were not measured; see the QA checklist.
- Windows batch scripts were not run on Windows in the build environment.
- Email notification is optional and sends from a background thread without retries; leads are always stored first.
- Single admin role. Multi-user permissions are not implemented.
- The privacy notice is a template, not legal advice.
- Uploaded images are stored on local disk, not in object storage.
