# ARSALAN — Personal Website

A complete, production-ready personal brand website built with Django: bilingual
(English / Persian with RTL), light and dark themes, a portfolio, a journal, a
contact pipeline and a content studio in Django Admin.

The brand name is **ARSALAN**. Every personal detail is editable from the admin —
nothing about the owner's life, education, employment or accounts is invented in
code. Where a fact is missing, the site shows an intentional placeholder instead
of an empty gap.

---

## 1. What is included

| Area | Implementation |
| --- | --- |
| Pages | Home, About, Projects (list + detail), Journal (list + detail), Contact, custom 400/403/404/500 |
| Visual identity | Premium black & gold design system, Playfair Display + DM Sans + Vazirmatn, reveal animations, hover states |
| Themes | Dark (default) and light, persisted in `localStorage`, applied before first paint (no flash) |
| Languages | English at `/…`, Persian at `/fa/…` with full RTL, language-aware typography, persisted by URL |
| Portfolio | Categories, technologies, cover images, image galleries, optional case-study sections (problem, features, challenges, status), live demo + source links, featured flag, publishing workflow, related projects |
| Journal | Categories, tags, full-text search, filters, reading time, related articles, share links, previous/next |
| Contact | Model-form validation, honeypot, signed timestamp, session rate limiting, success/error states, optional email notification |
| Admin | Branded “ARSALAN Studio”, image previews, inline social links, filters, search, bulk publish/feature actions, read-only inbox |
| SEO | Unique titles/descriptions, canonical URLs, hreflang alternates, Open Graph + Twitter cards, JSON-LD, XML sitemap, robots.txt |
| Security | Env-based secret key, `DEBUG=False` by default, HTTPS redirect and secure cookies in production, opt-in HSTS, no implicit `X-Forwarded-Proto` trust, CSRF origins, strict Content-Security-Policy on the public site, Permissions-Policy, real image decoding on upload, no hardcoded secrets |
| Quality | 383 automated tests covering models, views, error pages, URLs, forms, contact validation, filters, i18n, sitemap, seed data, upload validation, card markup, security headers, inline-style/CSP regressions, hashed static assets, manifest deployment validation and admin |

---

## 2. Requirements

* Python 3.10+ (developed on 3.12)
* `pip`
* No database server needed for local work — SQLite is used by default

---

## 3. Quick start

```bash
# 1. Create and activate a virtual environment
python3 -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Create your local environment file
cp .env.example .env
#    then edit .env and set SECRET_KEY + DEBUG=True

# 4. Create the database
python manage.py migrate

# 5. Create your admin account
python manage.py createsuperuser

# 6. Run the site
python manage.py runserver
```

* Website: <http://127.0.0.1:8000/>
* Persian: <http://127.0.0.1:8000/fa/>
* Admin: <http://127.0.0.1:8000/admin/>

### Optional: demo content

An empty database shows elegant “coming soon” states so nothing looks broken.
To review the full design immediately:

```bash
python manage.py seed_demo
```

This creates **sample** projects, articles and skills — clearly labelled as demo
content. Replace or delete them in Django Admin before publishing.

### Your real résumé content

The résumé page and both PDFs are built from the database, so an empty database
means an empty CV. Fill it with the verified facts (name, headline, contact
details, biography, two education records, the certificate, skills, spoken
languages and five projects):

```bash
python manage.py seed_resume --dry-run   # report what would change
python manage.py seed_resume             # write it
```

The command is idempotent. It writes a field only while that field still holds
the shipped default, so text you already wrote is never replaced, and a second
run adds nothing. Nothing is invented: there is no employer, no graduation
year, no unconfirmed repository link, and the chatbot project says it is still
in development.

---

## 4. Environment variables

All configuration is read from the environment (or from `.env`, which is
git-ignored). See [`.env.example`](.env.example) for the full list.

| Variable | Default | Purpose |
| --- | --- | --- |
| `SECRET_KEY` | generated locally | **Required in production.** Placeholder values are rejected. |
| `DEBUG` | `False` | `True` only on your machine. |
| `ALLOWED_HOSTS` | `127.0.0.1,localhost,[::1]` | Comma separated hostnames. |
| `CSRF_TRUSTED_ORIGINS` | – | Needed for HTTPS custom domains, e.g. `https://arsalan.com`. |
| `TIME_ZONE` | `Europe/Berlin` | Server time zone. |
| `CONTACT_NOTIFY_EMAIL` | – | Optional inbox for new contact messages. |
| `EMAIL_BACKEND`, `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_USE_TLS`, `EMAIL_USE_SSL`, `EMAIL_TIMEOUT`, `DEFAULT_FROM_EMAIL` | Django SMTP defaults | Mail account used to deliver the contact notification. |
| `CONTACT_RATE_LIMIT`, `CONTACT_RATE_WINDOW`, `CONTACT_MIN_FILL_SECONDS`, `CONTACT_MAX_FORM_AGE` | 3 / 600 / 2 / 21600 | Contact form rate limit, its window in seconds, the minimum fill time and how long a rendered form stays valid. |
| `SECURITY_HEADERS_ENABLED`, `WHITENOISE_MAX_AGE` | on / 60 when `DEBUG=False` | Switch the CSP and Permissions-Policy headers off (diagnosis only) and set the lifetime of non-hashed static files. |
| `DB_ENGINE`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` | SQLite | Optional PostgreSQL configuration; install `requirements-postgres.txt` first. |
| `SECURE_SSL_REDIRECT` | `True` when `DEBUG=False` | Redirects HTTP to HTTPS. |
| `SECURE_HSTS_SECONDS` | `0` (off) | HSTS is **opt-in**: start with an hour and raise it once HTTPS is proven. |
| `SECURE_HSTS_INCLUDE_SUBDOMAINS`, `SECURE_HSTS_PRELOAD` | `False` | Only enable when *every* subdomain is HTTPS-only. |
| `USE_X_FORWARDED_PROTO` | `False` | Enable only behind a trusted reverse proxy that sets `X-Forwarded-Proto` itself. |
| `CSP_ENABLED`, `CSP_REPORT_ONLY`, `CONTENT_SECURITY_POLICY`, `PERMISSIONS_POLICY` | on / off / strict policy | Content-Security-Policy and Permissions-Policy for the public site (Admin is excluded). |

Without a `SECRET_KEY`, a random key is generated once into `.secret_key`
(git-ignored) so local sessions survive restarts. `python manage.py check
--deploy` reports an **error** if that fallback is ever used in production.

---

## 5. Editing your content

Everything is managed from `/admin/` — no code changes required.

**Website content → Site settings** (a single object):

* Brand name, full name, professional title
* Homepage hero: eyebrow, headline + highlighted part, introduction
* About teaser, full biography, personal motto
* Availability, location, public email/phone, résumé link
* Footer note and default meta description
* Social preview image
* Inline **social links** (platform, URL, order, visibility)

**Projects** — title (EN/FA), slug, summary, description, cover image, category,
technologies, live demo URL, source URL, featured flag, publish date.

The project form also has an optional case-study block: problem/purpose,
main features (one per line), development challenges and current status, each
with a Persian companion. Empty sections are hidden on the page instead of
being filled with placeholder copy, so add only what is true. The **Gallery**
inline below the form accepts any number of extra screenshots; each needs alt
text (falling back to its caption, then the project title).

**Articles** — title, slug, excerpt, body, cover image, category, tags, draft or
published state, publish date.

**Skills**, **Timeline entries** (work / education / achievement) — name,
category, proficiency, ordering.

**Contact messages** — read-only inbox, unread count in the list title, bulk
mark-as-read.

### Restoring your social profiles

Social links are database rows, not code, so a brand-new database — a fresh
checkout, or a deployment whose database has never been edited — starts with
none and the hero/footer social rows stay hidden. Restore the four profiles
this site owns with:

```bash
python manage.py sync_social_links --dry-run   # show what would change
python manage.py sync_social_links             # create or repair them
```

The command is idempotent: it matches rows by platform on *Site settings*, so
running it twice never adds a duplicate and a stale placeholder URL is
repaired in place. Links for other platforms, and every other table, are left
alone; extra duplicates for these four platforms are reported, and only
removed with `--prune`. It stores Instagram, GitHub, Telegram and Facebook —
LinkedIn and YouTube stay empty until you add them, because no URL for them is
known.

You can do the same by hand in **Website content → Site settings → Social
links**, which is also where any additional profile belongs.

### The résumé page and its PDFs

`/resume/` and `/fa/resume/` show the CV, and each page has a **Download PDF**
button (`/resume/download/`, `/fa/resume/download/`). The PDF is generated on
every request from the live database, in A4, with the bundled Vazirmatn font
that carries correct Persian letter joining. Nothing is written to disk, so an
edit in Admin is in the next download.

Sections appear only when they have data, in this order: summary, technical
skills, selected projects, education, courses & certificates, languages,
achievements, then work experience. A section with no rows is left out — the
CV never claims a job or a degree that was not entered.

* **Education** uses Timeline entries with the kind *Education*.
* **Courses & certificates** uses the kind *Course / certificate*.
* **Languages** uses Skills with the category *Languages spoken*; the level
  (``Native``, ``Good working proficiency``) is the skill's *level* text, not a
  percentage.
* **Selected projects** are the featured projects, up to six. Each shows up to
  four feature lines, or its first description paragraph.
* The CV only lists code and work profiles (GitHub, LinkedIn, website); photo
  and chat accounts stay in the footer instead.

Replace the seeded content in Django Admin like any other content — the page
and both PDFs follow automatically.

### Bilingual content

Each content field has an English field and a `_fa` companion. Persian pages use
the `_fa` value when present and fall back to English when it is empty, so a
half-translated site never shows blank text. When a case-study block falls back
to English, the page marks that block with `lang="en" dir="ltr"` so English
text is never presented as Persian; the rest of the page stays translated.

### Languages and URLs

* English: `/`, `/about/`, `/projects/`, `/journal/`, `/contact/`
* Persian: `/fa/`, `/fa/about/`, `/fa/projects/`, `/fa/journal/`, `/fa/contact/`
* The switcher keeps the current page and query string.
* Interface strings live in [`portfolio/i18n.py`](portfolio/i18n.py) — one
  dictionary per language, no compiled catalogues required.

### Themes

Dark is the default. The toggle stores the choice in `localStorage`; a small
inline script applies it before the first paint, so there is no flash of the
wrong theme. If nothing is stored, `prefers-color-scheme` is respected.

---

## 6. Project structure

```
config/                 Django project (settings, root URLs, WSGI/ASGI)
portfolio/
  admin.py              Branded admin, previews, actions
  checks.py             Production readiness checks
  context_processors.py Site settings, navigation, language metadata
  forms.py              Spam-resistant contact form
  i18n.py               English + Persian interface catalogue
  langtools.py          Language switch / hreflang helpers
  models.py             Content models (bilingual, publishing workflow)
  resume.py             Bilingual résumé data (pages + PDF share it)
  resume_pdf.py         A4 PDF rendering (ReportLab, Persian shaping)
  fonts/                Vazirmatn TTFs embedded in the PDF (OFL)
  sitemaps.py           Bilingual XML sitemap
  views.py              Public views + error handlers
  templatetags/         {% t %}, language switch, query string helpers
  tests/                414 tests
  management/commands/  seed_demo, seed_resume, sync_social_links, check_static_manifest
templates/              base, partials, pages, error pages
static/                 css/site.css, js/site.js, img/, css/admin.css
```

---

## 7. Running the checks

```bash
python manage.py check          # system checks
python manage.py makemigrations # no changes expected
python manage.py migrate
python manage.py test           # 414 tests
python manage.py check --deploy # production hardening review
```

With `DEBUG=False`, `check --deploy` reports these warnings, and no errors:

* `portfolio.W001` — no `CONTACT_NOTIFY_EMAIL` configured (messages are still
  stored; the notification is optional).  Set it together with the `EMAIL_*`
  variables above to send notifications; failures are logged, never fatal.
* `portfolio.W002` — `ALLOWED_HOSTS` still contains local hostnames only, so
  real visitors would get `400 Bad Request`. Set it to the public hostname(s).
* `portfolio.W003` — `CONTACT_NOTIFY_EMAIL` is set but `DEFAULT_FROM_EMAIL` is
  still a placeholder (`no-reply@localhost`, `example.com`). Most mail servers
  reject such a sender, so set a real address.
* `security.W004` — `SECURE_HSTS_SECONDS` is still `0`. HSTS is deliberately
  opt-in; enable it (starting small, e.g. `SECURE_HSTS_SECONDS=3600`) once the
  whole domain, including subdomains, is HTTPS-only. Preload stays off because
  it is hard to undo.

---

## 8. Deployment

No hosting provider is configured or required. These steps work on any Linux
host that can run Python: a virtual machine, a VPS, or a platform that lets you
set environment variables and run a start command.

**Provider-independent go-live checklist**

1. Copy the code, create a virtual environment and run
   `pip install -r requirements.txt` (add `-r requirements-postgres.txt` when you
   use PostgreSQL).
2. Set the variables from [`.env.example`](.env.example): `SECRET_KEY`,
   `DEBUG=False`, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, and `DB_*` when you do
   not use SQLite.
3. `python manage.py migrate` — creates or updates the schema. It never drops
   content, and it is safe to run on every release.
4. `python manage.py collectstatic --noinput`, then
   `python manage.py check_static_manifest`.
5. `python manage.py check --deploy` — no errors.
6. Start gunicorn (see below) behind a reverse proxy that terminates HTTPS.
7. `python manage.py createsuperuser`, then add your content in `/admin/`.
8. Back up the database (`db.sqlite3`, or `pg_dump` for PostgreSQL) and `media/`
   on a schedule. `git pull` never restores them.

```bash
# on the server
pip install -r requirements.txt
# pip install -r requirements-postgres.txt   # only when using PostgreSQL
export SECRET_KEY='…'          # a long random value
export DEBUG=False
export ALLOWED_HOSTS='arsalan.com,www.arsalan.com'
export CSRF_TRUSTED_ORIGINS='https://arsalan.com,https://www.arsalan.com'
python manage.py migrate
python manage.py collectstatic --noinput
python manage.py check_static_manifest
python manage.py createsuperuser
gunicorn config.wsgi:application --bind 0.0.0.0:8000
```

* Static files are served by **WhiteNoise**, so no separate web server config
  is required for `/static/`. Production uses
  `whitenoise.storage.CompressedManifestStaticFilesStorage`:
  `collectstatic` copies every asset under a content-hashed name
  (`css/site.<hash>.css`), writes `staticfiles.json`, gzips compressible files
  and rewrites the `url(...)` references inside `site.css` to their hashed
  images. `{% static %}` resolves through the manifest, so templates never
  contain a hash.
  * Release sequence: deploy the code → `python manage.py collectstatic
    --noinput` → `python manage.py check_static_manifest` → start or restart
    the app → verify the hashed asset URLs. The manifest and WhiteNoise's file
    index are read at startup, so restart **after** `collectstatic`.
  * `python manage.py check_static_manifest` validates the collected release
    before it serves traffic and exits non-zero, listing every problem, when
    the manifest is missing or not valid JSON, its `version`/`hash` are wrong,
    an entry points at a missing file or outside `STATIC_ROOT` (traversal and
    symlinks are refused), a file's bytes no longer hash to its name, a CSS
    `url(...)`/`@import` was not rewritten to a hashed asset, or a critical
    asset (`css/site.css`, `js/site.js`, `js/theme-init.js`,
    `img/favicon.svg`) is absent. `--collect` runs `collectstatic` first;
    `--static-root` and `--manifest` validate another collected release (the
    manifest must stay inside `STATIC_ROOT`). It is a deployment command only:
    development and the test-suite never need a manifest.
  * Hashed files get `Cache-Control: max-age=315360000, public, immutable`
    (ten years); every other static file — including the unhashed copies kept
    so a visitor with an older HTML page still loads its stylesheet — gets
    `max-age=60, public` and is revalidated. HTML responses are never cached
    here.
  * A name that is missing from the manifest raises
    `ValueError: Missing staticfiles manifest entry for '…'` instead of serving
    a wrong file. That means `collectstatic` was skipped or `STATIC_ROOT` does
    not match the directory being served.
  * With `DEBUG=True` (and under `manage.py test`) plain static storage is used,
    so development needs no manifest and `runserver` serves `static/` directly.
* Uploaded images live in `media/` — point your reverse proxy (nginx, Caddy) at
  that directory, and keep it on persistent storage. Django does not serve
  `MEDIA_URL` when `DEBUG=False`, so a proxy that does not serve `media/`
  returns 404 for every uploaded image. Uploads are never deleted by a deploy,
  but they are also never in Git: back the folder up.
* Contact notifications need a real mail account (`CONTACT_NOTIFY_EMAIL` plus
  `EMAIL_*` and a non-placeholder `DEFAULT_FROM_EMAIL`). Until you set one, no
  email is delivered — the form still works and every message is stored in the
  admin inbox. A failing mail server is logged, never shown to the visitor.
* Terminate TLS at the proxy and forward `X-Forwarded-Proto: https`; set
  `USE_X_FORWARDED_PROTO=True` so Django trusts that header. It is off by
  default, because trusting a client-supplied header lets anyone claim their
  request arrived over HTTPS.
* HSTS is off by default. Enable `SECURE_HSTS_SECONDS` once HTTPS is proven and
  keep `SECURE_HSTS_INCLUDE_SUBDOMAINS` off unless every subdomain is HTTPS.
* PostgreSQL is recommended for real traffic — install
  `requirements-postgres.txt` and set the `DB_*` variables.
* Review [`DEPLOYMENT_CHECKLIST.md`](DEPLOYMENT_CHECKLIST.md) before going live.

---

## 9. Personal information still to add

These are intentionally **not invented** — add them in Django Admin → Site
settings (and in Projects / Articles / Timeline):

1. Project screenshots (the five seeded projects have no pictures yet)
2. The GitHub URL of the Face Recognition project — it is hidden until you add it
3. A social preview image (1200×630)
4. Real projects with screenshots, demos and source links, plus the optional
   case-study fields (problem, features, challenges, status) and gallery images
5. Work experience, education and achievements
6. Social accounts (the footer and contact page hide the section until you add
   at least one link)
7. Real articles, and replacement of the optional demo content
8. A 1200×630 social preview image and your own project images

---

## 10. Git workflow

`main` is the only long-lived branch, and it always contains every finished
change. That means your laptop never needs to merge, rebase or resolve
conflicts for normal updates — one command is enough.

### Day to day: pull only

```bash
git pull
```

A fast-forward means you are up to date. If `git status` shows edits of your
own, commit them first — uncommitted work is the one thing a pull refuses to
overwrite.

### If `git pull` is refused

Each case is fixed without losing work:

| Message | Meaning | Fix (no force push) |
| --- | --- | --- |
| `diverged` / `have divergent branches` | Your laptop has local commits | `git pull --rebase` — replays your commits on top of `origin/main` |
| `You have unmerged paths` / `MERGE_HEAD exists` | An earlier merge was interrupted | `git merge --abort` then `git pull` |
| `rebase in progress` | An earlier rebase was interrupted | `git rebase --abort` then `git pull` |

Why this stays simple: the agent only ever **adds** commits on top of `main` and
pushes with a fast-forward. History is never rewritten, so your local clone
never has to reconcile a changed past.

Never needed, never used: `git reset --hard`, `git push --force`, deleting
`main` and re-cloning. If a file ever looks wrong after a pull, read
`git log --oneline -5` and `git status` before doing anything else, and keep the
output — it names the exact state.

### Rules for every ARSALAN task

1. Pull the latest `main` before making changes.
2. Implement the work and test it (`python manage.py test`,
   `manage.py check`, `makemigrations --check --dry-run`, and
   `collectstatic` + `check_static_manifest` when static files changed).
3. Review the diff (`git status`, `git diff`).
4. Commit all intended changes.
5. Push to `origin/main`.
6. Verify the remote commit:
   `git ls-remote origin refs/heads/main` must equal `git rev-parse HEAD`.
7. Never leave finished work uncommitted or unpushed; never force-push.

### What is never in the repository

`.env`, `.secret_key`, `db.sqlite3`, `media/`, `staticfiles/`, `.venv/`,
`.logs/`, `artifacts/` and `*.zip` are git-ignored (see [`.gitignore`](.gitignore)).
Your local database, uploads and environment file are therefore untouched by
`git pull`, and no secret or build output can be committed by accident.

---

## 11. License

Personal project — content and identity belong to the site owner.
