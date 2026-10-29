from datetime import date, timedelta
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from .models import DonorScreening, ColdStorage, ComponentSeparation, UserProfile, Dispatch


class BloodbankTests(TestCase):
    def setUp(self):
        self.staff = User.objects.create_user(username='operator', password='StrongPass123!', is_staff=True)
        self.client.login(username='operator', password='StrongPass123!')

    def test_dashboard_loads(self):
        response = self.client.get(reverse('dashboard'))
        self.assertEqual(response.status_code, 200)

    def test_donor_page_loads_for_staff(self):
        response = self.client.get(reverse('donors'))
        self.assertEqual(response.status_code, 200)

    def test_donor_page_requires_staff(self):
        self.client.logout()
        response = self.client.get(reverse('donors'))
        self.assertEqual(response.status_code, 302)

    def test_donor_add_page_loads(self):
        response = self.client.get(reverse('donor_add'))
        self.assertEqual(response.status_code, 200)

    def test_donor_creation(self):
        donor = DonorScreening.objects.create(
            full_name='Test Donor', age=24, phone='9876543210',
            blood_group='O+', screening_date=date.today(), screening_status='Eligible')
        self.assertEqual(donor.full_name, 'Test Donor')
        self.assertEqual(DonorScreening.objects.count(), 1)

    def test_registration_page_loads(self):
        self.client.logout()
        self.assertEqual(self.client.get(reverse('register')).status_code, 200)

    def test_hospital_portal_is_scoped_to_logged_in_user(self):
        self.client.logout()
        hospital = User.objects.create_user(username='hospital', password='StrongPass123!')
        UserProfile.objects.create(user=hospital, role='hospital', organization_name='Test Hospital', approved=True)
        self.client.login(username='hospital', password='StrongPass123!')
        response = self.client.get(reverse('portal'))
        self.assertEqual(response.status_code, 200)

    def test_dispatched_record_reduces_stock(self):
        donor = DonorScreening.objects.create(
            full_name='Stock Test Donor', age=30, phone='9000000000',
            blood_group='O+', screening_date=date.today(), screening_status='Eligible')
        component = ComponentSeparation.objects.create(
            donor=donor, batch_number='TEST-BATCH-1', component_type='RBC',
            quantity_units=10, separation_date=date.today())
        stock = ColdStorage.objects.create(
            component=component, storage_location='FRIDGE-A1',
            expiry_date=date.today() + timedelta(days=30), available_units=8, status='Available')
        response = self.client.post(reverse('dispatch_add'), {
            'storage': stock.pk, 'recipient_hospital': 'Test Hospital',
            'quantity_units': 3, 'dispatch_date': date.today().isoformat(),
            'authorized_by': 'operator', 'status': 'Dispatched',
        })
        self.assertEqual(response.status_code, 302)
        stock.refresh_from_db()
        self.assertEqual(stock.available_units, 5)

    def test_dispatched_record_cannot_exceed_stock(self):
        donor = DonorScreening.objects.create(
            full_name='Stock Test Donor 2', age=30, phone='9000000001',
            blood_group='O+', screening_date=date.today(), screening_status='Eligible')
        component = ComponentSeparation.objects.create(
            donor=donor, batch_number='TEST-BATCH-2', component_type='RBC',
            quantity_units=10, separation_date=date.today())
        stock = ColdStorage.objects.create(
            component=component, storage_location='FRIDGE-A2',
            expiry_date=date.today() + timedelta(days=30), available_units=2, status='Available')
        response = self.client.post(reverse('dispatch_add'), {
            'storage': stock.pk, 'recipient_hospital': 'Test Hospital',
            'quantity_units': 5, 'dispatch_date': date.today().isoformat(),
            'authorized_by': 'operator', 'status': 'Dispatched',
        })
        self.assertEqual(response.status_code, 200)
        stock.refresh_from_db()
        self.assertEqual(stock.available_units, 2)
        self.assertEqual(Dispatch.objects.count(), 0)

class RoleAccessTests(TestCase):
    def test_public_dashboard_redirects_to_login(self):
        response = self.client.get(reverse('dashboard'))
        self.assertRedirects(response, reverse('login') + '?next=' + reverse('dashboard'))

    def test_hospital_cannot_open_staff_reports(self):
        hospital = User.objects.create_user(username='hospital_user', password='StrongPass123!')
        UserProfile.objects.create(user=hospital, role='hospital', organization_name='Hospital A', approved=True)
        self.client.login(username='hospital_user', password='StrongPass123!')
        response = self.client.get(reverse('reports'))
        self.assertEqual(response.status_code, 302)

    def test_hospital_sees_only_own_requests(self):
        from .models import HospitalRequest
        from datetime import date
        a = User.objects.create_user(username='hospital_a', password='StrongPass123!')
        b = User.objects.create_user(username='hospital_b', password='StrongPass123!')
        UserProfile.objects.create(user=a, role='hospital', organization_name='Hospital A', approved=True)
        UserProfile.objects.create(user=b, role='hospital', organization_name='Hospital B', approved=True)
        HospitalRequest.objects.create(hospital_user=a, hospital_name='Hospital A', blood_group='O+', component_type='RBC', quantity_units=2, needed_by=date.today())
        HospitalRequest.objects.create(hospital_user=b, hospital_name='Hospital B', blood_group='A+', component_type='Plasma', quantity_units=1, needed_by=date.today())
        self.client.login(username='hospital_a', password='StrongPass123!')
        response = self.client.get(reverse('portal'))
        self.assertContains(response, 'Hospital A')
        self.assertNotContains(response, 'Hospital B')
