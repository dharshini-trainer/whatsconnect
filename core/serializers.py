from rest_framework import serializers
from django.contrib.auth.models import User
from .models import (
    Contact, ContactCategory, Message, MessageTemplate,
    OTPRequest, Chatbot, ChatbotRule, Notification, ActivityLog
)


class ContactCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = ContactCategory
        fields = ['id', 'name', 'color', 'created_at']
        read_only_fields = ['id', 'created_at']


class ContactSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source='category.name', read_only=True)
    tag_list = serializers.ListField(source='tag_list', read_only=True)

    class Meta:
        model = Contact
        fields = [
            'id', 'name', 'phone', 'email', 'tags', 'tag_list',
            'category', 'category_name', 'notes', 'is_active',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at', 'tag_list', 'category_name']

    def validate_phone(self, value):
        user = self.context['request'].user
        qs = Contact.objects.filter(user=user, phone=value)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError('A contact with this phone number already exists.')
        return value


class MessageTemplateSerializer(serializers.ModelSerializer):
    class Meta:
        model = MessageTemplate
        fields = ['id', 'name', 'category', 'content', 'has_media', 'quick_replies', 'is_active', 'created_at']
        read_only_fields = ['id', 'created_at']


class MessageSerializer(serializers.ModelSerializer):
    contact_name = serializers.CharField(source='contact.name', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    type_display = serializers.CharField(source='get_message_type_display', read_only=True)

    class Meta:
        model = Message
        fields = [
            'id', 'recipient_phone', 'recipient_name', 'contact', 'contact_name',
            'message_type', 'type_display', 'content', 'template',
            'status', 'status_display', 'scheduled_at', 'sent_at', 'delivered_at',
            'whatsapp_message_id', 'error_message', 'retry_count',
            'is_simulated', 'created_at'
        ]
        read_only_fields = [
            'id', 'status', 'sent_at', 'delivered_at', 'whatsapp_message_id',
            'error_message', 'retry_count', 'is_simulated', 'created_at',
            'contact_name', 'status_display', 'type_display'
        ]


class SendMessageSerializer(serializers.Serializer):
    recipient_phone = serializers.CharField(max_length=20)
    recipient_name = serializers.CharField(max_length=100, required=False, default='')
    message_type = serializers.ChoiceField(choices=Message.TYPE_CHOICES, default='text')
    content = serializers.CharField()
    template_id = serializers.IntegerField(required=False, allow_null=True)
    scheduled_at = serializers.DateTimeField(required=False, allow_null=True)


class OTPRequestSerializer(serializers.ModelSerializer):
    purpose_display = serializers.CharField(source='get_purpose_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    is_valid = serializers.SerializerMethodField()

    class Meta:
        model = OTPRequest
        fields = [
            'id', 'phone', 'purpose', 'purpose_display', 'status', 'status_display',
            'attempts', 'max_attempts', 'expires_at', 'verified_at', 'is_valid',
            'is_simulated', 'created_at'
        ]
        read_only_fields = [
            'id', 'otp_code', 'status', 'attempts', 'verified_at',
            'is_simulated', 'created_at', 'is_valid'
        ]

    def get_is_valid(self, obj):
        return obj.is_valid()


class GenerateOTPSerializer(serializers.Serializer):
    phone = serializers.CharField(max_length=20)
    purpose = serializers.ChoiceField(choices=OTPRequest.PURPOSE_CHOICES, default='verification')
    expiry_minutes = serializers.IntegerField(min_value=1, max_value=60, default=10)


class VerifyOTPSerializer(serializers.Serializer):
    otp_id = serializers.IntegerField()
    otp_code = serializers.CharField(min_length=4, max_length=8)


class ChatbotRuleSerializer(serializers.ModelSerializer):
    class Meta:
        model = ChatbotRule
        fields = ['id', 'keyword', 'response', 'quick_replies', 'priority', 'is_active', 'created_at']
        read_only_fields = ['id', 'created_at']


class ChatbotSerializer(serializers.ModelSerializer):
    rules = ChatbotRuleSerializer(many=True, read_only=True)
    rule_count = serializers.IntegerField(source='rules.count', read_only=True)

    class Meta:
        model = Chatbot
        fields = [
            'id', 'name', 'description', 'welcome_message', 'fallback_message',
            'is_active', 'rule_count', 'rules', 'created_at'
        ]
        read_only_fields = ['id', 'created_at', 'rule_count']


class ChatbotQuerySerializer(serializers.Serializer):
    message = serializers.CharField()
    chatbot_id = serializers.IntegerField()
    session_id = serializers.IntegerField(required=False, allow_null=True)


class NotificationSerializer(serializers.ModelSerializer):
    type_display = serializers.CharField(source='get_notification_type_display', read_only=True)

    class Meta:
        model = Notification
        fields = [
            'id', 'title', 'notification_type', 'type_display', 'content',
            'recipient_phone', 'status', 'is_read', 'is_simulated',
            'scheduled_at', 'sent_at', 'created_at'
        ]
        read_only_fields = ['id', 'status', 'is_read', 'sent_at', 'is_simulated', 'created_at']


class ActivityLogSerializer(serializers.ModelSerializer):
    action_display = serializers.CharField(source='get_action_display', read_only=True)

    class Meta:
        model = ActivityLog
        fields = ['id', 'action', 'action_display', 'description', 'metadata', 'created_at']
        read_only_fields = ['id', 'created_at']


class AnalyticsSummarySerializer(serializers.Serializer):
    total_messages = serializers.IntegerField()
    sent_messages = serializers.IntegerField()
    delivered_messages = serializers.IntegerField()
    failed_messages = serializers.IntegerField()
    total_contacts = serializers.IntegerField()
    delivery_rate = serializers.FloatField()
    period_days = serializers.IntegerField()
