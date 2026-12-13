from django import forms

from .models import Submission


class ReportForm(forms.ModelForm):
    body = forms.CharField(
        label="What happened?",
        help_text="Describe what you experienced. Leave out names, badge numbers, and identifying details.",
        max_length=6000,
        widget=forms.Textarea(attrs={"rows": 7}),
    )
    service = forms.CharField(label="Department or public service", max_length=80)
    region = forms.CharField(label="Broad location (optional)", max_length=80, required=False)

    class Meta:
        model = Submission
        fields = ["title", "service", "region", "body"]
