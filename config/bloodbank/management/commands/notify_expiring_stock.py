from datetime import timedelta
from django.core.management.base import BaseCommand
from django.core.mail import send_mail
from django.contrib.auth.models import User
from django.utils import timezone
from bloodbank.models import ColdStorage


class Command(BaseCommand):
    help = "Email active staff about available stock expiring within the next seven days."

    def handle(self, *args, **options):
        today = timezone.localdate()
        records = ColdStorage.objects.select_related('component').filter(
            status='Available', expiry_date__gte=today,
            expiry_date__lte=today + timedelta(days=7), available_units__gt=0
        ).order_by('expiry_date')
        if not records.exists():
            self.stdout.write(self.style.SUCCESS('No available stock expiring within seven days.'))
            return
        recipients = list(User.objects.filter(is_active=True, is_staff=True).exclude(email='').values_list('email', flat=True))
        if not recipients:
            self.stdout.write(self.style.WARNING('No staff email addresses configured.'))
            return
        lines = [f"Storage #{r.pk} | batch {r.component.batch_number} | {r.component.get_component_type_display()} | location {r.storage_location} | expires {r.expiry_date} | units {r.available_units}" for r in records]
        send_mail('BBMS stock expiry alert', 'Please review these records:\n\n' + '\n'.join(lines), None, recipients, fail_silently=False)
        self.stdout.write(self.style.SUCCESS(f'Expiry alert sent to {len(recipients)} staff recipient(s).'))
