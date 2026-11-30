#!/usr/bin/env bash
set -o errexit

pip install -r requirements.txt
python manage.py collectstatic --no-input
python manage.py migrate

# Auto-create superuser on first deploy
python manage.py shell << 'EOF'
from django.contrib.auth.models import User
if not User.objects.filter(username='admin').exists():
    u = User.objects.create_superuser('admin', 'admin@whatsconnect.com', 'Admin@1234')
    print(f'Superuser created: admin / Admin@1234')
else:
    print('Superuser already exists.')
EOF

# Seed demo data for admin
python manage.py seed_demo --username admin --contacts 35 --messages 80
