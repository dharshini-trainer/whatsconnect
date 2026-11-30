"""
Management command: python manage.py seed_demo
Seeds realistic demo data for a given user so the dashboard looks great on first launch.
"""
import random
from datetime import timedelta
from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from django.utils import timezone
from core.models import (
    Contact, ContactCategory, Message, MessageTemplate,
    OTPRequest, Notification, ActivityLog, Chatbot
)
from core.simulation import simulate_send


FIRST_NAMES = ['Alice', 'Bob', 'Charlie', 'Diana', 'Ethan', 'Fiona', 'George', 'Hannah',
               'Ivan', 'Julia', 'Kevin', 'Laura', 'Mike', 'Nina', 'Oscar', 'Paula']
LAST_NAMES  = ['Smith', 'Johnson', 'Williams', 'Brown', 'Jones', 'Garcia', 'Miller', 'Davis']
DOMAINS     = ['gmail.com', 'outlook.com', 'yahoo.com', 'company.com', 'business.io']


class Command(BaseCommand):
    help = 'Seed demo data for WhatsConnect (contacts, messages, OTPs, notifications)'

    def add_arguments(self, parser):
        parser.add_argument('--username', type=str, default='admin', help='Username to seed data for')
        parser.add_argument('--contacts', type=int, default=30, help='Number of contacts to create')
        parser.add_argument('--messages', type=int, default=60, help='Number of messages to create')

    def handle(self, *args, **options):
        username = options['username']
        try:
            user = User.objects.get(username=username)
        except User.DoesNotExist:
            self.stderr.write(f'User "{username}" not found. Create them first with createsuperuser.')
            return

        self.stdout.write(f'Seeding demo data for user: {username}')

        # Categories
        cat_data = [('VIP Clients', '#25D366'), ('Leads', '#60a5fa'), ('Support', '#f87171'), ('Partners', '#a78bfa')]
        categories = []
        for name, color in cat_data:
            cat, _ = ContactCategory.objects.get_or_create(user=user, name=name, defaults={'color': color})
            categories.append(cat)
        self.stdout.write('  ✓ Categories')

        # Contacts
        contacts = []
        for i in range(options['contacts']):
            fn = random.choice(FIRST_NAMES)
            ln = random.choice(LAST_NAMES)
            phone = f'+1555{random.randint(1000000, 9999999)}'
            if Contact.objects.filter(user=user, phone=phone).exists():
                continue
            c = Contact.objects.create(
                user=user, name=f'{fn} {ln}', phone=phone,
                email=f'{fn.lower()}.{ln.lower()}@{random.choice(DOMAINS)}',
                tags=random.choice(['vip', 'lead', 'customer', 'partner', 'prospect', '']),
                category=random.choice(categories),
                is_active=random.random() > 0.1,
            )
            contacts.append(c)
        self.stdout.write(f'  ✓ {len(contacts)} contacts')

        # Templates
        templates_data = [
            ('Welcome Message', 'utility', 'Hi {{name}}! 👋 Welcome to our service. We\'re excited to have you on board.\n\nReply *MENU* to see what we can help you with.'),
            ('Order Confirmation', 'notification', 'Hi {{name}}, your order has been confirmed! 🎉\n\nOrder ID: #{{order_id}}\nEstimated delivery: 3-5 business days.\n\nThank you for shopping with us!'),
            ('Payment Receipt', 'utility', 'Payment received ✅\n\nAmount: ${{amount}}\nTransaction ID: {{txn_id}}\nDate: {{date}}\n\nThank you, {{name}}!'),
            ('Appointment Reminder', 'notification', 'Hi {{name}},\n\nThis is a reminder for your appointment tomorrow at {{time}}.\n\nReply YES to confirm or NO to reschedule.'),
        ]
        tmpl_objs = []
        for name, cat, content in templates_data:
            t, _ = MessageTemplate.objects.get_or_create(
                user=user, name=name,
                defaults={'category': cat, 'content': content, 'is_active': True}
            )
            tmpl_objs.append(t)
        self.stdout.write('  ✓ Templates')

        # Messages across last 30 days
        statuses = ['sent', 'delivered', 'delivered', 'delivered', 'read', 'failed', 'pending']
        types    = ['text', 'text', 'text', 'template', 'image']
        created_msgs = 0
        now = timezone.now()
        for i in range(options['messages']):
            contact = random.choice(contacts) if contacts else None
            days_ago = random.randint(0, 29)
            created_at = now - timedelta(days=days_ago, hours=random.randint(0, 23))
            m = Message(
                user=user,
                contact=contact,
                recipient_phone=contact.phone if contact else f'+1555{random.randint(1000000,9999999)}',
                recipient_name=contact.name if contact else 'Unknown',
                message_type=random.choice(types),
                content=random.choice([
                    'Hi there! Just checking in.',
                    'Your order has been shipped.',
                    'Your OTP is 482910.',
                    'Thank you for your payment!',
                    'Appointment confirmed for tomorrow.',
                    'Welcome to our platform!',
                ]),
                status=random.choice(statuses),
                is_simulated=True,
                sent_at=created_at if random.random() > 0.2 else None,
                delivered_at=created_at + timedelta(seconds=random.randint(1,10)) if random.random() > 0.3 else None,
            )
            m.save()
            # Override created_at after save
            Message.objects.filter(pk=m.pk).update(created_at=created_at)
            created_msgs += 1
        self.stdout.write(f'  ✓ {created_msgs} messages')

        # OTPs
        for _ in range(10):
            phone = random.choice(contacts).phone if contacts else '+15550000001'
            otp = OTPRequest.objects.create(
                user=user, phone=phone,
                otp_code=OTPRequest.generate_otp(),
                purpose=random.choice(['verification','login','transaction']),
                status=random.choice(['verified','expired','verified','failed']),
                expires_at=now - timedelta(minutes=random.randint(1,120)),
                is_simulated=True,
            )
        self.stdout.write('  ✓ OTP requests')

        # Notifications
        notif_data = [
            ('Order #1042 Confirmed', 'order', 'Your order for 3x Widget Pro has been confirmed and is being processed.'),
            ('Payment Received – $299', 'payment', 'We received your payment of $299 for the Pro subscription. Thank you!'),
            ('Appointment Tomorrow 10AM', 'appointment', "Don't forget your consultation appointment tomorrow at 10:00 AM."),
            ('System Maintenance Tonight', 'alert', 'Scheduled maintenance from 2–4 AM UTC. The service may be briefly unavailable.'),
        ]
        for title, ntype, content in notif_data:
            Notification.objects.get_or_create(
                user=user, title=title,
                defaults={'notification_type': ntype, 'content': content, 'status': 'sent', 'is_read': False}
            )
        self.stdout.write('  ✓ Notifications')

        # Activity logs
        log_actions = [
            ('message_sent', 'Message sent to +15550001234'),
            ('contact_added', 'Added contact: Alice Smith'),
            ('otp_sent', 'OTP sent to +15550001234 for verification'),
            ('otp_verified', 'OTP #1 verified for +15550001234'),
            ('notification_sent', 'Notification "Order Confirmed" sent'),
        ]
        for action, desc in log_actions:
            ActivityLog.objects.create(user=user, action=action, description=desc)

        self.stdout.write(self.style.SUCCESS(f'\n✅ Demo data seeded successfully for "{username}"!'))
        self.stdout.write('   Run: python manage.py runserver  then visit http://127.0.0.1:8000/')
