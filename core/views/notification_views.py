from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone
from core.models import Notification, ActivityLog
from core.forms import NotificationForm
from core.simulation import simulate_send
from core.models import Message
from core.whatsapp_api import has_credentials, send_notification_message


@login_required
def notification_list_view(request):
    notifs = Notification.objects.filter(user=request.user)
    form = NotificationForm()

    stats = {
        'total': notifs.count(),
        'unread': notifs.filter(is_read=False).count(),
        'sent': notifs.filter(status='sent').count(),
        'pending': notifs.filter(status='pending').count(),
    }

    context = {
        'page_title': 'Notifications',
        'notifications': notifs[:50],
        'form': form,
        'stats': stats,
    }
    return render(request, 'notifications/notification_list.html', context)


@login_required
def notification_send_view(request):
    if request.method == 'POST':
        form = NotificationForm(request.POST)
        if form.is_valid():
            notif = form.save(commit=False)
            notif.user = request.user
            notif.is_simulated = True

            # If scheduled, just save
            if notif.scheduled_at and notif.scheduled_at > timezone.now():
                notif.status = 'pending'
                notif.save()
                messages.success(request, f'Notification "{notif.title}" scheduled.')
                return redirect('notification_list')

            # If phone provided, send via WhatsApp (real or simulated)
            if notif.recipient_phone:
                if has_credentials():
                    result = send_notification_message(
                        notif.recipient_phone,
                        notif.title,
                        notif.content,
                        user=request.user
                    )
                    if result['success']:
                        notif.status   = 'sent'
                        notif.sent_at  = timezone.now()
                        notif.is_simulated = False
                    else:
                        notif.status = 'failed'
                        notif.is_simulated = False
                else:
                    # Simulation fallback
                    msg = Message.objects.create(
                        user=request.user,
                        recipient_phone=notif.recipient_phone,
                        message_type='text',
                        content=f'[{notif.get_notification_type_display()}] {notif.title}\n\n{notif.content}',
                        status='pending',
                        is_simulated=True,
                    )
                    result = simulate_send(msg)
                    notif.status = 'sent' if result['success'] else 'failed'
            else:
                notif.status  = 'sent'
                notif.sent_at = timezone.now()

            notif.save()
            ActivityLog.objects.create(
                user=request.user, action='notification_sent',
                description=f'Notification "{notif.title}" sent'
            )
            messages.success(request, f'Notification "{notif.title}" sent.')
        else:
            for field, errs in form.errors.items():
                for e in errs:
                    messages.error(request, e)
    return redirect('notification_list')


@login_required
def notification_mark_read_view(request, pk):
    notif = get_object_or_404(Notification, pk=pk, user=request.user)
    notif.is_read = True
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
