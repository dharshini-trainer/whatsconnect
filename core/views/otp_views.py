from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone
from datetime import timedelta
from core.models import OTPRequest, ActivityLog
from core.forms import OTPSendForm, OTPVerifyForm
from core.whatsapp_api import has_credentials, send_otp_message


@login_required
def otp_list_view(request):
    otps = OTPRequest.objects.filter(user=request.user).order_by('-created_at')
    send_form = OTPSendForm()
    verify_form = OTPVerifyForm()

    stats = {
        'total': otps.count(),
        'pending': otps.filter(status='pending').count(),
        'verified': otps.filter(status='verified').count(),
        'expired': otps.filter(status='expired').count(),
        'failed': otps.filter(status='failed').count(),
    }

    # Auto-expire overdue OTPs
    expired_qs = OTPRequest.objects.filter(user=request.user, status='pending', expires_at__lt=timezone.now())
    expired_qs.update(status='expired')

    context = {
        'page_title': 'OTP Management',
        'otps': otps[:50],
        'send_form': send_form,
        'verify_form': verify_form,
        'stats': stats,
    }
    return render(request, 'otp/otp_list.html', context)


@login_required
def otp_send_view(request):
    if request.method == 'POST':
        form = OTPSendForm(request.POST)
        if form.is_valid():
            phone = form.cleaned_data['phone']
            purpose = form.cleaned_data['purpose']
            expiry = form.cleaned_data['expiry_minutes']

            code = OTPRequest.generate_otp()
            otp = OTPRequest.objects.create(
                user=request.user,
                phone=phone,
                otp_code=code,
                purpose=purpose,
                expires_at=timezone.now() + timedelta(minutes=expiry),
                is_simulated=not has_credentials(),
            )
            ActivityLog.objects.create(
                user=request.user, action='otp_sent',
                description=f'OTP sent to {phone} for {purpose}',
                metadata={'otp_id': otp.id, 'simulated': not has_credentials()}
            )

            if has_credentials():
                result = send_otp_message(phone, code, purpose, user=request.user)
                if result['success']:
                    messages.success(request, f'OTP sent to {phone} via real WhatsApp. Expires in {expiry} min.')
                else:
                    messages.error(request, f'WhatsApp delivery failed: {result["error"]}. OTP ID: #{otp.id}')
            else:
                messages.success(
                    request,
                    f'OTP generated for {phone} (demo mode). Code: {code} — expires in {expiry} min. OTP ID: #{otp.id}'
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
            code = form.cleaned_data['otp_code']
            otp = get_object_or_404(OTPRequest, pk=otp_id, user=request.user)
            success, message = otp.verify(code)
            if success:
                ActivityLog.objects.create(
                    user=request.user, action='otp_verified',
                    description=f'OTP #{otp.id} verified for {otp.phone}'
                )
                messages.success(request, message)
            else:
                messages.error(request, message)
        else:
            messages.error(request, 'Invalid verification form.')
    return redirect('otp_list')


@login_required
def otp_resend_view(request, pk):
    original = get_object_or_404(OTPRequest, pk=pk, user=request.user)
    if original.status not in ('expired', 'failed'):
        messages.warning(request, 'Only expired or failed OTPs can be resent.')
        return redirect('otp_list')

    code = OTPRequest.generate_otp()
    new_otp = OTPRequest.objects.create(
        user=request.user,
        phone=original.phone,
        otp_code=code,
        purpose=original.purpose,
        expires_at=timezone.now() + timedelta(minutes=10),
        is_simulated=not has_credentials(),
    )
    ActivityLog.objects.create(
        user=request.user, action='otp_sent',
        description=f'OTP resent to {new_otp.phone}',
        metadata={'otp_id': new_otp.id}
    )
    if has_credentials():
        result = send_otp_message(new_otp.phone, code, new_otp.purpose, user=request.user)
        if result['success']:
            messages.success(request, f'New OTP sent to {new_otp.phone} via real WhatsApp. ID: #{new_otp.id}')
        else:
            messages.error(request, f'WhatsApp delivery failed: {result["error"]}. OTP ID: #{new_otp.id}')
    else:
        messages.success(request, f'New OTP sent to {new_otp.phone} (demo). Code: {code}. ID: #{new_otp.id}')
    return redirect('otp_list')
