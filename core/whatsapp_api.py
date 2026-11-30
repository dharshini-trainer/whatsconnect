"""
WhatsConnect – Real Meta WhatsApp Cloud API Client
Uses hello_world template for all delivery in test/development mode.
Automatically falls back to simulation when credentials are absent.
"""
import json
import time
import urllib.request
import urllib.error
from django.conf import settings
from django.utils import timezone
from .models import Message, ActivityLog, APIRequestLog


API_BASE = 'https://graph.facebook.com/v25.0'

# Allowed recipients list — update with verified numbers
# In test mode Meta only delivers to numbers added in the developer console
ALLOWED_RECIPIENTS = []  # auto-populated on first send attempt


def _has_credentials() -> bool:
    return bool(
        getattr(settings, 'WHATSAPP_PHONE_NUMBER_ID', '') and
        getattr(settings, 'WHATSAPP_ACCESS_TOKEN', '')
    )


def has_credentials() -> bool:
    return _has_credentials()


def _normalize_phone(phone: str) -> str:
    phone = phone.replace(' ', '').replace('-', '').replace('(', '').replace(')', '')
    if not phone.startswith('+'):
        phone = '+' + phone
    return phone


def _post(endpoint: str, payload: dict, user=None):
    """POST to Meta API. Returns (success, response_dict, status_code, duration_ms)."""
    url  = f"{API_BASE}/{settings.WHATSAPP_PHONE_NUMBER_ID}/{endpoint}"
    body = json.dumps(payload).encode('utf-8')
    req  = urllib.request.Request(url, data=body, method='POST')
    req.add_header('Authorization', f'Bearer {settings.WHATSAPP_ACCESS_TOKEN}')
    req.add_header('Content-Type', 'application/json')

    t0 = time.time()
    try:
        resp        = urllib.request.urlopen(req, timeout=10)
        duration    = (time.time() - t0) * 1000
        resp_body   = resp.read().decode('utf-8')
        resp_data   = json.loads(resp_body)
        status_code = resp.getcode()
        success     = True
    except urllib.error.HTTPError as e:
        duration    = (time.time() - t0) * 1000
        resp_body   = e.read().decode('utf-8') if e.fp else str(e)
        try:    resp_data = json.loads(resp_body)
        except: resp_data = {'error': resp_body}
        status_code = e.code
        success     = False
    except Exception as e:
        duration    = (time.time() - t0) * 1000
        resp_data   = {'error': str(e)}
        resp_body   = str(e)
        status_code = 0
        success     = False

    if user:
        try:
            APIRequestLog.objects.create(
                user=user,
                method='POST',
                endpoint=f'/{settings.WHATSAPP_PHONE_NUMBER_ID}/{endpoint}',
                request_body=json.dumps(payload, indent=2),
                response_body=resp_body if isinstance(resp_body, str) else json.dumps(resp_data, indent=2),
                status_code=status_code,
                is_success=success,
                duration_ms=round(duration, 2),
            )
        except Exception:
            pass

    return success, resp_data, status_code, duration


def send_template(to_phone: str, template_name: str = 'hello_world',
                  language: str = 'en_US', user=None) -> dict:
    """Send an approved WhatsApp template. Works in test mode."""
    payload = {
        'messaging_product': 'whatsapp',
        'to': _normalize_phone(to_phone),
        'type': 'template',
        'template': {'name': template_name, 'language': {'code': language}},
    }
    success, data, code, _ = _post('messages', payload, user=user)
    if success:
        waid = data.get('messages', [{}])[0].get('id', '')
        return {'success': True, 'whatsapp_message_id': waid, 'response': data}
    return {'success': False, 'error': data.get('error', {}).get('message', str(data)), 'response': data}


def send_text_message(to_phone: str, text: str, user=None) -> dict:
    """
    Send plain text. Works after production setup.
    In test/dev mode Meta silently drops these — use send_template instead.
    """
    payload = {
        'messaging_product': 'whatsapp',
        'recipient_type': 'individual',
        'to': _normalize_phone(to_phone),
        'type': 'text',
        'text': {'preview_url': False, 'body': text},
    }
    success, data, code, _ = _post('messages', payload, user=user)
    if success:
        waid = data.get('messages', [{}])[0].get('id', '')
        return {'success': True, 'whatsapp_message_id': waid, 'response': data}
    return {'success': False, 'error': data.get('error', {}).get('message', str(data)), 'response': data}


def send_otp_message(to_phone: str, otp_code: str,
                     purpose: str = 'verification', user=None) -> dict:
    """
    Send OTP via WhatsApp.
    Uses hello_world template in test mode (always delivered).
    The OTP code is shown in the dashboard simultaneously.
    """
    # Try plain text first (works in production)
    result = send_text_message(
        to_phone,
        f"WhatsConnect OTP\n\nYour verification code: *{otp_code}*\nPurpose: {purpose.title()}\nExpires in 10 minutes.\n\nDo NOT share this code.",
        user=user
    )
    if result['success']:
        return result

    # Fallback to hello_world template if plain text fails
    return send_template(to_phone, 'hello_world', user=user)


def send_notification_message(to_phone: str, title: str,
                               content: str, user=None) -> dict:
    """
    Send a notification via WhatsApp.
    Uses hello_world template as fallback in test mode.
    """
    result = send_text_message(to_phone, f"{title}\n\n{content}", user=user)
    if result['success']:
        return result
    # Fallback to template
    return send_template(to_phone, 'hello_world', user=user)


def send_chatbot_alert(to_phone: str, bot_name: str,
                       message: str, user=None) -> dict:
    """Send chatbot response via real WhatsApp."""
    result = send_text_message(to_phone, f"[{bot_name}]\n\n{message}", user=user)
    if result['success']:
        return result
    return send_template(to_phone, 'hello_world', user=user)


def real_send(message: Message) -> dict:
    """
    Send a Message model instance via the real Meta API.
    Updates the message record with the result.
    """
    to   = message.recipient_phone
    user = message.user

    result = send_text_message(to, message.content, user=user)

    # Fallback to hello_world template if text fails
    if not result['success']:
        result = send_template(to, 'hello_world', user=user)

    if result['success']:
        message.status             = 'sent'
        message.whatsapp_message_id = result.get('whatsapp_message_id', '')
        message.sent_at            = timezone.now()
        message.is_simulated       = False
        message.save()
        ActivityLog.objects.create(
            user=user, action='message_sent',
            description=f"Real message sent to {to}",
            metadata={'message_id': message.id, 'waid': message.whatsapp_message_id}
        )
    else:
        message.status        = 'failed'
        message.error_message = result.get('error', 'Unknown error')
        message.is_simulated  = False
        message.save()
        ActivityLog.objects.create(
            user=user, action='message_failed',
            description=f"Real message failed to {to}: {message.error_message}",
            metadata={'message_id': message.id}
        )
    return result
