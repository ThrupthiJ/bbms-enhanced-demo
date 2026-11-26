from django.urls import path
from django.contrib.auth import views as auth_views
from . import views

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('donors/', views.donors, name='donors'),
    path('donors/add/', views.donor_add, name='donor_add'),
    path('donors/<int:pk>/edit/', views.donor_edit, name='donor_edit'),
    path('donors/<int:pk>/delete/', views.donor_delete, name='donor_delete'),
    path('components/', views.components, name='components'),
    path('components/add/', views.component_add, name='component_add'),
    path('components/<int:pk>/edit/', views.component_edit, name='component_edit'),
    path('components/<int:pk>/delete/', views.component_delete, name='component_delete'),
    path('storage/', views.storage, name='storage'),
    path('storage/add/', views.storage_add, name='storage_add'),
    path('storage/<int:pk>/edit/', views.storage_edit, name='storage_edit'),
    path('storage/<int:pk>/delete/', views.storage_delete, name='storage_delete'),
    path('storage/<int:storage_id>/qr/', views.qr_label, name='qr_label'),
    path('dispatches/', views.dispatches, name='dispatches'),
    path('dispatches/add/', views.dispatch_add, name='dispatch_add'),
    path('dispatches/<int:pk>/edit/', views.dispatch_edit, name='dispatch_edit'),
    path('dispatches/<int:pk>/delete/', views.dispatch_delete, name='dispatch_delete'),
    path('reports/', views.reports, name='reports'),
    path('reports/export.csv', views.export_report, name='export_report'),
    path('register/', views.register, name='register'),
    path('portal/', views.portal, name='portal'),
    path('portal/request/add/', views.hospital_request_add, name='hospital_request_add'),
    path('portal/requests/', views.hospital_requests, name='hospital_requests'),
    path('portal/requests/<int:pk>/review/', views.hospital_request_review, name='hospital_request_review'),
    path('audit/', views.audit_log, name='audit_log'),
    path('accounts/login/', auth_views.LoginView.as_view(template_name='registration/login.html'), name='login'),
    path('accounts/logout/', auth_views.LogoutView.as_view(), name='logout'),
    path('accounts/password-reset/', auth_views.PasswordResetView.as_view(
        template_name='registration/password_reset_form.html',
        email_template_name='registration/password_reset_email.html',
        subject_template_name='registration/password_reset_subject.txt',
        success_url='/accounts/password-reset/done/'), name='password_reset'),
    path('accounts/password-reset/done/', auth_views.PasswordResetDoneView.as_view(template_name='registration/password_reset_done.html'), name='password_reset_done'),
    path('accounts/reset/<uidb64>/<token>/', auth_views.PasswordResetConfirmView.as_view(template_name='registration/password_reset_confirm.html', success_url='/accounts/reset/done/'), name='password_reset_confirm'),
    path('accounts/reset/done/', auth_views.PasswordResetCompleteView.as_view(template_name='registration/password_reset_complete.html'), name='password_reset_complete'),
    path('donations/add/', views.donation_add, name='donation_add'),
    path('donations/', views.donations, name='donations'),
    path(
    'components/<int:pk>/traceability/',
    views.component_traceability,
    name='component_traceability'
),path(
    'iot-monitoring/',
    views.iot_monitoring,
    name='iot_monitoring'
),
]
