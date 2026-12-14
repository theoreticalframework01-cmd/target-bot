# Target International School Recruitment Bot

Recruitment platform with a Django backend and Telegram bot for Target
International School.

## Requirements

- macOS with Python 3.10 or later
- PostgreSQL available for local development
- A Telegram bot token from BotFather

## macOS setup

From the project root:

```bash
python3 --version
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install "Django>=5.2,<6.0" "aiogram>=3.0,<4.0" "python-dotenv>=1.0,<2.0" "psycopg[binary]>=3.2,<4.0"
cp .env.example .env
```

Edit `.env` with your local PostgreSQL settings and Telegram bot token. Replace
`DJANGO_SECRET_KEY` with a generated secret; for example:

```bash
python -c 'import secrets; print(secrets.token_urlsafe(50))'
```

Copy the printed value into `.env`. Keep `.env` private and never commit it;
`.gitignore` excludes it. Restrict its permissions with `chmod 600 .env`.
`.env.example` contains placeholders only.

Both Django settings and the bot entry point load `.env` from the project root.
Variables already set in the process environment take precedence over values
from `.env`, including Telegram admin IDs.

## Configuration variables

- `DJANGO_ENV`: `development` locally or `production` on the deployed service.
  Defaults to `development`; set it explicitly to `production` in deployment.
- `DJANGO_SECRET_KEY`: Django secret key; required.
- `DJANGO_DEBUG`: Django debug flag. It must be `False` in production.
- `DJANGO_ALLOWED_HOSTS`: comma-separated allowed host names; required in production.
- `DJANGO_HSTS_SECONDS`: production HSTS duration in seconds; defaults to
  `31536000`. It must be positive in production.
- `DJANGO_HSTS_INCLUDE_SUBDOMAINS`: production HSTS subdomain policy; defaults
  to `False`. Enable only when every subdomain is HTTPS-only.
- Production trusts `HTTP_X_FORWARDED_PROTO` for HTTPS detection when TLS
  terminates at the Railway proxy. The proxy must overwrite client-supplied
  values for this header.
- `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_HOST`:
  required PostgreSQL connection settings in production.
- `POSTGRES_PORT`: PostgreSQL port; defaults to `5432`.
  Railway references can map these fields to `Postgres.PGDATABASE`, `PGUSER`,
  `PGPASSWORD`, `PGHOST`, and `PGPORT`, respectively. The database name, user,
  host, and port are trimmed at their edges; the password is passed unchanged.
- `BOT_TOKEN`: Telegram bot token; required to run the bot.
- `ADMIN_IDS`: comma-separated Telegram numeric user IDs authorized to open
  the HR panel. Leave empty to deny access to everyone. Use `/admin` in Telegram
  after configuring the IDs.
- `SUPER_ADMIN_IDS`: comma-separated Telegram numeric user IDs explicitly
  authorized for Super Admin actions. There is no implicit fallback; unset or
  invalid values grant no Super Admin privilege.
- `PUBLIC_OFFER_URL`: public URL linked from the candidate application.
- `APPLICATION_MEDIA_STORAGE_BACKEND`: `filesystem` locally (default) or `s3`
  for a private S3-compatible bucket.
- `APPLICATION_MEDIA_MAX_BYTES`: maximum attachment size in bytes; defaults to
  `20971520` (20 MiB).
- `MEDIA_ROOT`: durable local media directory; defaults to `media/` in the
  project root. Mount persistent storage there when using filesystem storage.
- `AWS_STORAGE_BUCKET_NAME`: required when using `s3`.
- `AWS_S3_ENDPOINT_URL`: optional endpoint for S3-compatible services; omit for
  AWS S3.
- `AWS_S3_REGION_NAME`: optional S3 region.
- `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY`: optional when the runtime
  provides credentials through an IAM role or equivalent credential chain.
- `AWS_SESSION_TOKEN`: optional session credential paired with temporary AWS
  access keys.

For production, configure `DJANGO_ENV=production`, `DJANGO_DEBUG=False`, a
non-empty `DJANGO_ALLOWED_HOSTS`, a strong `DJANGO_SECRET_KEY`, the PostgreSQL
credentials, `BOT_TOKEN`, `ADMIN_IDS`, and at least one intentional
`SUPER_ADMIN_IDS` value. Production mode enforces HTTPS redirects, HSTS, and
secure session/CSRF cookies. Local development does not enable these
production-only settings.

## Reliable application notifications

Submitting an application and queuing its administrator notifications happen in
the same database transaction. A separate delivery record is created for each
configured `ADMIN_IDS` and `SUPER_ADMIN_IDS` recipient, with an idempotency key
and pending, retrying, sent, or failed status. Telegram delivery failure does
not roll back a submitted application.

The bot makes an immediate delivery attempt after submission. Run the
database-polling worker as a separate, continuously supervised process so
pending notifications and scheduled retries continue after bot restarts:

```bash
cd backend
python manage.py process_application_notifications
```

In production, run one worker instance alongside the bot and web service, with
the same PostgreSQL database and `BOT_TOKEN`. Use a service manager or
container orchestrator with automatic restart. The worker polls every five
seconds by default. `--once` processes notifications that are due and exits;
it can be used by an external scheduler, but a continuously supervised worker
is preferred. This queue uses the existing database and requires no broker.

Transient failures retry up to eight attempts, starting at 30 seconds and
doubling to a one-hour cap; Telegram rate-limit delays are respected. A process
interruption leaves a retrying record with an expiring lease. Invalid
recipients, a blocked bot, or an admin who has not started the bot are marked
failed rather than retried indefinitely. After correcting the recipient or bot
configuration, an authorized operator can select failed rows and use the
“Retry selected failed deliveries” action in Django admin. Failed deliveries
are visible under **Application notification deliveries**; grant operators
`applications.view_applicationnotificationdelivery`, and grant `change` only
to staff who should be able to requeue failures. Error codes and logs exclude
Telegram exception text and applicant details.

## Candidate questionnaire translations

Vacancy-specific questions can store optional Uzbek, Russian, and English text
and choice labels in the question's `translations` JSON field. For example:

```json
{
  "ru": {
    "text": "Расскажите о вашем опыте",
    "options": ["Начальный", "Опытный"]
  },
  "en": {
    "text": "Describe your experience",
    "options": ["Entry-level", "Experienced"]
  }
}
```

In Django admin, provide a translation for each candidate-facing language;
the base `text` and `options` remain the fallback. Missing translations are
not translated automatically. Existing question records and answers are
preserved. The two retired general-question texts are excluded from new
questionnaire snapshots; existing drafts with answers are archived without
deleting those answers.

## Application attachment storage

New application photos, videos, video notes, supported documents, and
certificates are downloaded by the bot and stored through Django's private
storage API. The database records the application and question relationship,
random storage key, Telegram IDs, original filename, validated content type,
size, and checksum. Telegram file IDs remain in the existing answer JSON for
compatibility and Telegram resend.

Local development uses private filesystem storage under `MEDIA_ROOT`; keep
that directory on persistent storage if the application is run in containers.
New filesystem objects are written with owner-only file and directory
permissions.
The Django admin streams attachments through an authenticated, permission-
checked endpoint. No public media URL is configured or generated.

For production, select S3-compatible storage and install the optional adapter:

```bash
python -m pip install -e '.[s3]'
```

Set `APPLICATION_MEDIA_STORAGE_BACKEND=s3` and `AWS_STORAGE_BUCKET_NAME`.
Configure an S3 endpoint and region when needed; use an instance role or
environment credentials. The application does not select a vendor or create
public links. Keep bucket-level public access blocked, grant the service only
the required object read/write permissions, and use server-side encryption.
The optional adapter adds `django-storages` and `boto3`; local development
does not install them. S3-compatible services may charge for storage, API
requests, retrieval, and data transfer; compare those costs and data-residency
terms before selecting a provider. Filesystem storage avoids provider fees
but requires a durable volume, capacity monitoring, and independent backups.

The default size limit is 20 MiB, matching the Telegram Bot API download
constraint. Content is checked against file signatures and question type;
only supported image, video, PDF, office-document, and text formats are
accepted. Admin previews use inline delivery for image/video content; other
files download as attachments.

### Existing Telegram attachments

The database migration adds attachment metadata only. It does not download,
rewrite, or delete existing application answers or Telegram file IDs.
Existing certificate links continue to fetch through Telegram, and the HR
Telegram panel continues to resend legacy file IDs. Those legacy files are not
considered copied to product-controlled storage until backfill succeeds.

After storage configuration and database migration, inspect the copy plan:

```bash
cd backend
python manage.py backfill_application_media
```

The command is a dry run unless explicitly passed `--download`. Review counts,
then run `python manage.py backfill_application_media --download` in a
controlled maintenance window with a valid `BOT_TOKEN`. Failed or interrupted
items retain their old references and can be retried; database uniqueness
prevents duplicate rows. Do not run this against real applicant data in a
development environment. For large backfills, use `--limit` and repeat in
batches.

### Backup and retention

Back up the database and object storage together so attachment metadata and
objects can be restored consistently. For S3, enable bucket versioning and
block public access; configure a lifecycle rule to abort incomplete multipart
uploads. For filesystem deployments, use encrypted snapshots of the persistent
media volume. A suggested operational baseline is daily backups retained for
30 days, with restore tests at least quarterly; adjust this to the approved
recovery and privacy requirements.

No automatic attachment expiry is configured. Deleting an application removes
its linked objects after the database transaction commits. Define and document
the approved applicant-data retention period and deletion process before
production; ensure backup expiry follows that policy. Monitor storage errors
and reconcile unreferenced objects after interrupted uploads.

## Docker Compose deployment

The Compose stack runs PostgreSQL, Django under Gunicorn, the aiogram
long-polling bot, and the database-backed notification worker. It uses Python
3.12 and installs the dependencies declared in `pyproject.toml`, including
Gunicorn and WhiteNoise. The Django web container serves collected static files
through WhiteNoise; `STATIC_ROOT` is populated by `collectstatic` each time the
web container starts. Project-level static assets, including the HR dashboard
stylesheet, are included in collection.

The Dockerfile's default web command also runs `collectstatic --noinput`
before starting Gunicorn. Railway deployments using the Dockerfile therefore
build the WhiteNoise compressed static manifest with deployment environment
settings before serving requests. If overriding Railway's start command, keep
`python manage.py collectstatic --noinput` before Gunicorn.

Create the deployment environment file outside the repository. Start from the
placeholder template, then replace every credential and set the real host name:

```bash
cp -n .env.example ../targethrbot.env
chmod 600 ../targethrbot.env
# Edit ../targethrbot.env before starting the stack.
```

Set `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`, `POSTGRES_DB`,
`POSTGRES_USER`, `POSTGRES_PASSWORD`, `BOT_TOKEN`, `ADMIN_IDS`, and
`SUPER_ADMIN_IDS` in that file. Compose forces `DJANGO_ENV=production` and
`DJANGO_DEBUG=False`; production settings enforce HTTPS redirects, HSTS, and
secure session/CSRF cookies. `POSTGRES_HOST` is set to the internal Compose
service name `db`, and `MEDIA_ROOT` is set to the persistent media volume.
Optional variables such as `DJANGO_HSTS_SECONDS` and `WEB_PORT` are described
above. Production settings trust the Railway TLS-terminating proxy's
`X-Forwarded-Proto` header and continue enforcing HTTPS redirects, HSTS, and
secure session/CSRF cookies.

Build the image, start PostgreSQL by itself, and apply migrations before any
application process begins polling or serving requests:

```bash
docker compose --env-file ../targethrbot.env build
docker compose --env-file ../targethrbot.env up -d db
docker compose --env-file ../targethrbot.env run --rm web python manage.py migrate
docker compose --env-file ../targethrbot.env run --rm web python manage.py createsuperuser
docker compose --env-file ../targethrbot.env up -d
docker compose --env-file ../targethrbot.env ps
```

The web port is bound to `127.0.0.1` (port 8000 by default), for a host-based
TLS reverse proxy; PostgreSQL has no published host port. Configure the proxy
for HTTPS, pass the trusted forwarded-protocol header if enabled above, and
include the public hostname in `DJANGO_ALLOWED_HOSTS`. Do not expose the
Gunicorn port directly to the internet.

Migrations are deliberately not run automatically during container startup.
For an existing database, take and verify a backup before applying migrations;
do not point this setup at production data until the migration plan is approved.

The `postgres_data` named volume persists PostgreSQL data and
`application_media` persists locally stored attachments shared by the web, bot,
and notification-worker containers. Static files are collected into the web
container's `STATIC_ROOT` at startup and can be regenerated from the image.
Back up the database and media volume together; Docker volumes are not a backup
strategy by themselves. A first Compose startup creates empty named volumes; it
does not import an existing PostgreSQL database or files from a host `media/`
directory. Back up and plan any existing-data transfer separately before
switching services to these volumes.

The bot is configured as one long-polling instance and uses a fixed container
name so Docker Compose cannot scale that service into competing pollers. All
three application services use the same external environment file and database.
PostgreSQL, the web process, the bot, and the worker have health checks;
application containers restart after process exit. The worker runs the existing
`process_application_notifications` management command continuously. The bot
and worker health checks verify database connectivity; they do not prove
Telegram API reachability or notification queue progress, so monitor their
container logs and delivery records as well.

This Compose setup does not configure a TLS proxy, host firewall, automated
backups, log retention, or VPS deployment. Complete those operational steps
before production use. Do not copy the deployment environment file into the
image or repository.

## Run the Telegram bot

From the project root, activate the virtual environment, set `BOT_TOKEN` in
`.env`, then run:

```bash
source .venv/bin/activate
python -m bot.app.main
```

The bot uses long polling and reads branches and vacancies from the configured
Django PostgreSQL database. Apply migrations before using those sections:

```bash
cd backend
python manage.py migrate
cd ..
```

The Django project can be checked from the backend directory after dependencies
are installed and `.env` is configured:

```bash
cd backend
python manage.py check
python manage.py createsuperuser
python manage.py runserver
```

Open `http://127.0.0.1:8000/admin/` to manage vacancies, applications,
branches, departments, admin users, and reports. Staff access is controlled
through Django model permissions and groups.

## Tests

Run the automated tests from the project root with the isolated SQLite test
settings (the command does not connect to the configured PostgreSQL database):

```bash
.venv/bin/python backend/manage.py test tests --settings=config.test_settings
```

