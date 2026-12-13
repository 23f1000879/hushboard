from django import forms

from .models import Thread


class ThreadForm(forms.ModelForm):
    body = forms.CharField(max_length=6000, widget=forms.Textarea(attrs={"rows": 7}))

    class Meta:
        model = Thread
        fields = ["topic", "title", "body"]


class ReplyForm(forms.Form):
    body = forms.CharField(
        label="Write a reply", max_length=4000, widget=forms.Textarea(attrs={"rows": 3})
    )
