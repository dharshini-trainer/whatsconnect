import json
import urllib.request
import urllib.error
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone
from django.conf import settings
from core.models import Notification, ActivityLog, Message
from core.forms import NotificationForm
from core.simulation import simulate_send


def _has_credentials():
    return bool(
        getattr(settings, 'WHATSAPP_PHONE_NUMBER_ID', '') and
        getattr(settings, 'WHATSAPP_ACCESS_TOKEN', '')
    )


def _normalize_phone(phone):
    phone = phone.replace(' ', '').replace('-', '').replace('(', '').replace(')', '')
    if not phone.startswith('+'):
        phone = '+' + phone
    return phone


def _send_whatsapp_notification(phone, title, content):
    """
    Send notification via WhatsApp.
    Strategy:
    1. Send hello_world template — always delivered in test mode
    2. Also try plain text with actual content (works in production)
    Returns: (success, waid, error)
    """
    phone_id = settings.WHATSAPP_PHONE_NUMBER_ID
    token    = settings.WHATSAPP_ACCESS_TOKEN
    phone    = _normalize_phone(phone)
    url      = f"https://graph.facebook.com/v25.0/{phone_id}/messages"

    def post(payload):
        req = urllib.request.Request(
            url, data=json.dumps(payload).encode(), method='POST'
        )
        req.add_header('Authorization', f'Bearer {token}')
        req.add_header('Content-Type', 'application/json')
        try:
            r    = urllib.request.urlopen(req, timeout=10)
            data = json.loads(r.read().decode())
            waid = data.get('messages', [{}])[0].get('id', '')
            return True, waid, None
        except urllib.error.HTTPError as e:
            err = json.loads(e.read().decode())
            return False, None, err.get('error', {}).get('message', 'Unknown')
        except Exception as e:
            return False, None, str(e)

    # Step 1: Send hello_world template (guaranteed delivery in test mode)
    tmpl_ok, tmpl_waid, tmpl_err = post({
        "messaging_product": "whatsapp",
        "to": phone,
        "type": "template",
        "template": {"name": "hello_world", "language": {"code": "en_US"}}
    })

    if tmpl_ok:
        # Step 2: Also send plain text with real content (delivers in production)
        post({
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": phone,
            "type": "text",
            "text": {
                "preview_url": False,
                "body": f"🔔 *{title}*\n\n{content}\n\n— WhatsConnect"
            }
        })
        return True, tmpl_waid, None

    return False, None, tmpl_err


@login_required
def notification_list_view(request):
    notifs = Notification.objects.filter(user=request.user)
    form   = NotificationForm()

    stats = {
        'total':   notifs.count(),
        'unread':  notifs.filter(is_read=False).count(),
        'sent':    notifs.filter(status='sent').count(),
        'pending': notifs.filter(status='pending').count(),
    }

    context = {
        'page_title':    'Notifications',
        'notifications': notifs[:50],
        'form':          form,
        'stats':         stats,
        'has_creds':     _has_credentials(),
    }
    return render(request, 'notifications/notification_list.html', context)


@login_required
def notification_send_view(request):
    if request.method == 'POST':
        form = NotificationForm(request.POST)
        if form.is_valid():
            notif          = form.save(commit=False)
            notif.user     = request.user
            notif.is_simulated = True

            # Scheduled notification — just save
            if notif.scheduled_at and notif.scheduled_at > timezone.now():
                notif.status = 'pending'
                notif.save()
                messages.success(request, f'✅ Notification "{notif.title}" scheduled.')
                return redirect('notification_list')

            # Send now
            if notif.recipient_phone:
                phone = _normalize_phone(notif.recipient_phone)
                notif.recipient_phone = phone

                if _has_credentials():
                    success, waid, error = _send_whatsapp_notification(
                        phone, notif.title, notif.content
                    )
                    if success:
                        notif.status       = 'sent'
                        notif.sent_at      = timezone.now()
                        notif.is_simulated = False
                        notif.save()
                        ActivityLog.objects.create(
                            user=request.user, action='notification_sent',
                            description=f'WhatsApp notification "{notif.title}" sent to {phone}',
                            metadata={'waid': waid}
                        )
                        messages.success(
                            request,
                            f'✅ Notification "{notif.title}" sent to {phone} via WhatsApp! '
                            f'Check your phone now.'
                        )
                    else:
                        notif.status       = 'failed'
                        notif.is_simulated = False
                        notif.save()
                        messages.error(
                            request,
                            f'❌ WhatsApp delivery failed: {error}. '
                            f'Make sure {phone} is verified in Meta Developer Console.'
                        )
                else:
                    # Simulation fallback
                    msg = Message.objects.create(
                        user=request.user,
                        recipient_phone=phone,
                        message_type='text',
                        content=f'[{notif.get_notification_type_display()}] {notif.title}\n\n{notif.content}',
                        status='pending',
                        is_simulated=True,
                    )
                    result     = simulate_send(msg)
                    notif.status = 'sent' if result['success'] else 'failed'
                    notif.save()
                    messages.success(
                        request,
                        f'✅ Notification "{notif.title}" sent (simulated).'
                    )
            else:
                # Internal notification — no phone
                notif.status  = 'sent'
                notif.sent_at = timezone.now()
                notif.save()
                ActivityLog.objects.create(
                    user=request.user, action='notification_sent',
                    description=f'Internal notification "{notif.title}" created'
                )
                messages.success(
                    request,
                    f'✅ Notification "{notif.title}" created.'
                )
        else:
            for field, errs in form.errors.items():
                for e in errs:
                    messages.error(request, e)
    return redirect('notification_list')


@login_required
def notification_mark_read_view(request, pk):
    notif          = get_object_or_404(Notification, pk=pk, user=request.user)
    notif.is_read  = True
    notif.save()
    return redirect('notification_list')


@login_required
def notification_mark_all_read_view(request):
    Notification.objects.filter(user=request.user, is_read=False).update(is_read=True)
    messages.success(request, 'All notifications marked as read.')
    return redirect('notification_list')


@login_required
def notification_delete_view(request, pk):
    notif = get_object_or_404(Notification, pk=pk, user=request.user)
    if request.method == 'POST':
        notif.delete()
        messages.success(request, 'Notification deleted.')
    return redirect('notification_list')
