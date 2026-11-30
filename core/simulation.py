"""
WhatsConnect – Send Engine
Automatically uses the real Meta WhatsApp Cloud API when credentials are
present in .env, otherwise falls back to local simulation.
"""
import random
import time
from django.utils import timezone
from .models import Message, ActivityLog


def _use_real_api() -> bool:
    """Return True when real Meta credentials are configured."""
    try:
        from .whatsapp_api import has_credentials
        return has_credentials()
    except Exception:
        return False


def simulate_send(message: Message) -> dict:
    """
    Route to real API or simulation based on credential availability.
    This is the single entry point called by all views.
    """
    if _use_real_api():
        from .whatsapp_api import real_send
        return real_send(message)
    return _simulate_locally(message)


def _simulate_locally(message: Message) -> dict:
    """Local simulation — no network calls, ~92% success rate."""
    time.sleep(0.05)

    if random.random() < 0.92:
        fake_waid = f"wamid.SIM{''.join([str(random.randint(0,9)) for _ in range(20)])}"
        message.status = 'sent'
        message.whatsapp_message_id = fake_waid
        message.sent_at = timezone.now()
        message.is_simulated = True

        if random.random() < 0.85:
            message.status = 'delivered'
            message.delivered_at = timezone.now()

        message.save()
        ActivityLog.objects.create(
            user=message.user,
            action='message_sent',
            description=f"Simulated message sent to {message.recipient_phone}",
            metadata={'message_id': message.id, 'simulated': True}
        )
        return {'success': True, 'message_id': fake_waid, 'status': message.status}

    else:
        errors = [
            'Recipient phone number not registered on WhatsApp.',
            'Message delivery timed out.',
            'Recipient has blocked the sender.',
            'Network error during delivery.',
            'Rate limit exceeded. Please retry later.',
        ]
        error = random.choice(errors)
        message.status = 'failed'
        message.error_message = error
        message.is_simulated = True
        message.save()
        ActivityLog.objects.create(
            user=message.user,
            action='message_failed',
            description=f"Simulated failure to {message.recipient_phone}: {error}",
            metadata={'message_id': message.id, 'error': error}
        )
        return {'success': False, 'error': error, 'status': 'failed'}


def simulate_bulk_send(messages: list) -> dict:
    """Send multiple messages — real or simulated depending on credentials."""
    results = {'sent': 0, 'delivered': 0, 'failed': 0, 'total': len(messages)}
    for msg in messages:
        result = simulate_send(msg)
        if result['success']:
            results['sent'] += 1
            if result.get('status') == 'delivered':
                results['delivered'] += 1
        else:
            results['failed'] += 1
    return results


def simulate_webhook_event(event_type: str, phone: str) -> dict:
    """Generate a fake webhook payload for demonstration."""
    payloads = {
        'message_received': {
            'object': 'whatsapp_business_account',
            'entry': [{
                'id': 'WHATSAPP_BUSINESS_ACCOUNT_ID',
                'changes': [{
                    'value': {
                        'messaging_product': 'whatsapp',
                        'metadata': {'display_phone_number': '15550123456', 'phone_number_id': 'PHONE_NUMBER_ID'},
                        'messages': [{
                            'from': phone,
                            'id': f'wamid.SIM{random.randint(100000, 999999)}',
                            'timestamp': str(int(timezone.now().timestamp())),
                            'type': 'text',
                            'text': {'body': 'Hello, I need help!'}
                        }]
                    },
                    'field': 'messages'
                }]
            }]
        },
        'message_delivered': {
            'object': 'whatsapp_business_account',
            'entry': [{
                'id': 'WHATSAPP_BUSINESS_ACCOUNT_ID',
                'changes': [{
                    'value': {
                        'statuses': [{
                            'id': f'wamid.SIM{random.randint(100000, 999999)}',
                            'recipient_id': phone,
                            'status': 'delivered',
                            'timestamp': str(int(timezone.now().timestamp())),
                        }]
                    },
                    'field': 'messages'
                }]
            }]
        },
        'message_read': {
            'object': 'whatsapp_business_account',
            'entry': [{
                'id': 'WHATSAPP_BUSINESS_ACCOUNT_ID',
                'changes': [{
                    'value': {
                        'statuses': [{
                            'id': f'wamid.SIM{random.randint(100000, 999999)}',
                            'recipient_id': phone,
                            'status': 'read',
                            'timestamp': str(int(timezone.now().timestamp())),
                        }]
                    },
                    'field': 'messages'
                }]
            }]
        },
    }
    return payloads.get(event_type, {})
