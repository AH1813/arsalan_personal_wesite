# Deployment checklist

## Before you deploy

- [ ] Copy `.env.example` to `.env` and set a real `SECRET_KEY`
      (`python -c "from django.core.management.utils import get_random_secret_key as k; print(k())"`).
- [ ] Set `DEBUG=False`.
- [ ] Set `ALLOWED_HOSTS` to your real hostnames (comma separated, no scheme).
- [ ] Set `CSRF_TRUSTED_ORIGINS` to your HTTPS origins.
- [ ] Configure `DB_*` variables if you use PostgreSQL instead of SQLite, and
      install its driver: `pip install -r requirements.txt -r requirements-postgres.txt`.
- [ ] Set `CONTACT_NOTIFY_EMAIL` if you want email notifications for messages,
      then configure the mail account: `EMAIL_HOST`, `EMAIL_PORT`,
      `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_USE_TLS` or
      `EMAIL_USE_SSL` (never both), `EMAIL_TIMEOUT` and `DEFAULT_FROM_EMAIL`.
      Without `CONTACT_NOTIFY_EMAIL` messages are still stored and nothing is
      sent; a failing mail server is logged and never breaks the form.
- [ ] Install dependencies: `pip install -r requirements.txt` (versions are
      pinned to the tested release).

## Database

- [ ] `python manage.py migrate`
- [ ] `python manage.py createsuperuser`
- [ ] Create Site settings, projects, articles, skills and timeline entries in `/admin/`.
- [ ] Project case-study fields and gallery images are optional: add only real
      screenshots, alt text, problem/features/challenges and status; empty
      sections stay hidden on the public page.
- [ ] The five seeded projects already have cover images in
      `static/img/projects/` (collected with the other static files). Only the
      ARSALAN cover is a real screenshot; the other four are illustrations and
      their alt text says so. Upload a `cover_image` in `/admin/` to replace one.
- [ ] Fill the résumé content: `python manage.py seed_resume` (idempotent; it
      never replaces text you already wrote). It creates the owner profile, the
      two education records, the certificate, the skills, the spoken languages
      and the five projects.
- [ ] Remove or replace the demo content if you ran `python manage.py seed_demo`.

## Static & media

Production uses `whitenoise.storage.CompressedManifestStaticFilesStorage`: every
asset is collected under a content-hashed name and `{% static %}` resolves it
through `staticfiles/staticfiles.json`. Run the collection on **every** release
(after copying the new code), never once per server.

Release sequence: deploy the code → `collectstatic` → `check_static_manifest` →
start/restart the app → verify the hashed asset URLs.

- [ ] `python manage.py collectstatic --noinput`
- [ ] `python manage.py check_static_manifest` — validates the release before it
      serves traffic. It checks that `staticfiles.json` exists and is valid JSON
      with version `1.1` and a paths hash; that every entry names a
      content-hashed file inside `STATIC_ROOT` whose bytes still hash to that
      name; that every local `url(...)`/`@import` in the collected CSS resolves
      to a hashed manifest asset (an unrewritten reference fails the check); and
      that `css/site.css`, `js/site.js`, `js/theme-init.js` and
      `img/favicon.svg` are present. Traversal, absolute paths and symlinks that
      leave `STATIC_ROOT` are refused. On failure it lists every problem and
      exits non-zero. `--collect` runs `collectstatic` first;
      `--static-root`/`--manifest` validate another collected release.
- [ ] `staticfiles/staticfiles.json` exists and `staticfiles/` contains the
      hashed names, e.g. `css/site.<hash>.css`, `js/site.<hash>.js`,
      `img/favicon.<hash>.svg`, plus `.gz` siblings for CSS/JS/SVG.
- [ ] Restart the application (gunicorn) **after** `collectstatic`: both the
      manifest and WhiteNoise's file index are read at startup.
- [ ] Load a page and check that its stylesheet URL contains a hash and returns
      200 with `Cache-Control: max-age=315360000, public, immutable`.
- [ ] Check that the unhashed `/static/css/site.css` also returns 200, with
      `Cache-Control: max-age=60, public` (kept for visitors holding an older
      HTML page).
- [ ] Never hard-code a hashed filename in a template, CSS file or document;
      use `{% static %}` and relative `url(...)` references so the next release
      gets new names automatically.
- [ ] If a page fails with `ValueError: Missing staticfiles manifest entry for
      '…'`, `collectstatic` did not run (or ran against a different
      `STATIC_ROOT`). Do not work around it by disabling the manifest.
- [ ] Make sure `media/` is on persistent storage and served by your web server.
- [ ] Back up `media/` and the database before every release. Uploaded images
      and content live only there; `git pull` never restores them.
- [ ] `python manage.py check` reports no `portfolio.W002` (localhost-only
      `ALLOWED_HOSTS` with `DEBUG=False`) and no `portfolio.W003`
      (`CONTACT_NOTIFY_EMAIL` set but `DEFAULT_FROM_EMAIL` still a placeholder),
      and no `portfolio.E001` (`SECRET_KEY` not set in the environment).

## Server

- [ ] Run `gunicorn config.wsgi:application --bind 0.0.0.0:8000` behind a reverse proxy.
- [ ] Serve HTTPS and forward `X-Forwarded-Proto: https`, then set
      `USE_X_FORWARDED_PROTO=True`. Leave it `False` unless the proxy overwrites
      the header; otherwise visitors can spoof HTTPS.
- [ ] Enable HSTS only after HTTPS works everywhere. Start with a short policy
      and raise it gradually:
      `SECURE_HSTS_SECONDS=3600` → `86400` → `31536000`.
      Add `SECURE_HSTS_INCLUDE_SUBDOMAINS=True` only when every subdomain is
      HTTPS-only. `SECURE_HSTS_PRELOAD=True` only if you intend to submit to the
      browser preload list — it is very hard to undo.
- [ ] Keep `.env`, `.secret_key`, `db.sqlite3` and `media/` out of version control.

## Verification

- [ ] `python manage.py check --deploy` — no errors.
- [ ] Contact notifications reach the inbox. Until a real mail account is set
      (`CONTACT_NOTIFY_EMAIL` plus `EMAIL_*` and `DEFAULT_FROM_EMAIL`), messages
      are stored in the admin inbox and no email is sent. This is expected and
      never breaks the form.
- [ ] The public pages send a `Content-Security-Policy` header and the admin
      pages deliberately do not; check the browser console for violations.
      The policy allows no inline scripts and no inline styles (`style-src` is
      `'self'` plus Google Fonts); skill bars are `<progress>` elements.
      To trial a new third-party asset safely, set `CSP_REPORT_ONLY=True` first.
- [ ] `Permissions-Policy` is sent with `camera`, `microphone`, `geolocation`,
      `payment` and `usb` disabled.
- [ ] `python manage.py test` — all 414 tests pass.
- [ ] `python manage.py makemigrations --check --dry-run` — no missing migrations.
- [ ] Home, About, Projects, Journal, Contact load over HTTPS.
- [ ] `/fa/` renders right-to-left and the switcher preserves the page.
- [ ] Theme toggle survives a refresh with no flash.
- [ ] Submit the contact form; the message appears in the admin inbox.
- [ ] `/sitemap.xml` and `/robots.txt` return the production domain.
- [ ] `/admin/` is reachable and only your account can sign in.
- [ ] Consider a second factor for the admin login (e.g. django-otp or a proxy
      in front of `/admin/`); it is not installed here because it changes the
      login flow and needs your operational decision.
- [ ] Check the 404 page by visiting a non-existent URL.

## Content

- [ ] Replace every clearly marked placeholder in Site settings.
- [ ] Add your social links (they stay hidden until at least one exists).
- [ ] Upload a 1200×630 social preview image.
