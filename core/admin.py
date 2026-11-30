from django.contrib import admin
from .models import (
    UserProfile, Contact, ContactCategory, MessageTemplate, Message,
    OTPRequest, Chatbot, ChatbotRule, ChatSession, ChatMessage,
    Notification, APIConfiguration, APIRequestLog, ActivityLog,
)


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ['user', 'phone', 'company', 'theme', 'created_at']
    search_fields = ['user__username', 'user__email', 'phone', 'company']


@admin.register(ContactCategory)
class ContactCategoryAdmin(admin.ModelAdmin):
    list_display = ['name', 'user', 'color', 'created_at']


@admin.register(Contact)
class ContactAdmin(admin.ModelAdmin):
    list_display = ['name', 'phone', 'email', 'category', 'is_active', 'created_at']
    list_filter = ['is_active', 'category']
    search_fields = ['name', 'phone', 'email']


@admin.register(MessageTemplate)
class MessageTemplateAdmin(admin.ModelAdmin):
    list_display = ['name', 'category', 'has_media', 'is_active', 'created_at']
    list_filter = ['category', 'is_active']


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ['recipient_phone', 'recipient_name', 'message_type', 'status', 'is_simulated', 'created_at']
    list_filter = ['status', 'message_type', 'is_simulated']
    search_fields = ['recipient_phone', 'recipient_name', 'content']


@admin.register(OTPRequest)
class OTPRequestAdmin(admin.ModelAdmin):
    list_display = ['phone', 'purpose', 'status', 'attempts', 'expires_at', 'created_at']
    list_filter = ['status', 'purpose']


class ChatbotRuleInline(admin.TabularInline):
    model = ChatbotRule
    extra = 1


@admin.register(Chatbot)
class ChatbotAdmin(admin.ModelAdmin):
    list_display = ['name', 'user', 'is_active', 'created_at']
    inlines = [ChatbotRuleInline]


@admin.register(ChatbotRule)
class ChatbotRuleAdmin(admin.ModelAdmin):
    list_display = ['keyword', 'chatbot', 'priority', 'is_active']
    list_filter = ['chatbot', 'is_active']


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ['title', 'notification_type', 'status', 'is_read', 'created_at']
    list_filter = ['notification_type', 'status', 'is_read']


@admin.register(APIConfiguration)
class APIConfigurationAdmin(admin.ModelAdmin):
    list_display = ['user', 'is_configured', 'is_connected', 'last_tested']


@admin.register(APIRequestLog)
class APIRequestLogAdmin(admin.ModelAdmin):
    list_display = ['method', 'endpoint', 'status_code', 'is_success', 'duration_ms', 'created_at']
    list_filter = ['method', 'is_success']


@admin.register(ActivityLog)
class ActivityLogAdmin(admin.ModelAdmin):
    list_display = ['user', 'action', 'description', 'created_at']
    list_filter = ['action']
    search_fields = ['user__username', 'description']
