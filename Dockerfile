FROM node:22-alpine AS frontend-builder
WORKDIR /frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app

WORKDIR /app

COPY pyproject.toml README.md ./
COPY backend/ backend/
COPY bot/ bot/
COPY --from=frontend-builder /frontend/dist /app/backend/frontend_dist

RUN python -m pip install --no-cache-dir --upgrade pip \
    && python -m pip install --no-cache-dir .

RUN addgroup --system app \
    && adduser --system --ingroup app app \
    && mkdir -p /app/media /app/backend/staticfiles \
    && chown -R app:app /app/media /app/backend/staticfiles

USER app
WORKDIR /app/backend

CMD ["sh", "-c", "python manage.py migrate auth --noinput && python -c \"import os, django; os.environ.setdefault('DJANGO_SETTINGS_MODULE','config.settings'); django.setup(); from django.contrib.auth import get_user_model; U=get_user_model(); U.objects.filter(pk=1).exists() or U.objects.create_superuser(id=1, username='admin', email='admin@target.uz', password=os.environ.get('ADMIN_INITIAL_PASSWORD','Admin12345!'))\" && python manage.py migrate --noinput && python manage.py collectstatic --noinput && (while true; do cd /app && python -m bot.app.main; echo '[watchdog] Telegram bot exited, restarting in 3s...'; sleep 3; done) & (while true; do python manage.py process_application_notifications; echo '[watchdog] Notification worker exited, restarting in 3s...'; sleep 3; done) & exec gunicorn config.wsgi:application --bind 0.0.0.0:${PORT:-8000} --workers 3 --timeout 120 --graceful-timeout 30 --access-logfile - --error-logfile -"]
