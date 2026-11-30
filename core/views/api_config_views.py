import json
import time
import random
import urllib.request
import urllib.error
from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from core.models import APIConfiguration, APIRequestLog, ActivityLog
from core.forms import APIConfigForm
from core.simulation import simulate_webhook_event


@login_required
def api_config_view(request):
    config, _ = APIConfiguration.objects.get_or_create(user=request.user)
    logs = APIRequestLog.objects.filter(user=request.user).order_by('-created_at')[:20]
    form = APIConfigForm(instance=config)

    context = {
        'page_title': 'API Integration',
        'config': config,
        'form': form,
        'logs': logs,
        'demo_mode': not config.has_credentials(),
    }
    return render(request, 'api_config/api_config.html', context)


@login_required
@require_http_methods(['POST'])
def api_config_save_view(request):
    config, _ = APIConfiguration.objects.get_or_create(user=request.user)
    form = APIConfigForm(request.POST, instance=config)
    if form.is_valid():
        cfg = form.save(commit=False)
        cfg.is_configured = bool(cfg.phone_number_id and cfg.access_token)
        cfg.save()
        ActivityLog.objects.create(
            user=request.user, action='api_connected',
            description='API configuration updated'
        )
        messages.success(request, 'API configuration saved.')
    else:
        for field, errs in form.errors.items():
            for e in errs:
                messages.error(request, e)
    return redirect('api_config')


@login_required
@require_http_methods(['POST'])
def api_test_connection_view(request):
    config, _ = APIConfiguration.objects.get_or_create(user=request.user)
    start = time.time()

    if config.has_credentials():
        # Real test call to Meta API
        try:
            url = f'https://graph.facebook.com/v18.0/{config.phone_number_id}?access_token={config.access_token}'
            req = urllib.request.urlopen(url, timeout=8)
            resp_body = req.read().decode()
            duration = (time.time() - start) * 1000
            status_code = req.getcode()
            is_success = status_code == 200
        except urllib.error.HTTPError as e:
            resp_body = e.read().decode() if e.fp else str(e)
            status_code = e.code
            is_success = False
            duration = (time.time() - start) * 1000
        except Exception as e:
            resp_body = str(e)
            status_code = 0
            is_success = False
            duration = (time.time() - start) * 1000
    else:
        # Simulate a successful test
        time.sleep(0.3)
        resp_body = json.dumps({
            'id': 'SIMULATED_PHONE_ID',
            'display_phone_number': '+1 555 0123',
            'verified_name': 'WhatsConnect Demo',
            'status': 'CONNECTED',
            'quality_rating': 'GREEN',
        }, indent=2)
        status_code = 200
        is_success = True
        duration = (time.time() - start) * 1000

    APIRequestLog.objects.create(
        user=request.user,
        method='GET',
        endpoint='/phone-number-id',
        response_body=resp_body,
        status_code=status_code,
        is_success=is_success,
        duration_ms=round(duration, 2),
    )

    if is_success:
        config.is_connected = True
        config.last_tested = timezone.now()
        config.save()
        messages.success(request, f'Connection {"test" if not config.has_credentials() else ""} successful! Status: {status_code}')
    else:
        config.is_connected = False
        config.save()
        messages.error(request, f'Connection failed: {resp_body[:200]}')

    return redirect('api_config')


@login_required
@require_http_methods(['POST'])
def webhook_simulate_view(request):
    event_type = request.POST.get('event_type', 'message_received')
    phone = request.POST.get('phone', '+15550000001')
    payload = simulate_webhook_event(event_type, phone)

    APIRequestLog.objects.create(
        user=request.user,
        method='POST',
        endpoint='/webhook/simulate',
        request_body=json.dumps({'event_type': event_type, 'phone': phone}, indent=2),
        response_body=json.dumps(payload, indent=2),
        status_code=200,
        is_success=True,
        duration_ms=random.uniform(10, 80),
    )
    messages.success(request, f'Webhook event "{event_type}" simulated.')
    return redirect('api_config')


@csrf_exempt
def webhook_receive_view(request):
    """Real Meta webhook endpoint (verify + receive)."""
    from django.conf import settings
    if request.method == 'GET':
        mode = request.GET.get('hub.mode')
        token = request.GET.get('hub.verify_token')
        challenge = request.GET.get('hub.challenge')
        if mode == 'subscribe' and token == settings.WHATSAPP_VERIFY_TOKEN:
            return JsonResponse(int(challenge), safe=False)
        return JsonResponse({'error': 'Verification failed'}, status=403)

    elif request.method == 'POST':
        # Log the incoming webhook (do not expose to unauthenticated callers)
        return JsonResponse({'status': 'ok'})
