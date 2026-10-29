from django.conf import settings
from django.db import models
from django.utils import timezone


class DonorScreening(models.Model):
    BLOOD_GROUPS = [
        ('A+', 'A+'), ('A-', 'A-'), ('B+', 'B+'), ('B-', 'B-'),
        ('AB+', 'AB+'), ('AB-', 'AB-'), ('O+', 'O+'), ('O-', 'O-'),
    ]
    SCREENING_STATUSES = [('Pending', 'Pending'), ('Eligible', 'Eligible'), ('Ineligible', 'Ineligible')]
    user = models.OneToOneField(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='donor_screening')
    full_name = models.CharField(max_length=100)
    age = models.PositiveIntegerField()
    phone = models.CharField(max_length=15)
    blood_group = models.CharField(max_length=3, choices=BLOOD_GROUPS)
    screening_date = models.DateField()
    screening_status = models.CharField(max_length=15, choices=SCREENING_STATUSES, default='Pending')

    def __str__(self):
        return self.full_name


class ComponentSeparation(models.Model):
    COMPONENT_TYPES = [('RBC', 'Red Blood Cells'), ('Plasma', 'Plasma'), ('Platelets', 'Platelets')]
    donor = models.ForeignKey(DonorScreening, on_delete=models.PROTECT)
    batch_number = models.CharField(max_length=30, unique=True)
    component_type = models.CharField(max_length=15, choices=COMPONENT_TYPES)
    quantity_units = models.PositiveIntegerField()
    separation_date = models.DateField()

    def __str__(self):
        return self.batch_number


class ColdStorage(models.Model):
    STORAGE_STATUSES = [('Available', 'Available'), ('Reserved', 'Reserved'), ('Expired', 'Expired'), ('Quarantined', 'Quarantined')]
    component = models.ForeignKey(ComponentSeparation, on_delete=models.PROTECT)
    storage_location = models.CharField(max_length=50)
    expiry_date = models.DateField()
    available_units = models.PositiveIntegerField()
    status = models.CharField(max_length=15, choices=STORAGE_STATUSES, default='Available')

    @property
    def is_expired(self):
        return self.expiry_date < timezone.localdate()

    def __str__(self):
        return self.storage_location


class Dispatch(models.Model):
    DISPATCH_STATUSES = [('Pending', 'Pending'), ('Approved', 'Approved'), ('Dispatched', 'Dispatched'), ('Cancelled', 'Cancelled')]
    storage = models.ForeignKey(ColdStorage, on_delete=models.PROTECT)
    recipient_hospital = models.CharField(max_length=150)
    quantity_units = models.PositiveIntegerField()
    dispatch_date = models.DateField()
    authorized_by = models.CharField(max_length=100)
    status = models.CharField(max_length=15, choices=DISPATCH_STATUSES, default='Pending')

    def __str__(self):
        return self.recipient_hospital


class UserProfile(models.Model):
    ROLE_CHOICES = [('donor', 'Public Donor'), ('hospital', 'Hospital User'), ('staff', 'Blood Bank Staff')]
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='bbms_profile')
    role = models.CharField(max_length=12, choices=ROLE_CHOICES, default='donor')
    organization_name = models.CharField(max_length=150, blank=True)
    phone = models.CharField(max_length=20, blank=True)
    approved = models.BooleanField(default=False)

    def __str__(self):
        return f'{self.user.username} ({self.role})'


class HospitalRequest(models.Model):
    STATUS_CHOICES = [('Pending', 'Pending'), ('Approved', 'Approved'), ('Fulfilled', 'Fulfilled'), ('Rejected', 'Rejected')]
    BLOOD_GROUPS = DonorScreening.BLOOD_GROUPS
    COMPONENT_TYPES = ComponentSeparation.COMPONENT_TYPES
    hospital_user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='blood_requests')
    hospital_name = models.CharField(max_length=150)
    blood_group = models.CharField(max_length=3, choices=BLOOD_GROUPS)
    component_type = models.CharField(max_length=15, choices=COMPONENT_TYPES)
    quantity_units = models.PositiveIntegerField()
    needed_by = models.DateField()
    urgency = models.CharField(max_length=10, choices=[('Routine', 'Routine'), ('Urgent', 'Urgent')], default='Routine')
    status = models.CharField(max_length=12, choices=STATUS_CHOICES, default='Pending')
    created_at = models.DateTimeField(auto_now_add=True)
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='reviewed_blood_requests')
    review_note = models.CharField(max_length=250, blank=True)

    class Meta:
        ordering = ['status', '-created_at']

    def __str__(self):
        return f'{self.hospital_name}: {self.blood_group} {self.component_type}'


class AuditEvent(models.Model):
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    action = models.CharField(max_length=40)
    model_name = models.CharField(max_length=80)
    object_id = models.CharField(max_length=40)
    description = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.action} {self.model_name} #{self.object_id}'
