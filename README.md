# ARSALAN — Personal Website

A premium, responsive personal website starter built with Django.

## Included
- Home page with premium black-and-gold visual identity
- About, projects, blog, and contact sections
- Django admin for managing projects and articles
- Contact form that stores messages in the database
- Persian/English-ready layout (initial content is English; edit templates for Persian)
- Responsive design, accessible navigation, and reduced-motion support

## Run locally (Windows PowerShell)

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Open http://127.0.0.1:8000 and admin at http://127.0.0.1:8000/admin/.

## Run locally (Linux/macOS)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

## Before publishing
1. Set `DEBUG=False`.
2. Set a strong `SECRET_KEY` and correct `ALLOWED_HOSTS`.
3. Configure HTTPS, secure cookies, email, and a production database.
4. Run `python manage.py check --deploy`.
5. Add your real biography, email, social links, profile image, and project details.
6. Replace the sample project content and add your own images.

This is a clean starter project, not a deployed website. No personal contact details or profile photos have been invented.
