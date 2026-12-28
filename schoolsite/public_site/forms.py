from django import forms
from academics.forms import StyledMixin
from .models import ContactMessage


class ContactForm(StyledMixin, forms.ModelForm):
    website = forms.CharField(required=False, widget=forms.HiddenInput)  # honeypot

    class Meta:
        model = ContactMessage
        fields = ['name', 'phone', 'email', 'subject', 'message']
