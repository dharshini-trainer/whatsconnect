from django.shortcuts import render, redirect
from django.contrib.auth import login, logout, authenticate, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.views.decorators.http import require_http_methods
from core.forms import RegisterForm, LoginForm, ProfileUpdateForm, CustomPasswordChangeForm
from core.models import ActivityLog


def register_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    if request.method == 'POST':
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            ActivityLog.objects.create(
                user=user, action='login',
                description='Account created and logged in'
            )
            messages.success(request, f'Welcome to WhatsConnect, {user.first_name}! Your account is ready.')
            return redirect('dashboard')
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = RegisterForm()
    return render(request, 'auth/register.html', {'form': form})


def login_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    if request.method == 'POST':
        form = LoginForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            remember = form.cleaned_data.get('remember_me')
            if not remember:
                request.session.set_expiry(0)
            login(request, user)
            ActivityLog.objects.create(
                user=user, action='login',
                description=f'Logged in from {request.META.get("REMOTE_ADDR", "unknown")}'
            )
            next_url = request.GET.get('next', 'dashboard')
            messages.success(request, f'Welcome back, {user.first_name or user.username}!')
            return redirect(next_url)
        else:
            messages.error(request, 'Invalid username or password.')
    else:
        form = LoginForm()
    return render(request, 'auth/login.html', {'form': form})


@login_required
def logout_view(request):
    ActivityLog.objects.create(
        user=request.user, action='logout',
        description='User logged out'
    )
    logout(request)
    messages.info(request, 'You have been logged out.')
    return redirect('login')


@login_required
def profile_view(request):
    profile = request.user.profile
    if request.method == 'POST':
        form = ProfileUpdateForm(request.POST, request.FILES, instance=profile, user=request.user)
        if form.is_valid():
            profile = form.save(commit=False)
            # Save User fields
            user = request.user
            user.first_name = form.cleaned_data['first_name']
            user.last_name = form.cleaned_data['last_name']
            user.email = form.cleaned_data['email']
            user.save()
            profile.save()
            messages.success(request, 'Profile updated successfully.')
            return redirect('profile')
        else:
            messages.error(request, 'Please fix the errors below.')
    else:
        form = ProfileUpdateForm(instance=profile, user=request.user)

    pw_form = CustomPasswordChangeForm(user=request.user)
    return render(request, 'auth/profile.html', {'form': form, 'pw_form': pw_form})


@login_required
@require_http_methods(['POST'])
def change_password_view(request):
    form = CustomPasswordChangeForm(user=request.user, data=request.POST)
    if form.is_valid():
        form.save()
        update_session_auth_hash(request, form.user)
        messages.success(request, 'Password changed successfully.')
    else:
        for field, errors in form.errors.items():
            for error in errors:
                messages.error(request, f'{field}: {error}')
    return redirect('profile')


@login_required
@require_http_methods(['POST'])
def toggle_theme_view(request):
    profile = request.user.profile
    profile.theme = 'light' if profile.theme == 'dark' else 'dark'
    profile.save()
    return redirect(request.META.get('HTTP_REFERER', 'dashboard'))
