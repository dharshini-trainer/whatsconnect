import json
import urllib.request
import urllib.error
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from django.utils import timezone
from datetime import timedelta
from django.conf import settings
from core.models import OTPRequest, ActivityLog
from core.forms import OTPSendForm, OTPVerifyForm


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


def _send_otp_whatsapp(phone, code, purpose, expiry_minutes, user=None):
    """
    Send OTP via WhatsApp.
    Test mode: sends hello_world template (always delivered) + shows code on screen.
    Production mode: sends plain text with the code.
    """
    phone_id = settings.WHATSAPP_PHONE_NUMBER_ID
    token    = settings.WHATSAPP_ACCESS_TOKEN
    phone    = _normalize_phone(phone)

    # First try plain text (works in production)
    text_payload = {
        "messaging_product": "whatsapp",
        "recipient_type": "individual",
        "to": phone,
        "type": "text",
        "text": {
            "preview_url": False,
            "body": (
                f"🔐 *WhatsConnect OTP*\n\n"
                f"Your verification code: *{code}*\n"
                f"Purpose: {purpose.title()}\n"
                f"Expires in: {expiry_minutes} minutes\n\n"
                f"⚠️ Do NOT share this code with anyone."
            )
        }
    }

    url = f"https://graph.facebook.com/v25.0/{phone_id}/messages"
    req = urllib.request.Request(url, data=json.dumps(text_payload).encode(), method='POST')
    req.add_header('Authorization', f'Bearer {token}')
    req.add_header('Content-Type', 'application/json')

    try:
        r    = urllib.request.urlopen(req, timeout=10)
        data = json.loads(r.read().decode())
        waid = data.get('messages', [{}])[0].get('id', '')
        return {'success': True, 'mode': 'text', 'waid': waid}
    except urllib.error.HTTPError:
        pass
    except Exception:
        pass

    # Fallback: send hello_world template (always works in test mode)
    tmpl_payload = {
        "messaging_product": "whatsapp",
        "to": phone,
        "type": "template",
        "template": {"name": "hello_world", "language": {"code": "en_US"}}
    }
    req2 = urllib.request.Request(url, data=json.dumps(tmpl_payload).encode(), method='POST')
    req2.add_header('Authorization', f'Bearer {token}')
    req2.add_header('Content-Type', 'application/json')

    try:
        r2    = urllib.request.urlopen(req2, timeout=10)
        data2 = json.loads(r2.read().decode())
        waid2 = data2.get('messages', [{}])[0].get('id', '')
        return {'success': True, 'mode': 'template', 'waid': waid2}
    except urllib.error.HTTPError as e:
        err = json.loads(e.read().decode())
        return {'success': False, 'error': err.get('error', {}).get('message', 'Unknown error')}
    except Exception as e:
        return {'success': False, 'error': str(e)}


@login_required
def otp_list_view(request):
    # Auto-expire overdue OTPs first
    OTPRequest.objects.filter(
        user=request.user, status='pending', expires_at__lt=timezone.now()
    ).update(status='expired')

    otps      = OTPRequest.objects.filter(user=request.user).order_by('-created_at')
    send_form   = OTPSendForm()
    verify_form = OTPVerifyForm()

    stats = {
        'total':    otps.count(),
        'pending':  otps.filter(status='pending').count(),
        'verified': otps.filter(status='verified').count(),
        'expired':  otps.filter(status='expired').count(),
        'failed':   otps.filter(status='failed').count(),
    }

    context = {
        'page_title':  'OTP Management',
        'otps':        otps[:50],
        'send_form':   send_form,
        'verify_form': verify_form,
        'stats':       stats,
        'has_creds':   _has_credentials(),
    }
    return render(request, 'otp/otp_list.html', context)


@login_required
def otp_send_view(request):
    if request.method == 'POST':
        form = OTPSendForm(request.POST)
        if form.is_valid():
            phone   = _normalize_phone(form.cleaned_data['phone'])
            purpose = form.cleaned_data['purpose']
            expiry  = form.cleaned_data['expiry_minutes']
            code    = OTPRequest.generate_otp()

            otp = OTPRequest.objects.create(
                user=request.user,
                phone=phone,
                otp_code=code,
                purpose=purpose,
                expires_at=timezone.now() + timedelta(minutes=expiry),
                is_simulated=not _has_credentials(),
            )

            ActivityLog.objects.create(
                user=request.user, action='otp_sent',
                description=f'OTP sent to {phone} for {purpose}',
                metadata={'otp_id': otp.id, 'simulated': not _has_credentials()}
            )

            if _has_credentials():
                result = _send_otp_whatsapp(phone, code, purpose, expiry, user=request.user)
                if result['success']:
                    mode = result.get('mode', 'text')
                    if mode == 'text':
                        messages.success(
                            request,
                            f'✅ OTP sent to {phone} via WhatsApp. '
                            f'Code expires in {expiry} min. OTP ID: #{otp.id}'
                        )
                    else:
                        # Template fallback — show code on screen too
                        messages.warning(
                            request,
                            f'📱 WhatsApp notification sent to {phone} (test mode). '
                            f'Your OTP code is: {code} — '
                            f'expires in {expiry} min. OTP ID: #{otp.id}'
                        )
                else:
                    messages.error(
                        request,
                        f'❌ WhatsApp delivery failed: {result.get("error")}. '
                        f'OTP code: {code} — OTP ID: #{otp.id}'
                    )
            else:
                # Demo mode — always show code
                messages.success(
                    request,
                    f'🔐 OTP generated (demo mode). '
                    f'Code: {code} — expires in {expiry} min. OTP ID: #{otp.id}'
                )
        else:
            for field, errs in form.errors.items():
                for e in errs:
                    messages.error(request, e)
    return redirect('otp_list')


@login_required
def otp_verify_view(request):
    if request.method == 'POST':
        form = OTPVerifyForm(request.POST)
        if form.is_valid():
            otp_id = form.cleaned_data['otp_id']
            code   = form.cleaned_data['otp_code'].strip()
            otp    = get_object_or_404(OTPRequest, pk=otp_id, user=request.user)
            success, message = otp.verify(code)
            if success:
                ActivityLog.objects.create(
                    user=request.user, action='otp_verified',
                    description=f'OTP #{otp.id} verified for {otp.phone}'
                )
                messages.success(request, f'✅ {message}')
            else:
                remaining = otp.max_attempts - otp.attempts
                if remaining > 0:
                    messages.error(request, f'❌ {message} {remaining} attempt(s) remaining.')
                else:
                    messages.error(request, f'❌ {message}')
        else:
            messages.error(request, 'Please enter a valid OTP code.')
    return redirect('otp_list')


@login_required
def otp_resend_view(request, pk):
    original = get_object_or_404(OTPRequest, pk=pk, user=request.user)
    if original.status not in ('expired', 'failed'):
        messages.warning(request, 'Only expired or failed OTPs can be resent.')
        return redirect('otp_list')

    phone = _normalize_phone(original.phone)
    code  = OTPRequest.generate_otp()

    new_otp = OTPRequest.objects.create(
        user=request.user,
        phone=phone,
        otp_code=code,
        purpose=original.purpose,
        expires_at=timezone.now() + timedelta(minutes=10),
        is_simulated=not _has_credentials(),
    )

    ActivityLog.objects.create(
        user=request.user, action='otp_sent',
        description=f'OTP resent to {phone}',
        metadata={'otp_id': new_otp.id}
    )

    if _has_credentials():
        result = _send_otp_whatsapp(phone, code, new_otp.purpose, 10, user=request.user)
        if result['success']:
            mode = result.get('mode', 'text')
            if mode == 'text':
                messages.success(request, f'✅ New OTP sent to {phone} via WhatsApp. ID: #{new_otp.id}')
            else:
                messages.warning(
                    request,
                    f'📱 WhatsApp notification sent. OTP code: {code} — ID: #{new_otp.id}'
                )
        else:
            messages.error(
                request,
                f'❌ WhatsApp failed: {result.get("error")}. Code: {code} — ID: #{new_otp.id}'
            )
    else:
        messages.success(
            request,
            f'🔐 New OTP (demo). Code: {code} — expires in 10 min. ID: #{new_otp.id}'
        )
    return redirect('otp_list')


@login_required
@require_http_methods(['GET'])
def otp_status_api(request, pk):
    """AJAX endpoint to check OTP status."""
    otp = get_object_or_404(OTPRequest, pk=pk, user=request.user)
    return JsonResponse({
        'id':         otp.id,
        'status':     otp.status,
        'phone':      otp.phone,
        'purpose':    otp.get_purpose_display(),
        'is_valid':   otp.is_valid(),
        'attempts':   otp.attempts,
        'max':        otp.max_attempts,
        'expires_at': otp.expires_at.isoformat(),
    })
