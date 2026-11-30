"""
Manage WhatsApp test recipient numbers.
In Meta test mode only verified recipients receive messages.
"""
import json
import urllib.request
import urllib.error
from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.conf import settings
from core.whatsapp_api import has_credentials, send_template, _normalize_phone
from core.models import ActivityLog


@login_required
def recipient_list_view(request):
    """Show and manage allowed WhatsApp recipient numbers."""
    recipients = request.session.get('wa_recipients', [])

    # Try to fetch from Meta API
    meta_recipients = []
    error_msg       = None

    if has_credentials():
        phone_id = settings.WHATSAPP_PHONE_NUMBER_ID
        token    = settings.WHATSAPP_ACCESS_TOKEN
        url = f"https://graph.facebook.com/v25.0/{phone_id}/phone_numbers?access_token={token}"
        try:
            r    = urllib.request.urlopen(url, timeout=8)
            data = json.loads(r.read().decode())
            meta_recipients = data.get('data', [])
        except Exception as e:
            error_msg = str(e)

    context = {
        'page_title':       'WhatsApp Recipients',
        'recipients':       recipients,
        'meta_recipients':  meta_recipients,
        'has_credentials':  has_credentials(),
        'error_msg':        error_msg,
        'phone_number_id':  getattr(settings, 'WHATSAPP_PHONE_NUMBER_ID', ''),
        'test_url': (
            f"https://developers.facebook.com/apps/"
            f"{getattr(settings, 'WHATSAPP_BUSINESS_ACCOUNT_ID', '')}"
            f"/whatsapp-business/wa-dev-console/"
        ),
    }
    return render(request, 'recipients/recipient_list.html', context)


@login_required
def add_recipient_view(request):
    """Add a phone number to the local session list and send a test hello_world."""
    if request.method == 'POST':
        phone = request.POST.get('phone', '').strip()
        if not phone:
            messages.error(request, 'Phone number is required.')
            return redirect('recipient_list')

        phone = _normalize_phone(phone)

        # Store in session
        recipients = request.session.get('wa_recipients', [])
        if phone not in recipients:
            recipients.append(phone)
            request.session['wa_recipients'] = recipients
            request.session.modified = True

        # Send hello_world to verify delivery
        if has_credentials():
            result = send_template(phone, 'hello_world', user=request.user)
            if result['success']:
                messages.success(
                    request,
                    f'✅ {phone} added! A WhatsApp hello_world message was sent. '
                    f'If the number is verified on Meta, it will arrive now.'
                )
                ActivityLog.objects.create(
                    user=request.user,
                    action='message_sent',
                    description=f'Test hello_world sent to new recipient {phone}',
                )
            else:
                err = result.get('error', 'Unknown error')
                if 'not in allowed list' in err.lower():
                    messages.warning(
                        request,
                        f'⚠️ {phone} saved locally. '
                        f'But Meta says this number is not in your allowed list. '
                        f'Go to Meta Developer Console → WhatsApp → API Setup → Add {phone} as recipient → verify OTP.'
                    )
                else:
                    messages.error(request, f'❌ Send failed: {err}')
        else:
            messages.warning(request, f'{phone} added. Configure API credentials to send real messages.')

    return redirect('recipient_list')


@login_required
def remove_recipient_view(request):
    if request.method == 'POST':
        phone      = request.POST.get('phone', '')
        recipients = request.session.get('wa_recipients', [])
        if phone in recipients:
            recipients.remove(phone)
            request.session['wa_recipients'] = recipients
            request.session.modified = True
            messages.success(request, f'{phone} removed.')
    return redirect('recipient_list')


@login_required
def test_recipient_view(request):
    """Send a hello_world template to a specific recipient to test delivery."""
    if request.method == 'POST':
        phone = request.POST.get('phone', '').strip()
        if not phone:
            messages.error(request, 'Phone number required.')
            return redirect('recipient_list')

        phone = _normalize_phone(phone)

        if not has_credentials():
            messages.error(request, 'API credentials not configured.')
            return redirect('recipient_list')

        result = send_template(phone, 'hello_world', user=request.user)
        if result['success']:
            messages.success(request, f'✅ hello_world template sent to {phone}! Check WhatsApp now.')
        else:
            err = result.get('error', '')
            if 'not in allowed list' in err.lower():
                messages.error(
                    request,
                    f'❌ {phone} is not in Meta\'s allowed recipient list. '
                    f'Add it at: developers.facebook.com → Your App → WhatsApp → API Setup → To: → Add phone number.'
                )
            else:
                messages.error(request, f'❌ Failed: {err}')

    return redirect('recipient_list')
