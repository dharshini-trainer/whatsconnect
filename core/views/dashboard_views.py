from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from django.utils import timezone
from django.db.models import Count, Q
from datetime import timedelta
from core.models import Contact, Message, OTPRequest, Chatbot, ActivityLog, Notification


@login_required
def dashboard_view(request):
    user = request.user
    now = timezone.now()
    week_ago = now - timedelta(days=7)
    month_ago = now - timedelta(days=30)

    # --- Stat cards ---
    total_contacts = Contact.objects.filter(user=user).count()
    total_messages = Message.objects.filter(user=user).count()
    sent_messages = Message.objects.filter(user=user, status__in=['sent', 'delivered', 'read']).count()
    delivered_messages = Message.objects.filter(user=user, status__in=['delivered', 'read']).count()
    failed_messages = Message.objects.filter(user=user, status='failed').count()
    active_chatbots = Chatbot.objects.filter(user=user, is_active=True).count()
    pending_otps = OTPRequest.objects.filter(user=user, status='pending').count()
    unread_notifications = Notification.objects.filter(user=user, is_read=False).count()

    # --- Weekly chart data (last 7 days) ---
    weekly_labels = []
    weekly_sent = []
    weekly_failed = []
    for i in range(6, -1, -1):
        day = now - timedelta(days=i)
        label = day.strftime('%a')
        weekly_labels.append(label)
        sent = Message.objects.filter(
            user=user,
            created_at__date=day.date(),
            status__in=['sent', 'delivered', 'read']
        ).count()
        failed = Message.objects.filter(
            user=user,
            created_at__date=day.date(),
            status='failed'
        ).count()
        weekly_sent.append(sent)
        weekly_failed.append(failed)

    # --- Message status distribution (donut chart) ---
    status_data = Message.objects.filter(user=user).values('status').annotate(count=Count('status'))
    status_labels = [s['status'].title() for s in status_data]
    status_counts = [s['count'] for s in status_data]

    # --- Contact growth (last 7 days) ---
    contact_growth = []
    for i in range(6, -1, -1):
        day = now - timedelta(days=i)
        count = Contact.objects.filter(user=user, created_at__date=day.date()).count()
        contact_growth.append(count)

    # --- Monthly message trend (last 6 months) ---
    monthly_labels = []
    monthly_counts = []
    for i in range(5, -1, -1):
        month_start = (now.replace(day=1) - timedelta(days=i * 30)).replace(day=1)
        label = month_start.strftime('%b')
        monthly_labels.append(label)
        count = Message.objects.filter(
            user=user,
            created_at__year=month_start.year,
            created_at__month=month_start.month
        ).count()
        monthly_counts.append(count)

    # --- Recent activities ---
    activities = ActivityLog.objects.filter(user=user).order_by('-created_at')[:10]

    # --- Recent messages ---
    recent_messages = Message.objects.filter(user=user).order_by('-created_at')[:8]

    context = {
        'page_title': 'Dashboard',
        # Stats
        'total_contacts': total_contacts,
        'total_messages': total_messages,
        'sent_messages': sent_messages,
        'delivered_messages': delivered_messages,
        'failed_messages': failed_messages,
        'active_chatbots': active_chatbots,
        'pending_otps': pending_otps,
        'unread_notifications': unread_notifications,
        # Charts
        'weekly_labels': weekly_labels,
        'weekly_sent': weekly_sent,
        'weekly_failed': weekly_failed,
        'status_labels': status_labels,
        'status_counts': status_counts,
        'contact_growth': contact_growth,
        'monthly_labels': monthly_labels,
        'monthly_counts': monthly_counts,
        # Timeline
        'activities': activities,
        'recent_messages': recent_messages,
    }
    return render(request, 'dashboard/dashboard.html', context)
