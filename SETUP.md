# WhatsConnect – Setup & Run Guide

## Prerequisites
- Python 3.10+ installed and on PATH
- VS Code (optional but recommended)
- Windows CMD or PowerShell

---

## 1. Install dependencies

Open a terminal inside the `whatsconnect` folder and run:

```cmd
pip install -r requirements.txt
```

---

## 2. Apply database migrations

```cmd
python manage.py migrate
```

---

## 3. Create a superuser (admin account)

```cmd
python manage.py createsuperuser
```

Enter a username, email, and password when prompted.

---

## 4. Seed demo data (optional but recommended)

```cmd
python manage.py seed_demo --username YOUR_USERNAME --contacts 35 --messages 80
```

This creates 35 sample contacts, 80 messages, templates, OTPs, and notifications so the
dashboard displays charts and data immediately.

---

## 5. Start the development server

```cmd
python manage.py runserver
```

Then open your browser at: **http://127.0.0.1:8000/**

You will be redirected to the login page. Sign in with the superuser account you created.

---

## Default Superuser (auto-created if you ran the project already)

| Field    | Value                    |
|----------|--------------------------|
| Username | admin                    |
| Password | Admin@1234               |
| Email    | admin@whatsconnect.com   |

---

## Available URLs

| URL                             | Description                        |
|---------------------------------|------------------------------------|
| http://127.0.0.1:8000/          | Redirects to dashboard             |
| http://127.0.0.1:8000/auth/login/   | Login page                    |
| http://127.0.0.1:8000/auth/register/ | Registration                 |
| http://127.0.0.1:8000/dashboard/ | Main dashboard                    |
| http://127.0.0.1:8000/contacts/ | Contact management                 |
| http://127.0.0.1:8000/messages/ | Message management                 |
| http://127.0.0.1:8000/templates/ | Message templates                 |
| http://127.0.0.1:8000/chatbot/  | Chatbot manager                    |
| http://127.0.0.1:8000/otp/      | OTP management                     |
| http://127.0.0.1:8000/notifications/ | Notifications                 |
| http://127.0.0.1:8000/analytics/ | Analytics & charts                |
| http://127.0.0.1:8000/api-integration/ | API config & logs           |
| http://127.0.0.1:8000/api/v1/   | DRF REST API browser               |
| http://127.0.0.1:8000/admin/    | Django admin panel                 |

---

## REST API Quick Reference

### Authentication
All API endpoints require session auth (browser) or token auth.

Get a token:
```http
POST /api/v1/auth/login/
```

### Send a Message
```http
POST /api/v1/messages/send/
Content-Type: application/json

{
  "recipient_phone": "+1234567890",
  "recipient_name": "John Doe",
  "message_type": "text",
  "content": "Hello from WhatsConnect!"
}
```

### Generate OTP
```http
POST /api/v1/otp/generate/
Content-Type: application/json

{
  "phone": "+1234567890",
  "purpose": "verification",
  "expiry_minutes": 10
}
```

### Verify OTP
```http
POST /api/v1/otp/verify/
Content-Type: application/json

{
  "otp_id": 1,
  "otp_code": "482910"
}
```

### Query Chatbot
```http
POST /api/v1/chatbot/query/
Content-Type: application/json

{
  "chatbot_id": 1,
  "message": "hi"
}
```

### Analytics
```http
GET /api/v1/analytics/?period=30
```

---

## Optional: Real WhatsApp Cloud API

Edit the `.env` file and add your Meta credentials:

```env
WHATSAPP_PHONE_NUMBER_ID=your_phone_number_id
WHATSAPP_BUSINESS_ACCOUNT_ID=your_waba_id
WHATSAPP_ACCESS_TOKEN=your_access_token
WHATSAPP_VERIFY_TOKEN=your_webhook_verify_token
```

Then go to **API Integration** in the dashboard and click **Test Connection**.

> Note: Real WhatsApp messaging via the Meta Cloud API may require Meta Business verification
> and is subject to Meta's pricing and usage policies. The app works fully in simulation
> mode without any credentials.

---

## Project Structure

```
whatsconnect/
├── core/                        # Main Django app
│   ├── management/commands/     # seed_demo command
│   ├── views/                   # View modules per feature
│   │   ├── auth_views.py
│   │   ├── dashboard_views.py
│   │   ├── contact_views.py
│   │   ├── message_views.py
│   │   ├── otp_views.py
│   │   ├── chatbot_views.py
│   │   ├── notification_views.py
│   │   ├── analytics_views.py
│   │   ├── api_config_views.py
│   │   └── api_views.py         # DRF ViewSets
│   ├── models.py                # All 14 database models
│   ├── forms.py                 # All Django forms
│   ├── serializers.py           # DRF serializers
│   ├── simulation.py            # Message simulation engine
│   ├── signals.py               # Auto-create profile/chatbot
│   └── urls.py                  # All URL patterns
├── templates/                   # HTML templates
│   ├── base.html                # Layout with sidebar
│   ├── auth/                    # Login, register, profile
│   ├── dashboard/
│   ├── contacts/
│   ├── messages/
│   ├── otp/
│   ├── chatbot/
│   ├── notifications/
│   ├── analytics/
│   └── api_config/
├── static/
│   ├── css/main.css             # WhatsApp-inspired theme
│   └── js/main.js               # Sidebar, charts, chatbot
├── media/                       # Uploaded files
├── whatsconnect/
│   ├── settings.py
│   └── urls.py
├── .env                         # Environment variables
├── requirements.txt
└── SETUP.md
```
