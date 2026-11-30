import random
import string
from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
from django.core.validators import RegexValidator


# ---------------------------------------------------------------------------
# User Profile
# ---------------------------------------------------------------------------

class UserProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    avatar = models.ImageField(upload_to='avatars/', blank=True, null=True)
    phone = models.CharField(max_length=20, blank=True)
    company = models.CharField(max_length=100, blank=True)
    bio = models.TextField(blank=True)
    timezone = models.CharField(max_length=50, default='UTC')
    theme = models.CharField(max_length=10, choices=[('light', 'Light'), ('dark', 'Dark')], default='dark')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.user.username}'s profile"

    @property
    def avatar_url(self):
        if self.avatar:
            return self.avatar.url
        return '/static/images/default-avatar.png'


# ---------------------------------------------------------------------------
# Contact Management
# ---------------------------------------------------------------------------

class ContactCategory(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='contact_categories')
    name = models.CharField(max_length=50)
    color = models.CharField(max_length=7, default='#25D366')  # hex color
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name_plural = 'Contact Categories'
        unique_together = ('user', 'name')

    def __str__(self):
        return self.name


phone_regex = RegexValidator(
    regex=r'^\+?1?\d{9,15}$',
    message="Phone number must be entered in the format: '+999999999'. Up to 15 digits allowed."
)


class Contact(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='contacts')
    name = models.CharField(max_length=100)
    phone = models.CharField(max_length=20, validators=[phone_regex])
    email = models.EmailField(blank=True)
    tags = models.CharField(max_length=200, blank=True, help_text='Comma-separated tags')
    category = models.ForeignKey(ContactCategory, on_delete=models.SET_NULL, null=True, blank=True, related_name='contacts')
    notes = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['name']
        unique_together = ('user', 'phone')

    def __str__(self):
        return f"{self.name} ({self.phone})"

    def tag_list(self):
        return [t.strip() for t in self.tags.split(',') if t.strip()]


# ---------------------------------------------------------------------------
# Message Templates
# ---------------------------------------------------------------------------

class MessageTemplate(models.Model):
    CATEGORY_CHOICES = [
        ('marketing', 'Marketing'),
        ('utility', 'Utility'),
        ('authentication', 'Authentication'),
        ('notification', 'Notification'),
        ('support', 'Support'),
    ]
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='templates')
    name = models.CharField(max_length=100)
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, default='utility')
    content = models.TextField()
    has_media = models.BooleanField(default=False)
    quick_replies = models.TextField(blank=True, help_text='Comma-separated quick reply buttons')
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name

    def quick_reply_list(self):
        return [r.strip() for r in self.quick_replies.split(',') if r.strip()]


# ---------------------------------------------------------------------------
# Messages
# ---------------------------------------------------------------------------

class Message(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('sent', 'Sent'),
        ('delivered', 'Delivered'),
        ('read', 'Read'),
        ('failed', 'Failed'),
        ('scheduled', 'Scheduled'),
    ]
    TYPE_CHOICES = [
        ('text', 'Text'),
        ('image', 'Image'),
        ('template', 'Template'),
        ('bulk', 'Bulk'),
        ('otp', 'OTP'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='messages')
    contact = models.ForeignKey(Contact, on_delete=models.SET_NULL, null=True, blank=True, related_name='messages')
    recipient_phone = models.CharField(max_length=20)
    recipient_name = models.CharField(max_length=100, blank=True)
    message_type = models.CharField(max_length=20, choices=TYPE_CHOICES, default='text')
    content = models.TextField()
    media = models.ImageField(upload_to='uploads/', blank=True, null=True)
    template = models.ForeignKey(MessageTemplate, on_delete=models.SET_NULL, null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    scheduled_at = models.DateTimeField(null=True, blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)
    whatsapp_message_id = models.CharField(max_length=100, blank=True)
    error_message = models.TextField(blank=True)
    retry_count = models.PositiveIntegerField(default=0)
    is_simulated = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Message to {self.recipient_phone} [{self.status}]"


# ---------------------------------------------------------------------------
# OTP Management
# ---------------------------------------------------------------------------

class OTPRequest(models.Model):
    PURPOSE_CHOICES = [
        ('verification', 'Phone Verification'),
        ('login', 'Login 2FA'),
        ('transaction', 'Transaction'),
        ('password_reset', 'Password Reset'),
        ('custom', 'Custom'),
    ]
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('verified', 'Verified'),
        ('expired', 'Expired'),
        ('failed', 'Failed'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='otp_requests')
    phone = models.CharField(max_length=20)
    otp_code = models.CharField(max_length=8)
    purpose = models.CharField(max_length=20, choices=PURPOSE_CHOICES, default='verification')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    attempts = models.PositiveIntegerField(default=0)
    max_attempts = models.PositiveIntegerField(default=3)
    expires_at = models.DateTimeField()
    verified_at = models.DateTimeField(null=True, blank=True)
    is_simulated = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"OTP for {self.phone} [{self.status}]"

    @staticmethod
    def generate_otp(length=6):
        return ''.join(random.choices(string.digits, k=length))

    def is_valid(self):
        return self.status == 'pending' and timezone.now() < self.expires_at

    def verify(self, code):
        if not self.is_valid():
            return False, 'OTP has expired or already used.'
        self.attempts += 1
        if self.attempts >= self.max_attempts:
            self.status = 'failed'
            self.save()
            return False, 'Too many failed attempts.'
        if self.otp_code == code:
            self.status = 'verified'
            self.verified_at = timezone.now()
            self.save()
            return True, 'OTP verified successfully.'
        self.save()
        return False, 'Incorrect OTP.'


# ---------------------------------------------------------------------------
# Chatbot
# ---------------------------------------------------------------------------

class Chatbot(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='chatbots')
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    welcome_message = models.TextField(default='Welcome! How can I help you today?')
    fallback_message = models.TextField(default="Sorry, I didn't understand that. Please try again.")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name


class ChatbotRule(models.Model):
    chatbot = models.ForeignKey(Chatbot, on_delete=models.CASCADE, related_name='rules')
    keyword = models.CharField(max_length=100, help_text='Trigger keyword or phrase (case-insensitive)')
    response = models.TextField()
    quick_replies = models.CharField(max_length=300, blank=True, help_text='Comma-separated options')
    priority = models.PositiveIntegerField(default=0, help_text='Higher = matched first')
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-priority', 'keyword']

    def __str__(self):
        return f"[{self.chatbot.name}] '{self.keyword}' → response"

    def quick_reply_list(self):
        return [r.strip() for r in self.quick_replies.split(',') if r.strip()]


class ChatSession(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='chat_sessions')
    chatbot = models.ForeignKey(Chatbot, on_delete=models.CASCADE, related_name='sessions')
    contact_phone = models.CharField(max_length=20)
    contact_name = models.CharField(max_length=100, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    last_activity = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Chat session {self.contact_phone} with {self.chatbot.name}"


class ChatMessage(models.Model):
    SENDER_CHOICES = [('user', 'User'), ('bot', 'Bot')]

    session = models.ForeignKey(ChatSession, on_delete=models.CASCADE, related_name='chat_messages')
    sender = models.CharField(max_length=10, choices=SENDER_CHOICES)
    content = models.TextField()
    matched_rule = models.ForeignKey(ChatbotRule, on_delete=models.SET_NULL, null=True, blank=True)
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['timestamp']

    def __str__(self):
        return f"[{self.sender}] {self.content[:50]}"


# ---------------------------------------------------------------------------
# Notifications
# ---------------------------------------------------------------------------

class Notification(models.Model):
    TYPE_CHOICES = [
        ('order', 'Order Confirmation'),
        ('payment', 'Payment'),
        ('appointment', 'Appointment Reminder'),
        ('alert', 'Custom Alert'),
        ('system', 'System'),
    ]
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('sent', 'Sent'),
        ('failed', 'Failed'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='notifications')
    title = models.CharField(max_length=150)
    notification_type = models.CharField(max_length=20, choices=TYPE_CHOICES, default='alert')
    content = models.TextField()
    recipient_phone = models.CharField(max_length=20, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    is_read = models.BooleanField(default=False)
    is_simulated = models.BooleanField(default=True)
    scheduled_at = models.DateTimeField(null=True, blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return self.title


# ---------------------------------------------------------------------------
# API Configuration
# ---------------------------------------------------------------------------

class APIConfiguration(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='api_config')
    phone_number_id = models.CharField(max_length=100, blank=True)
    business_account_id = models.CharField(max_length=100, blank=True)
    access_token = models.TextField(blank=True)
    verify_token = models.CharField(max_length=100, default='whatsconnect_token')
    webhook_url = models.URLField(blank=True)
    is_configured = models.BooleanField(default=False)
    is_connected = models.BooleanField(default=False)
    last_tested = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"API Config for {self.user.username}"

    def has_credentials(self):
        return bool(self.phone_number_id and self.access_token)


class APIRequestLog(models.Model):
    METHOD_CHOICES = [('GET', 'GET'), ('POST', 'POST'), ('PUT', 'PUT'), ('DELETE', 'DELETE')]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='api_logs')
    method = models.CharField(max_length=10, choices=METHOD_CHOICES, default='POST')
    endpoint = models.CharField(max_length=255)
    request_body = models.TextField(blank=True)
    response_body = models.TextField(blank=True)
    status_code = models.IntegerField(default=200)
    is_success = models.BooleanField(default=True)
    duration_ms = models.FloatField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.method} {self.endpoint} [{self.status_code}]"


# ---------------------------------------------------------------------------
# Activity Log
# ---------------------------------------------------------------------------

class ActivityLog(models.Model):
    ACTION_CHOICES = [
        ('message_sent', 'Message Sent'),
        ('message_failed', 'Message Failed'),
        ('contact_added', 'Contact Added'),
        ('contact_deleted', 'Contact Deleted'),
        ('otp_sent', 'OTP Sent'),
        ('otp_verified', 'OTP Verified'),
        ('chatbot_reply', 'Chatbot Reply'),
        ('notification_sent', 'Notification Sent'),
        ('api_connected', 'API Connected'),
        ('login', 'User Login'),
        ('logout', 'User Logout'),
        ('bulk_import', 'Bulk Import'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='activity_logs')
    action = models.CharField(max_length=30, choices=ACTION_CHOICES)
    description = models.CharField(max_length=255)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"[{self.user.username}] {self.action} at {self.created_at:%Y-%m-%d %H:%M}"
