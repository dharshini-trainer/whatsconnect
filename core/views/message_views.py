import json
import urllib.request
import urllib.error
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import JsonResponse
from django.utils import timezone
from django.conf import settings
from core.models import Message, MessageTemplate, Contact, ContactCategory, ActivityLog
from core.forms import SendMessageForm, MessageTemplateForm, BulkMessageForm
from core.simulation import simulate_send, simulate_bulk_send


# ---------------------------------------------------------------------------
# Message List
# ---------------------------------------------------------------------------

@login_required
def message_list_view(request):
    qs = Message.objects.filter(user=request.user)
    search = request.GET.get('q', '')
    status_filter = request.GET.get('status', '')
    type_filter = request.GET.get('type', '')

    if search:
        qs = qs.filter(
            Q(recipient_phone__icontains=search) |
            Q(recipient_name__icontains=search) |
            Q(content__icontains=search)
        )
    if status_filter:
        qs = qs.filter(status=status_filter)
    if type_filter:
        qs = qs.filter(message_type=type_filter)

    paginator = Paginator(qs, 15)
    page_messages = paginator.get_page(request.GET.get('page', 1))

    total = Message.objects.filter(user=request.user)
    stats = {
        'total':     total.count(),
        'sent':      total.filter(status='sent').count(),
        'delivered': total.filter(status='delivered').count(),
        'failed':    total.filter(status='failed').count(),
        'scheduled': total.filter(status='scheduled').count(),
    }

    form = SendMessageForm(user=request.user)
    contacts   = Contact.objects.filter(user=request.user, is_active=True)[:100]
    categories = ContactCategory.objects.filter(user=request.user)

    context = {
        'page_title':    'Messages',
        'messages_list': page_messages,
        'form':          form,
        'stats':         stats,
        'contacts':      contacts,
        'categories':    categories,
        'search':        search,
        'status_filter': status_filter,
        'type_filter':   type_filter,
        'status_choices': Message.STATUS_CHOICES,
        'type_choices':   Message.TYPE_CHOICES,
    }
    return render(request, 'messages/message_list.html', context)


# ---------------------------------------------------------------------------
# Send Message (simulated or real)
# ---------------------------------------------------------------------------

@login_required
def send_message_view(request):
    if request.method == 'POST':
        form = SendMessageForm(request.POST, request.FILES, user=request.user)
        if form.is_valid():
            msg = form.save(commit=False)
            msg.user = request.user

            contact = Contact.objects.filter(user=request.user, phone=msg.recipient_phone).first()
            if contact:
                msg.contact = contact
                if not msg.recipient_name:
                    msg.recipient_name = contact.name

            if msg.scheduled_at and msg.scheduled_at > timezone.now():
                msg.status = 'scheduled'
                msg.save()
                messages.success(request, f'Message scheduled for {msg.scheduled_at.strftime("%b %d, %Y %H:%M")}.')
                return redirect('message_list')

            msg.status = 'pending'
            msg.save()
            result = simulate_send(msg)

            if result['success']:
                messages.success(request, f'Message sent to {msg.recipient_phone}! Status: {msg.status}')
            else:
                messages.error(request, f'Message failed: {result.get("error")}')
        else:
            for field, errs in form.errors.items():
                for e in errs:
                    messages.error(request, f'{field}: {e}')
    return redirect('message_list')


# ---------------------------------------------------------------------------
# Send Real WhatsApp Template from browser
# ---------------------------------------------------------------------------

@login_required
def send_whatsapp_template_view(request):
    """Send a real WhatsApp approved template message directly from the browser."""
    if request.method == 'POST':
        phone         = request.POST.get('phone', '').strip()
        template_name = request.POST.get('template_name', 'hello_world')
        language      = request.POST.get('language', 'en_US')

        if not phone:
            messages.error(request, 'Phone number is required.')
            return redirect('message_list')

        # Normalize phone number
        phone = phone.replace(' ', '').replace('-', '').replace('(', '').replace(')', '')
        if not phone.startswith('+'):
            phone = '+' + phone

        phone_number_id = getattr(settings, 'WHATSAPP_PHONE_NUMBER_ID', '')
        access_token    = getattr(settings, 'WHATSAPP_ACCESS_TOKEN', '')

        if not phone_number_id or not access_token:
            messages.error(request, 'No API credentials configured. Go to API Integration to set them up.')
            return redirect('message_list')

        payload = {
            "messaging_product": "whatsapp",
            "to": phone,
            "type": "template",
            "template": {
                "name": template_name,
                "language": {"code": language}
            }
        }

        url  = f"https://graph.facebook.com/v25.0/{phone_number_id}/messages"
        body = json.dumps(payload).encode()
        req  = urllib.request.Request(url, data=body, method='POST')
        req.add_header('Authorization', f'Bearer {access_token}')
        req.add_header('Content-Type', 'application/json')

        try:
            r    = urllib.request.urlopen(req, timeout=15)
            data = json.loads(r.read().decode())
            waid = data.get('messages', [{}])[0].get('id', '')

            Message.objects.create(
                user=request.user,
                recipient_phone=phone,
                message_type='template',
                content=f'[WhatsApp Template: {template_name}]',
                status='sent',
                whatsapp_message_id=waid,
                is_simulated=False,
            )
            ActivityLog.objects.create(
                user=request.user,
                action='message_sent',
                description=f'WhatsApp template "{template_name}" sent to {phone}',
                metadata={'waid': waid, 'template': template_name}
            )
            messages.success(
                request,
                f'✅ WhatsApp template "{template_name}" sent to {phone}! Check your phone now.'
            )

        except urllib.error.HTTPError as e:
            err       = json.loads(e.read().decode())
            error_msg = err.get('error', {}).get('message', 'Unknown error')
            messages.error(request, f'❌ WhatsApp failed: {error_msg}')

        except Exception as e:
            messages.error(request, f'❌ Error: {str(e)}')

    return redirect('message_list')


# ---------------------------------------------------------------------------
# Retry & Delete
# ---------------------------------------------------------------------------

@login_required
def message_retry_view(request, pk):
    msg = get_object_or_404(Message, pk=pk, user=request.user)
    if msg.status == 'failed':
        msg.status      = 'pending'
        msg.error_message = ''
        msg.retry_count += 1
        msg.save()
        result = simulate_send(msg)
        if result['success']:
            messages.success(request, f'Retry successful! Status: {msg.status}')
        else:
            messages.error(request, f'Retry failed: {result.get("error")}')
    else:
        messages.warning(request, 'Only failed messages can be retried.')
    return redirect('message_list')


@login_required
def message_delete_view(request, pk):
    msg = get_object_or_404(Message, pk=pk, user=request.user)
    if request.method == 'POST':
        msg.delete()
        messages.success(request, 'Message deleted.')
    return redirect('message_list')


# ---------------------------------------------------------------------------
# Bulk Send
# ---------------------------------------------------------------------------

@login_required
def bulk_message_view(request):
    if request.method == 'POST':
        form = BulkMessageForm(request.POST, user=request.user)
        if form.is_valid():
            rtype       = form.cleaned_data['recipient_type']
            content     = form.cleaned_data['content']
            contacts_qs = Contact.objects.filter(user=request.user, is_active=True)

            if rtype == 'category':
                cat = form.cleaned_data.get('category')
                if cat:
                    contacts_qs = contacts_qs.filter(category=cat)
            elif rtype == 'tag':
                tag = form.cleaned_data.get('tag')
                if tag:
                    contacts_qs = contacts_qs.filter(tags__icontains=tag)

            bulk_msgs = []
            for contact in contacts_qs:
                personalized = content.replace('{{name}}', contact.name).replace('{{phone}}', contact.phone)
                m = Message.objects.create(
                    user=request.user,
                    contact=contact,
                    recipient_phone=contact.phone,
                    recipient_name=contact.name,
                    message_type='bulk',
                    content=personalized,
                    status='pending',
                    is_simulated=True,
                )
                bulk_msgs.append(m)

            results = simulate_bulk_send(bulk_msgs)
            messages.success(
                request,
                f'Bulk send complete: {results["sent"]} sent, {results["delivered"]} delivered, '
                f'{results["failed"]} failed out of {results["total"]} contacts.'
            )
        else:
            for field, errs in form.errors.items():
                for e in errs:
                    messages.error(request, e)
    return redirect('message_list')


# ---------------------------------------------------------------------------
# Message Templates (CRUD)
# ---------------------------------------------------------------------------

@login_required
def template_list_view(request):
    templates = MessageTemplate.objects.filter(user=request.user)
    form = MessageTemplateForm()
    context = {
        'page_title': 'Message Templates',
        'templates': templates,
        'form': form,
    }
    return render(request, 'messages/template_list.html', context)


@login_required
def template_add_view(request):
    if request.method == 'POST':
        form = MessageTemplateForm(request.POST)
        if form.is_valid():
            t = form.save(commit=False)
            t.user = request.user
            t.save()
            messages.success(request, f'Template "{t.name}" created.')
        else:
            for field, errs in form.errors.items():
                for e in errs:
                    messages.error(request, e)
    return redirect('template_list')


@login_required
def template_edit_view(request, pk):
    template = get_object_or_404(MessageTemplate, pk=pk, user=request.user)
    if request.method == 'POST':
        form = MessageTemplateForm(request.POST, instance=template)
        if form.is_valid():
            form.save()
            messages.success(request, 'Template updated.')
            return redirect('template_list')
    else:
        form = MessageTemplateForm(instance=template)
    return render(request, 'messages/template_edit.html', {
        'form': form, 'template': template, 'page_title': 'Edit Template'
    })


@login_required
def template_delete_view(request, pk):
    template = get_object_or_404(MessageTemplate, pk=pk, user=request.user)
    if request.method == 'POST':
        name = template.name
        template.delete()
        messages.success(request, f'Template "{name}" deleted.')
    return redirect('template_list')


@login_required
def template_detail_api(request, pk):
    t = get_object_or_404(MessageTemplate, pk=pk, user=request.user)
    return JsonResponse({
        'id': t.id, 'name': t.name,
        'content': t.content, 'quick_replies': t.quick_replies
    })
