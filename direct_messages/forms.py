from django import forms


class MessageForm(forms.Form):
    client_id = forms.UUIDField(widget=forms.HiddenInput())
    body = forms.CharField(
        label="Message", max_length=2000,
        widget=forms.Textarea(attrs={"rows": 2, "placeholder": "Write a message…"}),
    )


class MessageEditForm(forms.Form):
    body = forms.CharField(label="Message", max_length=2000, widget=forms.Textarea(attrs={"rows": 4}))
