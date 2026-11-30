from django import forms
from django.contrib.auth.models import User
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm, PasswordChangeForm
from .models import UserProfile, Contact, ContactCategory, MessageTemplate, Message, OTPRequest, Chatbot, ChatbotRule, Notification, APIConfiguration


# ---------------------------------------------------------------------------
# Authentication Forms
# ---------------------------------------------------------------------------

class RegisterForm(UserCreationForm):
    first_name = forms.CharField(
        max_length=30, required=True,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'First name'})
    )
    last_name = forms.CharField(
        max_length=30, required=True,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Last name'})
    )
    email = forms.EmailField(
        required=True,
        widget=forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'Email address'})
    )
    username = forms.CharField(
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Username'})
    )
    password1 = forms.CharField(
        label='Password',
        widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': 'Password'})
    )
    password2 = forms.CharField(
        label='Confirm Password',
        widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': 'Confirm password'})
    )
    company = forms.CharField(
        max_length=100, required=False,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Company name (optional)'})
    )
    phone = forms.CharField(
        max_length=20, required=False,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Phone number (optional)'})
    )

    class Meta:
        model = User
        fields = ('first_name', 'last_name', 'username', 'email', 'password1', 'password2')

    def clean_email(self):
        email = self.cleaned_data.get('email')
        if User.objects.filter(email=email).exists():
            raise forms.ValidationError('An account with this email already exists.')
        return email

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data['email']
        user.first_name = self.cleaned_data['first_name']
        user.last_name = self.cleaned_data['last_name']
        if commit:
            user.save()
            profile = user.profile
            profile.phone = self.cleaned_data.get('phone', '')
            profile.company = self.cleaned_data.get('company', '')
            profile.save()
        return user


class LoginForm(AuthenticationForm):
    username = forms.CharField(
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Username or email', 'autofocus': True})
    )
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': 'Password'})
    )
    remember_me = forms.BooleanField(required=False, initial=False)


class ProfileUpdateForm(forms.ModelForm):
    first_name = forms.CharField(
        max_length=30,
        widget=forms.TextInput(attrs={'class': 'form-control'})
    )
    last_name = forms.CharField(
        max_length=30,
        widget=forms.TextInput(attrs={'class': 'form-control'})
    )
    email = forms.EmailField(
        widget=forms.EmailInput(attrs={'class': 'form-control'})
    )

    class Meta:
        model = UserProfile
        fields = ('phone', 'company', 'bio', 'timezone', 'avatar')
        widgets = {
            'phone': forms.TextInput(attrs={'class': 'form-control'}),
            'company': forms.TextInput(attrs={'class': 'form-control'}),
            'bio': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'timezone': forms.Select(attrs={'class': 'form-select'}),
            'avatar': forms.FileInput(attrs={'class': 'form-control'}),
        }

    def __init__(self, *args, **kwargs):
        user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)
        if user:
            self.fields['first_name'].initial = user.first_name
            self.fields['last_name'].initial = user.last_name
            self.fields['email'].initial = user.email


class CustomPasswordChangeForm(PasswordChangeForm):
    old_password = forms.CharField(
        widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': 'Current password'})
    )
    new_password1 = forms.CharField(
        label='New Password',
        widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': 'New password'})
    )
    new_password2 = forms.CharField(
        label='Confirm New Password',
        widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': 'Confirm new password'})
    )


# ---------------------------------------------------------------------------
# Contact Forms
# ---------------------------------------------------------------------------

class ContactCategoryForm(forms.ModelForm):
    class Meta:
        model = ContactCategory
        fields = ('name', 'color')
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Category name'}),
            'color': forms.TextInput(attrs={'class': 'form-control form-control-color', 'type': 'color'}),
        }


class ContactForm(forms.ModelForm):
    class Meta:
        model = Contact
        fields = ('name', 'phone', 'email', 'tags', 'category', 'notes', 'is_active')
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Full name'}),
            'phone': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '+1234567890'}),
            'email': forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'email@example.com'}),
            'tags': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'vip, customer, lead'}),
            'category': forms.Select(attrs={'class': 'form-select'}),
            'notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }

    def __init__(self, *args, **kwargs):
        user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)
        if user:
            self.fields['category'].queryset = ContactCategory.objects.filter(user=user)
        self.fields['category'].empty_label = '-- No Category --'


class ContactImportForm(forms.Form):
    csv_file = forms.FileField(
        label='CSV File',
        widget=forms.FileInput(attrs={'class': 'form-control', 'accept': '.csv'})
    )
    category = forms.ModelChoiceField(
        queryset=ContactCategory.objects.none(),
        required=False,
        empty_label='-- No Category --',
        widget=forms.Select(attrs={'class': 'form-select'})
    )

    def __init__(self, *args, **kwargs):
        user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)
        if user:
            self.fields['category'].queryset = ContactCategory.objects.filter(user=user)


# ---------------------------------------------------------------------------
# Message Forms
# ---------------------------------------------------------------------------

class MessageTemplateForm(forms.ModelForm):
    class Meta:
        model = MessageTemplate
        fields = ('name', 'category', 'content', 'has_media', 'quick_replies', 'is_active')
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Template name'}),
            'category': forms.Select(attrs={'class': 'form-select'}),
            'content': forms.Textarea(attrs={'class': 'form-control', 'rows': 5, 'placeholder': 'Message content. Use {{name}}, {{phone}} as placeholders.'}),
            'has_media': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'quick_replies': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Yes,No,Maybe'}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }


class SendMessageForm(forms.ModelForm):
    class Meta:
        model = Message
        fields = ('recipient_phone', 'recipient_name', 'message_type', 'content', 'media', 'template', 'scheduled_at')
        widgets = {
            'recipient_phone': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '+917395848779 (include country code)'}),
            'recipient_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Recipient name'}),
            'message_type': forms.Select(attrs={'class': 'form-select'}),
            'content': forms.Textarea(attrs={'class': 'form-control', 'rows': 4, 'placeholder': 'Type your message...'}),
            'media': forms.FileInput(attrs={'class': 'form-control', 'accept': 'image/*'}),
            'template': forms.Select(attrs={'class': 'form-select'}),
            'scheduled_at': forms.DateTimeInput(attrs={'class': 'form-control', 'type': 'datetime-local'}),
        }

    def __init__(self, *args, **kwargs):
        user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)
        if user:
            self.fields['template'].queryset = MessageTemplate.objects.filter(user=user, is_active=True)
        self.fields['template'].required = False
        self.fields['template'].empty_label = '-- Select Template (optional) --'
        self.fields['scheduled_at'].required = False
        self.fields['media'].required = False


class BulkMessageForm(forms.Form):
    RECIPIENT_CHOICES = [
        ('all', 'All Active Contacts'),
        ('category', 'By Category'),
        ('tag', 'By Tag'),
    ]
    recipient_type = forms.ChoiceField(
        choices=RECIPIENT_CHOICES,
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    category = forms.ModelChoiceField(
        queryset=ContactCategory.objects.none(),
        required=False,
        empty_label='Select category...',
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    tag = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Tag name'})
    )
    content = forms.CharField(
        widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 4, 'placeholder': 'Message content...'})
    )
    consent_confirmed = forms.BooleanField(
        label='I confirm recipients have consented to receive WhatsApp messages.',
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input'})
    )

    def __init__(self, *args, **kwargs):
        user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)
        if user:
            self.fields['category'].queryset = ContactCategory.objects.filter(user=user)


# ---------------------------------------------------------------------------
# OTP Form
# ---------------------------------------------------------------------------

class OTPSendForm(forms.Form):
    PURPOSE_CHOICES = OTPRequest.PURPOSE_CHOICES
    phone = forms.CharField(
        max_length=20,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': '+1234567890'})
    )
    purpose = forms.ChoiceField(
        choices=PURPOSE_CHOICES,
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    expiry_minutes = forms.IntegerField(
        initial=10, min_value=1, max_value=60,
        widget=forms.NumberInput(attrs={'class': 'form-control'})
    )


class OTPVerifyForm(forms.Form):
    otp_id = forms.IntegerField(widget=forms.HiddenInput())
    otp_code = forms.CharField(
        max_length=8, min_length=4,
        widget=forms.TextInput(attrs={
            'class': 'form-control form-control-lg text-center',
            'placeholder': '------',
            'maxlength': '8',
            'style': 'letter-spacing: 0.5em; font-size: 1.5rem;'
        })
    )


# ---------------------------------------------------------------------------
# Chatbot Forms
# ---------------------------------------------------------------------------

class ChatbotForm(forms.ModelForm):
    class Meta:
        model = Chatbot
        fields = ('name', 'description', 'welcome_message', 'fallback_message', 'is_active')
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
            'welcome_message': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'fallback_message': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }


class ChatbotRuleForm(forms.ModelForm):
    class Meta:
        model = ChatbotRule
        fields = ('keyword', 'response', 'quick_replies', 'priority', 'is_active')
        widgets = {
            'keyword': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. pricing, hello, support'}),
            'response': forms.Textarea(attrs={'class': 'form-control', 'rows': 4}),
            'quick_replies': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Option1,Option2,Option3'}),
            'priority': forms.NumberInput(attrs={'class': 'form-control'}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }


# ---------------------------------------------------------------------------
# Notification Form
# ---------------------------------------------------------------------------

class NotificationForm(forms.ModelForm):
    class Meta:
        model = Notification
        fields = ('title', 'notification_type', 'content', 'recipient_phone', 'scheduled_at')
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Notification title'}),
            'notification_type': forms.Select(attrs={'class': 'form-select'}),
            'content': forms.Textarea(attrs={'class': 'form-control', 'rows': 4}),
            'recipient_phone': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '+1234567890'}),
            'scheduled_at': forms.DateTimeInput(attrs={'class': 'form-control', 'type': 'datetime-local'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['scheduled_at'].required = False
        self.fields['recipient_phone'].required = False


# ---------------------------------------------------------------------------
# API Configuration Form
# ---------------------------------------------------------------------------

class APIConfigForm(forms.ModelForm):
    class Meta:
        model = APIConfiguration
        fields = ('phone_number_id', 'business_account_id', 'access_token', 'verify_token', 'webhook_url')
        widgets = {
            'phone_number_id': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. 123456789012345'}),
            'business_account_id': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. 987654321098765'}),
            'access_token': forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': 'EAAxxxxxxx...', 'render_value': True}),
            'verify_token': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Your webhook verify token'}),
            'webhook_url': forms.URLInput(attrs={'class': 'form-control', 'placeholder': 'https://yourdomain.com/webhook/'}),
        }
