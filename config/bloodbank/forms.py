from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from .models import DonorScreening, ComponentSeparation, ColdStorage, Dispatch, HospitalRequest, UserProfile,Donation


class StyledModelForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.setdefault('class', 'form-control')


class DonorScreeningForm(StyledModelForm):
    class Meta:
        model = DonorScreening
        fields = '__all__'
        widgets = {'screening_date': forms.DateInput(attrs={'type': 'date'})}


class ComponentSeparationForm(StyledModelForm):

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # Only collected donations can be used for component processing.
        self.fields['donation'].queryset = (
            Donation.objects
            .select_related('donor')
            .filter(collection_status='Collected')
            .order_by('-donation_date')
        )

        # Donation is compulsory for all newly created components.
        # Existing legacy records can still be edited.
        if not self.instance.pk:
            self.fields['donation'].required = True

    class Meta:
        model = ComponentSeparation
        fields = [
            'donation',
            'donor',
            'batch_number',
            'component_type',
            'quantity_units',
            'separation_date',
        ]
        widgets = {
            'separation_date': forms.DateInput(
                attrs={'type': 'date'}
            )
        }


class ColdStorageForm(StyledModelForm):
    class Meta:
        model = ColdStorage
        fields = '__all__'
        widgets = {'expiry_date': forms.DateInput(attrs={'type': 'date'})}


class DispatchForm(StyledModelForm):
    class Meta:
        model = Dispatch
        fields = '__all__'
        widgets = {'dispatch_date': forms.DateInput(attrs={'type': 'date'})}


class PublicRegistrationForm(UserCreationForm):
    email = forms.EmailField(required=True)
    role = forms.ChoiceField(choices=[('donor', 'Public Donor'), ('hospital', 'Hospital User')])
    organization_name = forms.CharField(required=False, label='Hospital/Organization name')
    phone = forms.CharField(required=True, max_length=20)
    age = forms.IntegerField(required=False, min_value=18, max_value=65, label='Age (donors only)')
    blood_group = forms.ChoiceField(required=False, choices=[('', 'Select blood group')] + DonorScreening.BLOOD_GROUPS)

    def clean(self):
        cleaned = super().clean()
        if cleaned.get('role') == 'donor':
            if cleaned.get('age') is None:
                self.add_error('age', 'Enter your age to register as a donor.')
            if not cleaned.get('blood_group'):
                self.add_error('blood_group', 'Select your blood group.')
        if cleaned.get('role') == 'hospital' and not cleaned.get('organization_name', '').strip():
            self.add_error('organization_name', 'Enter the hospital/organization name.')
        return cleaned
    class Meta:
        model = User
        fields = ('username', 'first_name', 'last_name', 'email', 'password1', 'password2')


class HospitalRequestForm(StyledModelForm):
    class Meta:
        model = HospitalRequest
        fields = ('hospital_name', 'blood_group', 'component_type', 'quantity_units', 'needed_by', 'urgency')
        widgets = {'needed_by': forms.DateInput(attrs={'type': 'date'})}
class DonationForm(forms.ModelForm):
    class Meta:
        model = Donation
        fields = [
            'donor',
            'donation_date',
            'collection_site',
            'collection_status',
            'notes',
        ]

        widgets = {
            'donation_date': forms.DateInput(
                attrs={'type': 'date'}
            ),
            'notes': forms.Textarea(
                attrs={'rows': 3}
            ),
        }

        labels = {
            'donor': 'Select Donor',
            'donation_date': 'Donation Date',
            'collection_site': 'Collection Location',
            'collection_status': 'Collection Status',
            'notes': 'Additional Notes',
        }