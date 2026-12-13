from django import forms

from .models import ContentFlag, Thread, Topic


class ThreadForm(forms.ModelForm):
    topic = forms.ChoiceField(choices=Topic.choices)
    body = forms.CharField(label="Details", max_length=6000, widget=forms.Textarea(attrs={"rows": 4}))

    class Meta:
        model = Thread
        fields = ["topic", "title", "body"]


class ReplyForm(forms.Form):
    body = forms.CharField(
        label="Write a reply", max_length=4000, widget=forms.Textarea(attrs={"rows": 3, "placeholder": "Share a thought or answer…"})
    )


class FlagForm(forms.ModelForm):
    class Meta:
        model = ContentFlag
        fields = ["reason"]
