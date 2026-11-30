from rest_framework import viewsets, status, generics
from rest_framework.decorators import api_view, action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.utils import timezone
from datetime import timedelta
from django.db.models import Count, Q

from core.models import (
    Contact, ContactCategory, Message, MessageTemplate,
    OTPRequest, Chatbot, ChatbotRule, ChatSession, ChatMessage,
    Notification, ActivityLog
)
from core.serializers import (
    ContactSerializer, ContactCategorySerializer, MessageSerializer,
    MessageTemplateSerializer, OTPRequestSerializer, GenerateOTPSerializer,
    VerifyOTPSerializer, ChatbotSerializer, ChatbotRuleSerializer,
    ChatbotQuerySerializer, NotificationSerializer, ActivityLogSerializer,
    SendMessageSerializer, AnalyticsSummarySerializer
)
from core.simulation import simulate_send


# ---------------------------------------------------------------------------
# Contacts
# ---------------------------------------------------------------------------

class ContactCategoryViewSet(viewsets.ModelViewSet):
    serializer_class = ContactCategorySerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return ContactCategory.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class ContactViewSet(viewsets.ModelViewSet):
    serializer_class = ContactSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        qs = Contact.objects.filter(user=self.request.user)
        search = self.request.query_params.get('search')
        category = self.request.query_params.get('category')
        tag = self.request.query_params.get('tag')
        if search:
            qs = qs.filter(Q(name__icontains=search) | Q(phone__icontains=search))
        if category:
            qs = qs.filter(category_id=category)
        if tag:
            qs = qs.filter(tags__icontains=tag)
        return qs

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


# ---------------------------------------------------------------------------
# Messages
# ---------------------------------------------------------------------------

class MessageTemplateViewSet(viewsets.ModelViewSet):
    serializer_class = MessageTemplateSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return MessageTemplate.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class MessageViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = MessageSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        qs = Message.objects.filter(user=self.request.user)
        status_f = self.request.query_params.get('status')
        if status_f:
            qs = qs.filter(status=status_f)
        return qs


@api_view(['POST'])
def api_send_message(request):
    """Send a single message via the API."""
    serializer = SendMessageSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    data = serializer.validated_data
    contact = Contact.objects.filter(user=request.user, phone=data['recipient_phone']).first()

    template = None
    if data.get('template_id'):
        template = MessageTemplate.objects.filter(pk=data['template_id'], user=request.user).first()

    msg = Message.objects.create(
        user=request.user,
        contact=contact,
        recipient_phone=data['recipient_phone'],
        recipient_name=data['recipient_name'] or (contact.name if contact else ''),
        message_type=data['message_type'],
        content=data['content'],
        template=template,
        scheduled_at=data.get('scheduled_at'),
        status='pending',
        is_simulated=True,
    )

    if msg.scheduled_at and msg.scheduled_at > timezone.now():
        msg.status = 'scheduled'
        msg.save()
        return Response(MessageSerializer(msg).data, status=status.HTTP_201_CREATED)

    result = simulate_send(msg)
    return Response({
        'message': MessageSerializer(msg).data,
        'simulation': result,
    }, status=status.HTTP_201_CREATED)


# ---------------------------------------------------------------------------
# OTP
# ---------------------------------------------------------------------------

@api_view(['POST'])
def api_generate_otp(request):
    serializer = GenerateOTPSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    data = serializer.validated_data
    code = OTPRequest.generate_otp()
    otp = OTPRequest.objects.create(
        user=request.user,
        phone=data['phone'],
        otp_code=code,
        purpose=data['purpose'],
        expires_at=timezone.now() + timedelta(minutes=data['expiry_minutes']),
        is_simulated=True,
    )
    return Response({
        'otp_id': otp.id,
        'phone': otp.phone,
        'purpose': otp.purpose,
        'expires_at': otp.expires_at,
        'simulated_code': code,  # Only shown in demo mode
        'message': 'OTP generated and sent (simulated).',
    }, status=status.HTTP_201_CREATED)


@api_view(['POST'])
def api_verify_otp(request):
    serializer = VerifyOTPSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    data = serializer.validated_data
    try:
        otp = OTPRequest.objects.get(pk=data['otp_id'], user=request.user)
    except OTPRequest.DoesNotExist:
        return Response({'error': 'OTP not found.'}, status=status.HTTP_404_NOT_FOUND)

    success, message = otp.verify(data['otp_code'])
    if success:
        return Response({'verified': True, 'message': message})
    return Response({'verified': False, 'message': message}, status=status.HTTP_400_BAD_REQUEST)


class OTPRequestViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = OTPRequestSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return OTPRequest.objects.filter(user=self.request.user)


# ---------------------------------------------------------------------------
# Chatbot
# ---------------------------------------------------------------------------

class ChatbotViewSet(viewsets.ModelViewSet):
    serializer_class = ChatbotSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Chatbot.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

    @action(detail=True, methods=['get'])
    def rules(self, request, pk=None):
        bot = self.get_object()
        rules = bot.rules.all()
        return Response(ChatbotRuleSerializer(rules, many=True).data)


@api_view(['POST'])
def api_chatbot_query(request):
    """Send a message to a chatbot and receive a response."""
    serializer = ChatbotQuerySerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    data = serializer.validated_data
    try:
        bot = Chatbot.objects.get(pk=data['chatbot_id'], user=request.user, is_active=True)
    except Chatbot.DoesNotExist:
        return Response({'error': 'Chatbot not found or inactive.'}, status=status.HTTP_404_NOT_FOUND)

    lower_msg = data['message'].lower()
    matched_rule = None
    for rule in bot.rules.filter(is_active=True).order_by('-priority'):
        if rule.keyword.lower() in lower_msg:
            matched_rule = rule
            break

    response_text = matched_rule.response if matched_rule else bot.fallback_message
    quick_replies = matched_rule.quick_reply_list() if matched_rule else []

    return Response({
        'response': response_text,
        'quick_replies': quick_replies,
        'matched_rule': matched_rule.keyword if matched_rule else None,
        'chatbot': bot.name,
    })


# ---------------------------------------------------------------------------
# Notifications
# ---------------------------------------------------------------------------

class NotificationViewSet(viewsets.ModelViewSet):
    serializer_class = NotificationSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Notification.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user, is_simulated=True)


# ---------------------------------------------------------------------------
# Analytics
# ---------------------------------------------------------------------------

@api_view(['GET'])
def api_analytics(request):
    user = request.user
    period = int(request.query_params.get('period', 30))
    now = timezone.now()
    since = now - timedelta(days=period)

    total = Message.objects.filter(user=user, created_at__gte=since)
    sent = total.filter(status__in=['sent', 'delivered', 'read']).count()
    delivered = total.filter(status__in=['delivered', 'read']).count()
    failed = total.filter(status='failed').count()
    total_count = total.count()
    delivery_rate = round((delivered / sent * 100), 1) if sent > 0 else 0

    # Daily breakdown
    daily = []
    for i in range(period - 1, -1, -1):
        day = now - timedelta(days=i)
        daily.append({
            'date': day.strftime('%Y-%m-%d'),
            'sent': Message.objects.filter(user=user, created_at__date=day.date(), status__in=['sent', 'delivered', 'read']).count(),
            'failed': Message.objects.filter(user=user, created_at__date=day.date(), status='failed').count(),
        })

    return Response({
        'summary': {
            'total_messages': total_count,
            'sent_messages': sent,
            'delivered_messages': delivered,
            'failed_messages': failed,
            'total_contacts': Contact.objects.filter(user=user).count(),
            'delivery_rate': delivery_rate,
            'period_days': period,
        },
        'daily': daily,
    })


# ---------------------------------------------------------------------------
# Activity Log
# ---------------------------------------------------------------------------

class ActivityLogViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = ActivityLogSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return ActivityLog.objects.filter(user=self.request.user)
