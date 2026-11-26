from django.contrib import admin
from .models import (
    DonorScreening,
    Donation,
    ComponentSeparation,
    ColdStorage,
    Dispatch,
    UserProfile,
    HospitalRequest,
    AuditEvent,
    SensorDevice,
    SensorReading,
)
@admin.register(DonorScreening)
class DonorScreeningAdmin(admin.ModelAdmin):
    list_display = ('full_name', 'blood_group', 'age', 'screening_date', 'screening_status')
    list_filter = ('blood_group', 'screening_status')
    search_fields = ('full_name', 'phone')

@admin.register(ComponentSeparation)
class ComponentSeparationAdmin(admin.ModelAdmin):
    list_display = ('batch_number', 'donor', 'component_type', 'quantity_units', 'separation_date')
    list_filter = ('component_type', 'separation_date')
    search_fields = ('batch_number', 'donor__full_name')

@admin.register(ColdStorage)
class ColdStorageAdmin(admin.ModelAdmin):
    list_display = ('storage_location', 'component', 'expiry_date', 'available_units', 'status')
    list_filter = ('status', 'expiry_date')
    search_fields = ('storage_location', 'component__batch_number')

@admin.register(Dispatch)
class DispatchAdmin(admin.ModelAdmin):
    list_display = ('recipient_hospital', 'storage', 'quantity_units', 'dispatch_date', 'status')
    list_filter = ('status', 'dispatch_date')
    search_fields = ('recipient_hospital', 'authorized_by')

@admin.register(HospitalRequest)
class HospitalRequestAdmin(admin.ModelAdmin):
    list_display = ('hospital_name', 'blood_group', 'component_type', 'quantity_units', 'needed_by', 'urgency', 'status')
    list_filter = ('status', 'urgency', 'blood_group')
    search_fields = ('hospital_name', 'hospital_user__username')

@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'role', 'organization_name', 'approved')
    list_filter = ('role', 'approved')
    search_fields = ('user__username', 'organization_name')

@admin.register(AuditEvent)
class AuditEventAdmin(admin.ModelAdmin):
    list_display = ('created_at', 'actor', 'action', 'model_name', 'object_id', 'description')
    list_filter = ('action', 'model_name')
    readonly_fields = ('actor', 'action', 'model_name', 'object_id', 'description', 'created_at', 'ip_address')
@admin.register(Donation)
class DonationAdmin(admin.ModelAdmin):
    list_display = (
        'donation_id',
        'donor',
        'donation_date',
        'collection_site',
        'collection_status'
    )

    list_filter = ('collection_status', 'donation_date')

    search_fields = (
        'donation_id',
        'donor__full_name',
        'donor__phone'
    )

    readonly_fields = ('donation_id', 'created_at')
@admin.register(SensorDevice)
class SensorDeviceAdmin(admin.ModelAdmin):
    list_display = (
        'sensor_code',
        'device_name',
        'storage',
        'min_temperature',
        'max_temperature',
        'is_active',
    )
    list_filter = ('is_active',)
    search_fields = ('sensor_code', 'device_name', 'storage__storage_location')


@admin.register(SensorReading)
class SensorReadingAdmin(admin.ModelAdmin):
    list_display = (
        'device',
        'temperature',
        'humidity',
        'alert_status',
        'recorded_at',
    )
    list_filter = ('alert_status', 'recorded_at')
    search_fields = ('device__sensor_code', 'device__device_name')
    readonly_fields = ('recorded_at', 'alert_status')