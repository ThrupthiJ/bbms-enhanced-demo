import csv
import random
from datetime import timedelta
from collections import defaultdict

from django.contrib import messages
from django.contrib.auth import login
from django.core.mail import send_mail
from django.contrib.auth.decorators import login_required, user_passes_test
from django.db import transaction
from django.db.models import Q, Sum
from django.contrib.auth.models import User
from django.http import HttpResponse, HttpResponseForbidden
from django.shortcuts import get_object_or_404, render, redirect
from django.utils import timezone
from django.views.decorators.http import require_POST

from .models import (DonorScreening, ComponentSeparation, ColdStorage, Dispatch,
                     UserProfile, HospitalRequest, AuditEvent, Donation,SensorDevice, SensorReading)
from .forms import (DonorScreeningForm, ComponentSeparationForm, ColdStorageForm,
                    DispatchForm, PublicRegistrationForm, HospitalRequestForm, DonationForm)


CONFIG = {
    'donors': (DonorScreening, DonorScreeningForm, 'Donor Screening', 'donor_add'),
    'components': (ComponentSeparation, ComponentSeparationForm, 'Component Separation', 'component_add'),
    'storage': (ColdStorage, ColdStorageForm, 'Cold Storage', 'storage_add'),
    'dispatches': (Dispatch, DispatchForm, 'Dispatch Management', 'dispatch_add'),
}


def _audit(request, action, obj, description):
    ip = request.META.get('HTTP_X_FORWARDED_FOR', '').split(',')[0].strip() or request.META.get('REMOTE_ADDR')
    try:
        AuditEvent.objects.create(actor=request.user if request.user.is_authenticated else None,
            action=action, model_name=obj.__class__.__name__, object_id=str(obj.pk),
            description=description[:255], ip_address=ip or None)
    except Exception:
        # Audit logging should never hide the original successful operation.
        pass

@login_required
def dashboard(request):
    if not request.user.is_authenticated:
        return redirect('login')
    if not (request.user.is_staff or request.user.is_superuser):
        return redirect('portal')
    today = timezone.localdate()
    expiring = ColdStorage.objects.filter(expiry_date__gte=today, expiry_date__lte=today + timedelta(days=7), status='Available')
    available_units = ColdStorage.objects.filter(status='Available', expiry_date__gte=today).aggregate(total=Sum('available_units'))['total'] or 0
    monthly = defaultdict(int)
    for row in Dispatch.objects.filter(dispatch_date__gte=today - timedelta(days=5*30), status='Dispatched').values('dispatch_date', 'quantity_units'):
        monthly[row['dispatch_date'].strftime('%Y-%m')] += row['quantity_units']
    forecast = sum(monthly.values()) / max(len(monthly), 1) if monthly else 0
    return render(request, 'bloodbank/dashboard.html', {
        'donor_count': DonorScreening.objects.count(),
        'component_count': ComponentSeparation.objects.count(),
        'storage_count': ColdStorage.objects.count(),
        'dispatch_count': Dispatch.objects.count(),
        'available_units': available_units,
        'expiring_count': expiring.count(),
        'expiring_records': expiring.select_related('component')[:8],
        'pending_requests': HospitalRequest.objects.filter(status='Pending').count(),
        'recent_audit': AuditEvent.objects.select_related('actor')[:8],
        'forecast_units': round(forecast, 1),
    })


@login_required
@user_passes_test(lambda u: u.is_staff or u.is_superuser)
def _records(request, key):
    model, form_class, title, add_url = CONFIG[key]
    records = model.objects.all().order_by('-id')
    if key == 'components':
        records = records.select_related('donor', 'donation')
    elif key == 'storage':
        records = records.select_related('component', 'component__donor')
    elif key == 'dispatches':
        records = records.select_related('storage', 'storage__component')
    q = request.GET.get('q', '').strip()
    if q:
        fields = {
            'donors': Q(full_name__icontains=q) | Q(phone__icontains=q) | Q(blood_group__icontains=q),
            'components': Q(batch_number__icontains=q) | Q(component_type__icontains=q) | Q(donor__full_name__icontains=q)| Q(component_id__icontains=q) | Q(donation__donation_id__icontains=q),
            'storage': Q(storage_location__icontains=q) | Q(component__batch_number__icontains=q) | Q(status__icontains=q),
            'dispatches': Q(recipient_hospital__icontains=q) | Q(status__icontains=q) | Q(authorized_by__icontains=q),
        }
        records = records.filter(fields[key])
    if key == 'storage':
        for record in records:
            if record.expiry_date < timezone.localdate() and record.status == 'Available':
                record.display_status = 'Expired (check status)'
            else:
                record.display_status = record.status
    return render(request, 'bloodbank/records.html', {
        'records': records, 'page_title': title, 'record_type': key,
        'add_url': add_url, 'search_query': q,
    })


def donors(request): return _records(request, 'donors')
def components(request): return _records(request, 'components')
def storage(request): return _records(request, 'storage')
def dispatches(request): return _records(request, 'dispatches')


@login_required
@user_passes_test(lambda u: u.is_staff or u.is_superuser)
def _add(request, key):
    model, form_class, title, add_url = CONFIG[key]
    form = form_class(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        try:
            with transaction.atomic():
                obj = form.save(commit=False)
                if key == 'dispatches' and obj.status == 'Dispatched':
                    stock = ColdStorage.objects.select_for_update().get(pk=obj.storage_id)
                    if stock.status != 'Available' or stock.expiry_date < timezone.localdate():
                        raise ValueError('This stock is not available for dispatch or has expired.')
                    if obj.quantity_units < 1 or obj.quantity_units > stock.available_units:
                        raise ValueError(f'Only {stock.available_units} units are available in this storage record.')
                    stock.available_units -= obj.quantity_units
                    stock.save(update_fields=['available_units'])
                obj.save()
                form.save_m2m()
                _audit(request, 'CREATE', obj, f'Created {title} record')
            messages.success(request, f'{title} record saved successfully.')
            return redirect(key)
        except ValueError as exc:
            form.add_error(None, str(exc))
        except ColdStorage.DoesNotExist:
            form.add_error('storage', 'Select a valid storage record.')
    return render(request, 'bloodbank/form.html', {'form': form, 'page_title': f'Add {title} Record', 'back_url': key, 'editing': False})


def donor_add(request): return _add(request, 'donors')
def component_add(request): return _add(request, 'components')
def storage_add(request): return _add(request, 'storage')
def dispatch_add(request): return _add(request, 'dispatches')


@login_required
@user_passes_test(lambda u: u.is_staff or u.is_superuser)
def _edit(request, key, pk):
    model, form_class, title, add_url = CONFIG[key]
    obj = get_object_or_404(model, pk=pk)
    form = form_class(request.POST or None, instance=obj)
    if request.method == 'POST' and form.is_valid():
        try:
            with transaction.atomic():
                original = Dispatch.objects.select_for_update().get(pk=pk) if key == 'dispatches' else None
                old_status = original.status if original else None
                old_storage_id = original.storage_id if original else None
                old_quantity = original.quantity_units if original else 0
                updated = form.save(commit=False)
                if key == 'dispatches':
                    # Return the previous stock allocation before validating the updated dispatch.
                    if old_status == 'Dispatched':
                        old_stock = ColdStorage.objects.select_for_update().get(pk=old_storage_id)
                        old_stock.available_units += old_quantity
                        old_stock.save(update_fields=['available_units'])
                    if updated.status == 'Dispatched':
                        new_stock = ColdStorage.objects.select_for_update().get(pk=updated.storage_id)
                        if new_stock.status != 'Available' or new_stock.expiry_date < timezone.localdate():
                            raise ValueError('This stock is not available for dispatch or has expired.')
                        if updated.quantity_units < 1 or updated.quantity_units > new_stock.available_units:
                            raise ValueError(f'Only {new_stock.available_units} units are available in this storage record.')
                        new_stock.available_units -= updated.quantity_units
                        new_stock.save(update_fields=['available_units'])
                updated.save()
                form.save_m2m()
                _audit(request, 'UPDATE', updated, f'Updated {title} record')
            messages.success(request, f'{title} record updated successfully.')
            return redirect(key)
        except ValueError as exc:
            form.add_error(None, str(exc))
        except ColdStorage.DoesNotExist:
            form.add_error('storage', 'Select a valid storage record.')
    return render(request, 'bloodbank/form.html', {'form': form, 'page_title': f'Edit {title} Record', 'back_url': key, 'editing': True})


def donor_edit(request, pk): return _edit(request, 'donors', pk)
def component_edit(request, pk): return _edit(request, 'components', pk)
def storage_edit(request, pk): return _edit(request, 'storage', pk)
def dispatch_edit(request, pk): return _edit(request, 'dispatches', pk)


@login_required
@user_passes_test(lambda u: u.is_staff or u.is_superuser)
@require_POST
def _delete(request, key, pk):
    model, form_class, title, add_url = CONFIG[key]
    obj = get_object_or_404(model, pk=pk)
    try:
        with transaction.atomic():
            if key == 'dispatches' and obj.status == 'Dispatched':
                stock = ColdStorage.objects.select_for_update().get(pk=obj.storage_id)
                stock.available_units += obj.quantity_units
                stock.save(update_fields=['available_units'])
            _audit(request, 'DELETE', obj, f'Deleted {title} record')
            obj.delete()
        messages.success(request, f'{title} record deleted.')
    except Exception:
        messages.error(request, 'This record cannot be deleted because another record depends on it. Keep the history and edit its status instead.')
    return redirect(key)


def donor_delete(request, pk): return _delete(request, 'donors', pk)
def component_delete(request, pk): return _delete(request, 'components', pk)
def storage_delete(request, pk): return _delete(request, 'storage', pk)
def dispatch_delete(request, pk): return _delete(request, 'dispatches', pk)


@login_required
@user_passes_test(lambda u: u.is_staff or u.is_superuser)
def reports(request):
    today = timezone.localdate()
    return render(request, 'bloodbank/reports.html', {
        'donors': DonorScreening.objects.count(),
        'eligible_donors': DonorScreening.objects.filter(screening_status='Eligible').count(),
        'components': ComponentSeparation.objects.count(),
        'available_units': ColdStorage.objects.filter(status='Available', expiry_date__gte=today).aggregate(n=Sum('available_units'))['n'] or 0,
        'expiring': ColdStorage.objects.filter(expiry_date__gte=today, expiry_date__lte=today + timedelta(days=7)).count(),
        'dispatches': Dispatch.objects.count(),
        'fulfilled': Dispatch.objects.filter(status='Dispatched').count(),
        'requests': HospitalRequest.objects.count(),
    })


@login_required
@user_passes_test(lambda u: u.is_staff or u.is_superuser)
def export_report(request):
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="bbms_inventory_report.csv"'
    writer = csv.writer(response)
    writer.writerow(['Storage ID', 'Batch', 'Component', 'Blood Group', 'Location', 'Expiry Date', 'Available Units', 'Status'])
    for s in ColdStorage.objects.select_related('component', 'component__donor').order_by('expiry_date'):
        writer.writerow([s.pk, s.component.batch_number, s.component.get_component_type_display(), s.component.donor.blood_group, s.storage_location, s.expiry_date, s.available_units, s.status])
    _audit(request, 'EXPORT', ColdStorage(), 'Exported inventory CSV')
    return response


def qr_label(request, storage_id):
    if not request.user.is_authenticated or not (request.user.is_staff or request.user.is_superuser):
        return HttpResponseForbidden('Staff access required.')
    try:
        import qrcode
        import qrcode.image.svg
        storage_obj = get_object_or_404(ColdStorage.objects.select_related('component'), pk=storage_id)
        factory = qrcode.image.svg.SvgPathImage
        qr = qrcode.make(f'BBMS-STORAGE:{storage_obj.pk}:BATCH:{storage_obj.component.batch_number}', image_factory=factory)
        response = HttpResponse(content_type='image/svg+xml')
        qr.save(response)
        return response
    except ImportError:
        return HttpResponse('QR feature needs the qrcode package. Install it with: pip install qrcode', status=501)


def register(request):
    form = PublicRegistrationForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        with transaction.atomic():
            user = form.save()
            role = form.cleaned_data['role']
            UserProfile.objects.create(user=user, role=role,
                organization_name=form.cleaned_data.get('organization_name', ''),
                phone=form.cleaned_data.get('phone', ''), approved=(role == 'donor'))
            if role == 'donor':
                DonorScreening.objects.create(
                    user=user, full_name=(user.get_full_name() or user.username),
                    age=form.cleaned_data['age'], phone=form.cleaned_data['phone'],
                    blood_group=form.cleaned_data['blood_group'],
                    screening_date=timezone.localdate(), screening_status='Pending')
        messages.success(request, 'Account created. Hospital accounts require staff approval before requests can be reviewed.')
        return redirect('login')
    return render(request, 'registration/register.html', {'form': form})


@login_required
def portal(request):
    profile, _ = UserProfile.objects.get_or_create(user=request.user, defaults={'role': 'staff' if request.user.is_staff else 'donor', 'approved': request.user.is_staff})
    if request.user.is_staff or request.user.is_superuser:
        profile.role = 'staff'
        profile.approved = True
    if profile.role == 'hospital':
        requests = HospitalRequest.objects.filter(hospital_user=request.user)
        return render(request, 'bloodbank/portal.html', {'profile': profile, 'requests': requests, 'donor_record': None})
    donor_record = DonorScreening.objects.filter(user=request.user).first() if profile.role == 'donor' else None
    return render(request, 'bloodbank/portal.html', {'profile': profile, 'requests': [], 'donor_record': donor_record})


@login_required
def hospital_request_add(request):
    profile, _ = UserProfile.objects.get_or_create(user=request.user, defaults={'role': 'donor'})
    if profile.role != 'hospital' or not profile.approved:
        messages.error(request, 'Only approved hospital accounts can submit requests.')
        return redirect('portal')
    form = HospitalRequestForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        obj = form.save(commit=False)
        obj.hospital_user = request.user
        obj.hospital_name = profile.organization_name or obj.hospital_name
        obj.save()
        _audit(request, 'CREATE', obj, 'Hospital submitted blood request')
        messages.success(request, 'Request submitted for review.')
        staff_emails = list(User.objects.filter(is_staff=True, is_active=True).exclude(email='').values_list('email', flat=True))
        if staff_emails:
            try:
                send_mail('BBMS: New hospital blood request',
                    f'{obj.hospital_name} submitted a {obj.urgency.lower()} request for {obj.quantity_units} units of {obj.blood_group} {obj.get_component_type_display()}. Review it in the BBMS staff portal.',
                    None, staff_emails, fail_silently=True)
            except Exception:
                pass
        return redirect('portal')
    return render(request, 'bloodbank/form.html', {'form': form, 'page_title': 'Request Blood Components', 'back_url': 'portal', 'editing': False})


@login_required
@user_passes_test(lambda u: u.is_staff or u.is_superuser)
def hospital_requests(request):
    items = HospitalRequest.objects.select_related('hospital_user').all()
    status = request.GET.get('status')
    if status in {'Pending', 'Approved', 'Fulfilled', 'Rejected'}:
        items = items.filter(status=status)
    return render(request, 'bloodbank/hospital_requests.html', {'requests': items, 'selected_status': status, 'status_choices': ['Pending', 'Approved', 'Fulfilled', 'Rejected']})


@login_required
@user_passes_test(lambda u: u.is_staff or u.is_superuser)
@require_POST
def hospital_request_review(request, pk):
    obj = get_object_or_404(HospitalRequest, pk=pk)
    new_status = request.POST.get('status')
    if new_status not in {'Approved', 'Fulfilled', 'Rejected'}:
        messages.error(request, 'Invalid status.')
    else:
        obj.status = new_status
        obj.reviewed_by = request.user
        obj.review_note = request.POST.get('review_note', '')[:250]
        obj.save(update_fields=['status', 'reviewed_by', 'review_note'])
        _audit(request, 'REVIEW', obj, f'Hospital request changed to {new_status}')
        messages.success(request, 'Request status updated.')
        if obj.hospital_user.email:
            send_mail('BBMS: Hospital request status updated',
                f'Your request for {obj.quantity_units} units of {obj.blood_group} {obj.get_component_type_display()} is now {obj.status}. {obj.review_note}',
                None, [obj.hospital_user.email], fail_silently=True)
    return redirect('hospital_requests')


@login_required
@user_passes_test(lambda u: u.is_staff or u.is_superuser)
@login_required
@user_passes_test(lambda u: u.is_staff or u.is_superuser)
def audit_log(request):
    return render(request, 'bloodbank/audit_log.html', {'events': AuditEvent.objects.select_related('actor')[:200]})
@login_required
@user_passes_test(lambda u: u.is_staff or u.is_superuser)
def donation_add(request):
    form = DonationForm(request.POST or None)

    if request.method == 'POST' and form.is_valid():
        donation = form.save(commit=False)
        donation.recorded_by = request.user
        donation.save()

        _audit(
            request,
            'CREATE',
            donation,
            f'Donation {donation.donation_id} recorded'
        )

        messages.success(
            request,
            f'Donation recorded successfully. ID: {donation.donation_id}'
        )
        return redirect('donation_add')

    return render(request, 'bloodbank/form.html', {
        'form': form,
        'page_title': 'Record New Donation',
        'back_url': 'donors',
        'editing': False,
    })
@login_required
@user_passes_test(lambda u: u.is_staff or u.is_superuser)
def donations(request):
    query = request.GET.get('q', '').strip()

    records = Donation.objects.select_related(
        'donor', 'recorded_by'
    ).order_by('-donation_date', '-created_at')

    if query:
        records = records.filter(
            Q(donation_id__icontains=query) |
            Q(donor__full_name__icontains=query) |
            Q(donor__phone__icontains=query) |
            Q(collection_site__icontains=query)
        )

    return render(request, 'bloodbank/donations.html', {
        'donations': records,
        'search_query': query,
        'total_donations': records.count(),
    })
@login_required
@user_passes_test(lambda u: u.is_staff or u.is_superuser)
def component_traceability(request, pk):
    component = get_object_or_404(
        ComponentSeparation.objects.select_related(
            'donor', 'donation'
        ),
        pk=pk
    )

    storage_records = ColdStorage.objects.filter(
        component=component
    ).order_by('-id')

    dispatch_records = Dispatch.objects.filter(
        storage__component=component
    ).select_related('storage').order_by('-dispatch_date', '-id')

    return render(request, 'bloodbank/traceability.html', {
        'component': component,
        'storage_records': storage_records,
        'dispatch_records': dispatch_records,
    })

@login_required
@user_passes_test(lambda u: u.is_staff or u.is_superuser)
def iot_monitoring(request):

    devices = SensorDevice.objects.select_related(
        'storage'
    ).filter(is_active=True).order_by('sensor_code')

    # Generate new simulated readings when the button is clicked.
    if request.method == 'POST':
        created = 0

        for device in devices:
            minimum = float(device.min_temperature)
            maximum = float(device.max_temperature)

            # 80% normal readings; 20% alert demonstrations.
            chance = random.random()

            if chance < 0.8:
                temperature = random.uniform(minimum, maximum)
            elif chance < 0.9:
                temperature = maximum + random.uniform(0.5, 2.0)
            else:
                temperature = minimum - random.uniform(0.5, 1.5)

            humidity = random.uniform(40, 80)

            SensorReading.objects.create(
                device=device,
                temperature=f'{temperature:.2f}',
                humidity=f'{humidity:.2f}'
            )
            created += 1

        if created:
            messages.success(
                request,
                f'{created} simulated sensor reading(s) generated.'
            )
        else:
            messages.warning(request, 'No active sensors found.')

        return redirect('iot_monitoring')

    devices = list(devices)

    for device in devices:
        device.latest_reading = device.readings.order_by(
            '-recorded_at'
        ).first()

    recent_readings = SensorReading.objects.select_related(
        'device', 'device__storage'
    ).order_by('-recorded_at')[:25]

    alert_count = SensorReading.objects.filter(
        alert_status__in=['High', 'Low']
    ).count()

    return render(request, 'bloodbank/iot_monitoring.html', {
        'devices': devices,
        'recent_readings': recent_readings,
        'active_sensors': len(devices),
        'total_readings': SensorReading.objects.count(),
        'alert_count': alert_count,
    })
