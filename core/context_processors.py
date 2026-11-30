from .models import Notification, ActivityLog, Contact


def site_context(request):
    context = {
        'site_name': 'WhatsConnect',
        'site_tagline': 'Smart WhatsApp Integration Platform',
    }
    if request.user.is_authenticated:
        unread_count = Notification.objects.filter(user=request.user, is_read=False).count()
        recent_activities = ActivityLog.objects.filter(user=request.user).order_by('-created_at')[:5]
        total_contacts = Contact.objects.filter(user=request.user).count()
        context.update({
            'unread_notifications': unread_count,
            'recent_activities': recent_activities,
            'total_contacts': total_contacts,
        })
    return context
