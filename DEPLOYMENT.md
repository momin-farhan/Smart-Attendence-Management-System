# Smart Attendance Deployment

## 1. Install dependencies

When to do this:
- Run this on the server during the first deployment
- Run it again if you create a new virtual environment
- Run `pip install -r requirements.txt` again whenever `requirements.txt` changes

```bash
python -m venv .venv
.venv\Scripts\activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

## 2. Configure environment

When to do this:
- Run this before the first production start
- Update `.env` whenever your domain, database, secret key, or HTTPS settings change
- Do not commit the real `.env` file to git

Copy `.env.example` to `.env`, then update the values for your server:

```bash
copy .env.example .env
```

Required values:
- `DJANGO_SECRET_KEY`
- `DJANGO_ALLOWED_HOSTS`
- `DATABASE_URL`

Recommended values:
- `DJANGO_CSRF_TRUSTED_ORIGINS`
- `DJANGO_ADMIN_URL`
- `DJANGO_SECURE_SSL_REDIRECT=1`
- `DJANGO_SESSION_COOKIE_SECURE=1`
- `DJANGO_CSRF_COOKIE_SECURE=1`
- `DJANGO_SECURE_HSTS_SECONDS=31536000`
- `DJANGO_SECURE_HSTS_INCLUDE_SUBDOMAINS=1`
- `DJANGO_SECURE_HSTS_PRELOAD=1`

## 3. Prepare the application

When to do this:
- Run `python manage.py migrate` on the first deployment and again every time model changes are added
- Run `python manage.py collectstatic --noinput` on the first deployment and again whenever CSS, JS, or image assets change
- Run `python manage.py createsuperuser` only once, when you need the first admin account

```bash
python manage.py migrate
python manage.py collectstatic --noinput
python manage.py createsuperuser
```

Teachers should be created by admin and assigned to the `teacher` group.

## 4. Run with a production WSGI server

When to do this:
- Run this after environment setup, migrations, and static collection are complete
- Keep this process managed by a service manager like NSSM, systemd, Supervisor, or your hosting platform
- Restart this process after each deployment so code changes are loaded

```bash
waitress-serve --listen=0.0.0.0:8000 smart_attendance.wsgi:application
```

## 5. Put it behind HTTPS

When to do this:
- Set this up before making the project publicly accessible
- Review it again if you move to a new domain, proxy, or hosting provider
- Turn on the secure `.env` flags only after HTTPS and proxy forwarding are correctly working

Recommended:
- Use Nginx, Caddy, IIS, or a cloud load balancer in front of Waitress
- Terminate HTTPS at the proxy
- Forward `X-Forwarded-Proto: https`
- Serve `/media/` from the proxy or move media uploads to object storage

If your proxy forwards `X-Forwarded-Proto`, keep `DJANGO_USE_X_FORWARDED_PROTO=1`.

Only keep HSTS preload and include-subdomains enabled if every subdomain on your domain is served over HTTPS.

## 6. Production safety checks

When to do this:
- Run this before going live
- Run it again after changing deployment or security settings
- Use it as a final verification step during future releases

```bash
python manage.py check --deploy
```

## Notes

- Static files are served by WhiteNoise after `collectstatic`
- Media files are not meant to be served by Django in production
- `DJANGO_ADMIN_URL` lets you move the admin away from `/admin/`

## Quick Order

For first deployment:
1. Install dependencies
2. Configure `.env`
3. Run `migrate`
4. Run `collectstatic`
5. Create the first superuser
6. Start Waitress
7. Put the app behind HTTPS
8. Run `check --deploy`

For later code updates:
1. Pull the new code
2. Install dependencies if `requirements.txt` changed
3. Run `migrate` if migrations changed
4. Run `collectstatic` if static files changed
5. Restart Waitress
6. Run `check --deploy` if security or deployment settings changed
