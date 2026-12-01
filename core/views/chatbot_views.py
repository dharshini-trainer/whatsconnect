import json
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt, ensure_csrf_cookie
from django.middleware.csrf import get_token
from django.views.decorators.http import require_http_methods
from core.models import Chatbot, ChatbotRule, ChatSession, ChatMessage, ActivityLog
from core.forms import ChatbotForm, ChatbotRuleForm


@login_required
def chatbot_list_view(request):
    chatbots = Chatbot.objects.filter(user=request.user).prefetch_related('rules')
    form = ChatbotForm()
    context = {
        'page_title': 'Chatbot Manager',
        'chatbots': chatbots,
        'form': form,
        'total_bots': chatbots.count(),
        'active_bots': chatbots.filter(is_active=True).count(),
        'total_rules': ChatbotRule.objects.filter(chatbot__user=request.user).count(),
    }
    return render(request, 'chatbot/chatbot_list.html', context)


@login_required
def chatbot_add_view(request):
    if request.method == 'POST':
        form = ChatbotForm(request.POST)
        if form.is_valid():
            bot = form.save(commit=False)
            bot.user = request.user
            bot.save()
            messages.success(request, f'Chatbot "{bot.name}" created.')
        else:
            for field, errs in form.errors.items():
                for e in errs:
                    messages.error(request, e)
    return redirect('chatbot_list')


@login_required
def chatbot_edit_view(request, pk):
    bot = get_object_or_404(Chatbot, pk=pk, user=request.user)
    if request.method == 'POST':
        form = ChatbotForm(request.POST, instance=bot)
        if form.is_valid():
            form.save()
            messages.success(request, f'Chatbot "{bot.name}" updated.')
            return redirect('chatbot_detail', pk=bot.pk)
    else:
        form = ChatbotForm(instance=bot)
    return render(request, 'chatbot/chatbot_edit.html', {
        'form': form, 'bot': bot, 'page_title': f'Edit {bot.name}'
    })


@login_required
def chatbot_detail_view(request, pk):
    bot = get_object_or_404(Chatbot, pk=pk, user=request.user)
    rules = bot.rules.all()
    rule_form = ChatbotRuleForm()
    context = {
        'page_title': bot.name,
        'bot': bot,
        'rules': rules,
        'rule_form': rule_form,
    }
    return render(request, 'chatbot/chatbot_detail.html', context)


@login_required
def chatbot_delete_view(request, pk):
    bot = get_object_or_404(Chatbot, pk=pk, user=request.user)
    if request.method == 'POST':
        name = bot.name
        bot.delete()
        messages.success(request, f'Chatbot "{name}" deleted.')
    return redirect('chatbot_list')


@login_required
def rule_add_view(request, bot_pk):
    bot = get_object_or_404(Chatbot, pk=bot_pk, user=request.user)
    if request.method == 'POST':
        form = ChatbotRuleForm(request.POST)
        if form.is_valid():
            rule = form.save(commit=False)
            rule.chatbot = bot
            rule.save()
            messages.success(request, f'Rule added: "{rule.keyword}"')
        else:
            for field, errs in form.errors.items():
                for e in errs:
                    messages.error(request, e)
    return redirect('chatbot_detail', pk=bot_pk)


@login_required
def rule_delete_view(request, pk):
    rule = get_object_or_404(ChatbotRule, pk=pk, chatbot__user=request.user)
    bot_pk = rule.chatbot.pk
    if request.method == 'POST':
        rule.delete()
        messages.success(request, 'Rule deleted.')
    return redirect('chatbot_detail', pk=bot_pk)


# ---------------------------------------------------------------------------
# Chatbot Simulator (AJAX)
# ---------------------------------------------------------------------------

@login_required
@ensure_csrf_cookie
def chatbot_simulator_view(request, pk):
    bot = get_object_or_404(Chatbot, pk=pk, user=request.user)
    return render(request, 'chatbot/chatbot_simulator.html', {
        'bot': bot, 'page_title': f'Simulator – {bot.name}'
    })


@login_required
@require_http_methods(['POST'])
def chatbot_chat_api(request, pk):
    """Process a user message and return the bot response."""
    bot = get_object_or_404(Chatbot, pk=pk, user=request.user)
    try:
        data = json.loads(request.body)
        user_msg = data.get('message', '').strip()
        session_id = data.get('session_id')
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON'}, status=400)

    if not user_msg:
        return JsonResponse({'error': 'Empty message'}, status=400)

    # Get or create session
    if session_id:
        session = ChatSession.objects.filter(pk=session_id, chatbot=bot).first()
    else:
        session = None

    if not session:
        session = ChatSession.objects.create(
            user=request.user,
            chatbot=bot,
            contact_phone='simulator',
            contact_name='Simulator User',
        )

    # Store user message
    ChatMessage.objects.create(session=session, sender='user', content=user_msg)

    # Find matching rule
    lower_msg = user_msg.lower()
    matched_rule = None
    for rule in bot.rules.filter(is_active=True).order_by('-priority'):
        if rule.keyword.lower() in lower_msg:
            matched_rule = rule
            break

    if matched_rule:
        bot_response = matched_rule.response
        quick_replies = matched_rule.quick_reply_list()
    else:
        bot_response = bot.fallback_message
        quick_replies = []

    # Store bot response
    bot_msg = ChatMessage.objects.create(
        session=session, sender='bot',
        content=bot_response, matched_rule=matched_rule
    )

    ActivityLog.objects.create(
        user=request.user, action='chatbot_reply',
        description=f'Bot replied to "{user_msg[:50]}"',
        metadata={'bot_id': bot.pk, 'session_id': session.pk}
    )

    return JsonResponse({
        'response': bot_response,
        'quick_replies': quick_replies,
        'session_id': session.pk,
        'matched_rule': matched_rule.keyword if matched_rule else None,
    })
