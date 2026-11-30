from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.utils import timezone
from django.db.models import Count, Q
from datetime import timedelta
from core.models import Message, Contact, OTPRequest


@login_required
def analytics_view(request):
    user = request.user
    now = timezone.now()

    # --- Last 30 days daily messages ---
    daily_labels, daily_sent, daily_failed = [], [], []
    for i in range(29, -1, -1):
        day = now - timedelta(days=i)
        daily_labels.append(day.strftime('%b %d'))
        daily_sent.append(
            Message.objects.filter(user=user, created_at__date=day.date(), status__in=['sent', 'delivered', 'read']).count()
        )
        daily_failed.append(
            Message.objects.filter(user=user, created_at__date=day.date(), status='failed').count()
        )

    # --- Last 12 months monthly messages ---
    monthly_labels, monthly_counts = [], []
    for i in range(11, -1, -1):
        month_start = (now.replace(day=1) - timedelta(days=i * 30)).replace(day=1)
        monthly_labels.append(month_start.strftime('%b %Y'))
        monthly_counts.append(
            Message.objects.filter(
                user=user,
                created_at__year=month_start.year,
                created_at__month=month_start.month
            ).count()
        )

    # --- Message type distribution ---
    type_data = Message.objects.filter(user=user).values('message_type').annotate(count=Count('message_type'))
    type_labels = [t['message_type'].title() for t in type_data]
    type_counts = [t['count'] for t in type_data]

    # --- Status distribution ---
    status_data = Message.objects.filter(user=user).values('status').annotate(count=Count('status'))
    status_labels = [s['status'].title() for s in status_data]
    status_counts = [s['count'] for s in status_data]

    # --- Contact growth (last 30 days) ---
    contact_labels, contact_counts = [], []
    for i in range(29, -1, -1):
        day = now - timedelta(days=i)
        contact_labels.append(day.strftime('%b %d'))
        contact_counts.append(
            Contact.objects.filter(user=user, created_at__date__lte=day.date()).count()
        )

    # Summary stats
    total_msgs = Message.objects.filter(user=user)
    summary = {
        'total': total_msgs.count(),
        'sent': total_msgs.filter(status__in=['sent', 'delivered', 'read']).count(),
        'delivered': total_msgs.filter(status__in=['delivered', 'read']).count(),
        'failed': total_msgs.filter(status='failed').count(),
        'total_contacts': Contact.objects.filter(user=user).count(),
        'total_otps': OTPRequest.objects.filter(user=user).count(),
        'verified_otps': OTPRequest.objects.filter(user=user, status='verified').count(),
    }
    if summary['sent'] > 0:
        summary['delivery_rate'] = round((summary['delivered'] / summary['sent']) * 100, 1)
    else:
        summary['delivery_rate'] = 0

    context = {
        'page_title': 'Analytics',
        'daily_labels': daily_labels,
        'daily_sent': daily_sent,
        'daily_failed': daily_failed,
        'monthly_labels': monthly_labels,
        'monthly_counts': monthly_counts,
        'type_labels': type_labels,
        'type_counts': type_counts,
        'status_labels': status_labels,
        'status_counts': status_counts,
        'contact_labels': contact_labels,
        'contact_counts': contact_counts,
        'summary': summary,
    }
    return render(request, 'analytics/analytics.html', context)


@login_required
def analytics_data_api(request):
    """Return JSON analytics for dynamic chart refresh."""
    user = request.user
    now = timezone.now()
    period = request.GET.get('period', '7')
    days = int(period)

    labels, sent_data, failed_data = [], [], []
    for i in range(days - 1, -1, -1):
        day = now - timedelta(days=i)
        labels.append(day.strftime('%b %d'))
        sent_data.append(
            Message.objects.filter(user=user, created_at__date=day.date(), status__in=['sent', 'delivered', 'read']).count()
        )
        failed_data.append(
            Message.objects.filter(user=user, created_at__date=day.date(), status='failed').count()
        )
    return JsonResponse({'labels': labels, 'sent': sent_data, 'failed': failed_data})
