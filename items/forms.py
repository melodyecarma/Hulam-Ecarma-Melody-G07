from django import forms
from django.utils import timezone

from .models import BorrowRequest, Item


class ItemForm(forms.ModelForm):
    class Meta:
        model = Item
        fields = ["name", "category", "description", "condition", "status"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        status = self.fields["status"]
        if self.instance.pk and self.instance.status == Item.Status.BORROWED:
            # Status is managed by the borrow workflow while the item is out
            status.disabled = True
            status.help_text = "Status is managed automatically while this item is borrowed."
        else:
            # Owners can only toggle Available / Unavailable by hand
            status.choices = [
                (value, label) for value, label in Item.Status.choices
                if value != Item.Status.BORROWED
            ]

    def clean_name(self):
        name = self.cleaned_data["name"].strip()
        if len(name) < 3:
            raise forms.ValidationError("Item name must be at least 3 characters.")
        return name

    def clean_description(self):
        description = self.cleaned_data["description"].strip()
        if len(description) > 500:
            raise forms.ValidationError("Description must be 500 characters or fewer.")
        return description


class BorrowRequestForm(forms.ModelForm):
    class Meta:
        model = BorrowRequest
        fields = ["note"]
        widgets = {"note": forms.Textarea(attrs={"rows": 3})}
        labels = {"note": "Message to the lender (optional)"}

    def clean_note(self):
        note = self.cleaned_data["note"].strip()
        if len(note) > 300:
            raise forms.ValidationError("Message must be 300 characters or fewer.")
        return note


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