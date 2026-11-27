# Deployment checklist

- [ ] Install dependencies from `requirements.txt`.
- [ ] Run `python manage.py migrate`.
- [ ] Create an admin account with `python manage.py createsuperuser`.
- [ ] Add projects and articles in `/admin/`.
- [ ] Replace placeholder copy and add real biography/contact/social links.
- [ ] Configure production secret key, `DEBUG=False`, and `ALLOWED_HOSTS`.
- [ ] Configure static/media serving and HTTPS on the hosting provider.
- [ ] Run `python manage.py check --deploy`.
