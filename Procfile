release: python manage.py migrate --noinput
web: gunicorn tpm_api.wsgi:application --bind 0.0.0.0:$PORT --workers 2 --timeout 60
