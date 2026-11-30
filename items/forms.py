from django import forms
from django.utils import timezone

from .models import BorrowRequest, Item


class ItemForm(forms.ModelForm):
    class Meta:
        model = Item
        fields = ["name", "category", "description", "condition", "status"]

    def clean_name(self):
        name = self.cleaned_data["name"].strip()
        if len(name) < 3:
            raise forms.ValidationError("Item name must be at least 3 characters.")
        return name


class BorrowRequestForm(forms.ModelForm):
    class Meta:
        model = BorrowRequest
        fields = ["note"]
        widgets = {"note": forms.Textarea(attrs={"rows": 3})}
        labels = {"note": "Message to the lender (optional)"}


class ApproveRequestForm(forms.ModelForm):
    return_due = forms.DateTimeField(
        label="Return date and time",
        input_formats=["%Y-%m-%dT%H:%M"],
        widget=forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"),
    )

    class Meta:
        model = BorrowRequest
        fields = ["return_due"]

    def clean_return_due(self):
        due = self.cleaned_data["return_due"]
        if due <= timezone.now():
            raise forms.ValidationError("The return date must be in the future.")
        return due