from django.db.models.signals import post_save
from django.contrib.auth.models import User
from django.dispatch import receiver
from .models import UserProfile, APIConfiguration, Chatbot, ChatbotRule


@receiver(post_save, sender=User)
def create_user_profile(sender, instance, created, **kwargs):
    if created:
        UserProfile.objects.create(user=instance)
        APIConfiguration.objects.create(user=instance)
        # Create a default chatbot with sample rules
        bot = Chatbot.objects.create(
            user=instance,
            name='Default Assistant',
            description='Auto-created default chatbot',
            welcome_message='👋 Welcome to WhatsConnect! How can I help you today?',
            fallback_message="I'm sorry, I didn't understand that. Type *menu* to see available options.",
            is_active=True,
        )
        default_rules = [
            ('hi', '👋 Hello! Welcome to our service. How can I help you today?\n\nType *menu* to see options.', 'Menu,Support,Pricing', 10),
            ('hello', '👋 Hello! Welcome to our service. How can I help you today?\n\nType *menu* to see options.', 'Menu,Support,Pricing', 10),
            ('hey', '👋 Hey there! Great to hear from you.\n\nType *menu* to see options.', 'Menu,Support', 9),
            ('menu', '📋 *Main Menu*\n\n1. Pricing\n2. Support\n3. About Us\n4. Contact\n\nReply with the option name.', 'Pricing,Support,About,Contact', 8),
            ('pricing', '💰 *Our Pricing Plans*\n\n• Basic: $9/mo – 500 messages\n• Pro: $29/mo – 5000 messages\n• Enterprise: Custom\n\nInterested? Type *contact* to talk to us.', 'Contact,Menu', 7),
            ('support', '🛠️ *Technical Support*\n\nOur support team is available Mon–Fri, 9AM–6PM.\n\nFor urgent issues, email: support@whatsconnect.com', 'Contact,Menu', 7),
            ('about', '🏢 *About WhatsConnect*\n\nWe are a WhatsApp integration platform helping businesses connect with customers at scale.', 'Pricing,Contact,Menu', 6),
            ('contact', '📞 *Contact Us*\n\n📧 Email: hello@whatsconnect.com\n🌐 Website: whatsconnect.com\n📱 WhatsApp: +1 234 567 8900', 'Menu', 6),
            ('bye', '👋 Goodbye! Have a great day. Feel free to message us anytime!', '', 5),
            ('thanks', '😊 You are welcome! Is there anything else I can help you with?', 'Menu,No thanks', 5),
            ('help', '❓ *Help Center*\n\nYou can ask me about:\n• Pricing\n• Support\n• About our company\n• How to contact us\n\nJust type any of those words!', 'Pricing,Support,Contact', 8),
        ]
        for keyword, response, quick_replies, priority in default_rules:
            ChatbotRule.objects.create(
                chatbot=bot,
                keyword=keyword,
                response=response,
                quick_replies=quick_replies,
                priority=priority,
            )


@receiver(post_save, sender=User)
def save_user_profile(sender, instance, **kwargs):
    if hasattr(instance, 'profile'):
        instance.profile.save()
