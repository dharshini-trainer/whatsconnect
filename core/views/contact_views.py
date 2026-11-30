import csv
import io
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import HttpResponse, JsonResponse
from django.core.paginator import Paginator
from django.db.models import Q
from core.models import Contact, ContactCategory, ActivityLog
from core.forms import ContactForm, ContactCategoryForm, ContactImportForm


@login_required
def contact_list_view(request):
    qs = Contact.objects.filter(user=request.user)
    search = request.GET.get('q', '')
    category_id = request.GET.get('category', '')
    tag = request.GET.get('tag', '')

    if search:
        qs = qs.filter(Q(name__icontains=search) | Q(phone__icontains=search) | Q(email__icontains=search))
    if category_id:
        qs = qs.filter(category_id=category_id)
    if tag:
        qs = qs.filter(tags__icontains=tag)

    paginator = Paginator(qs, 15)
    page = request.GET.get('page', 1)
    contacts = paginator.get_page(page)

    categories = ContactCategory.objects.filter(user=request.user)
    form = ContactForm(user=request.user)
    cat_form = ContactCategoryForm()

    # Collect all unique tags
    all_tags = set()
    for c in Contact.objects.filter(user=request.user):
        all_tags.update(c.tag_list())

    context = {
        'page_title': 'Contacts',
        'contacts': contacts,
        'categories': categories,
        'form': form,
        'cat_form': cat_form,
        'import_form': ContactImportForm(user=request.user),
        'search': search,
        'selected_category': category_id,
        'selected_tag': tag,
        'all_tags': sorted(all_tags),
        'total_count': Contact.objects.filter(user=request.user).count(),
        'active_count': Contact.objects.filter(user=request.user, is_active=True).count(),
    }
    return render(request, 'contacts/contact_list.html', context)


@login_required
def contact_add_view(request):
    if request.method == 'POST':
        form = ContactForm(request.POST, user=request.user)
        if form.is_valid():
            contact = form.save(commit=False)
            contact.user = request.user
            contact.save()
            ActivityLog.objects.create(
                user=request.user, action='contact_added',
                description=f'Added contact: {contact.name} ({contact.phone})'
            )
            messages.success(request, f'Contact "{contact.name}" added successfully.')
            return redirect('contact_list')
        else:
            for field, errs in form.errors.items():
                for e in errs:
                    messages.error(request, f'{field}: {e}')
    return redirect('contact_list')


@login_required
def contact_edit_view(request, pk):
    contact = get_object_or_404(Contact, pk=pk, user=request.user)
    if request.method == 'POST':
        form = ContactForm(request.POST, instance=contact, user=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, f'Contact "{contact.name}" updated.')
            return redirect('contact_list')
        else:
            for field, errs in form.errors.items():
                for e in errs:
                    messages.error(request, f'{field}: {e}')
    else:
        form = ContactForm(instance=contact, user=request.user)
    categories = ContactCategory.objects.filter(user=request.user)
    return render(request, 'contacts/contact_edit.html', {
        'form': form, 'contact': contact,
        'categories': categories, 'page_title': 'Edit Contact'
    })


@login_required
def contact_delete_view(request, pk):
    contact = get_object_or_404(Contact, pk=pk, user=request.user)
    if request.method == 'POST':
        name = contact.name
        contact.delete()
        ActivityLog.objects.create(
            user=request.user, action='contact_deleted',
            description=f'Deleted contact: {name}'
        )
        messages.success(request, f'Contact "{name}" deleted.')
    return redirect('contact_list')


@login_required
def contact_import_view(request):
    if request.method == 'POST':
        form = ContactImportForm(request.POST, request.FILES, user=request.user)
        if form.is_valid():
            csv_file = request.FILES['csv_file']
            category = form.cleaned_data.get('category')

            if not csv_file.name.endswith('.csv'):
                messages.error(request, 'Please upload a valid CSV file.')
                return redirect('contact_list')

            decoded = csv_file.read().decode('utf-8')
            reader = csv.DictReader(io.StringIO(decoded))

            added = 0
            skipped = 0
            errors = []

            for row in reader:
                name = row.get('name', '').strip()
                phone = row.get('phone', '').strip()
                email = row.get('email', '').strip()
                tags = row.get('tags', '').strip()

                if not name or not phone:
                    skipped += 1
                    continue

                if Contact.objects.filter(user=request.user, phone=phone).exists():
                    skipped += 1
                    continue

                try:
                    Contact.objects.create(
                        user=request.user,
                        name=name, phone=phone,
                        email=email, tags=tags,
                        category=category
                    )
                    added += 1
                except Exception as e:
                    errors.append(str(e))
                    skipped += 1

            ActivityLog.objects.create(
                user=request.user, action='bulk_import',
                description=f'Imported {added} contacts (skipped {skipped})'
            )
            messages.success(request, f'Import complete: {added} added, {skipped} skipped.')
        else:
            messages.error(request, 'Invalid form submission.')
    return redirect('contact_list')


@login_required
def contact_export_view(request):
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="contacts.csv"'
    writer = csv.writer(response)
    writer.writerow(['name', 'phone', 'email', 'tags', 'category', 'notes', 'created_at'])
    for c in Contact.objects.filter(user=request.user):
        writer.writerow([
            c.name, c.phone, c.email, c.tags,
            c.category.name if c.category else '',
            c.notes,
            c.created_at.strftime('%Y-%m-%d %H:%M')
        ])
    return response


@login_required
def category_add_view(request):
    if request.method == 'POST':
        form = ContactCategoryForm(request.POST)
        if form.is_valid():
            cat = form.save(commit=False)
            cat.user = request.user
            cat.save()
            messages.success(request, f'Category "{cat.name}" created.')
        else:
            for field, errs in form.errors.items():
                for e in errs:
                    messages.error(request, e)
    return redirect('contact_list')


@login_required
def contact_detail_api(request, pk):
    """Return contact JSON for edit modal."""
    contact = get_object_or_404(Contact, pk=pk, user=request.user)
    return JsonResponse({
        'id': contact.id,
        'name': contact.name,
        'phone': contact.phone,
        'email': contact.email,
        'tags': contact.tags,
        'category': contact.category_id,
        'notes': contact.notes,
        'is_active': contact.is_active,
    })
