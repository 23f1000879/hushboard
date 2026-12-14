from django import forms
from django.utils.text import slugify

from .models import ContentFlag, Reply, Thread, Topic


class ThreadForm(forms.ModelForm):
    topic = forms.ModelChoiceField(queryset=Topic.objects.all())
    body = forms.CharField(label="Details", max_length=6000, widget=forms.Textarea(attrs={"rows": 4}))

    class Meta:
        model = Thread
        fields = ["topic", "title", "body"]


class ReplyForm(forms.Form):
    in_reply_to = forms.ModelChoiceField(
        queryset=Reply.objects.none(), required=False, widget=forms.HiddenInput,
        error_messages={"invalid_choice": "That comment is no longer available to reply to."},
    )

    def __init__(self, *args, thread, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["in_reply_to"].queryset = Reply.objects.filter(alias__thread=thread, visible=True, deleted_at__isnull=True)

    body = forms.CharField(
        label="Write a reply", max_length=4000, widget=forms.Textarea(attrs={"rows": 3, "placeholder": "Share a thought or answer…"})
    )


class FlagForm(forms.ModelForm):
    class Meta:
        model = ContentFlag
        fields = ["reason"]


class TopicForm(forms.Form):
    name = forms.CharField(
        label="Topic name", max_length=48,
        help_text="Choose a name people can recognize and reuse.",
    )

    def clean_name(self):
        name = " ".join(self.cleaned_data["name"].split())
        slug = slugify(name, allow_unicode=True)
        if not slug or len(slug) > 48:
            raise forms.ValidationError("Use a short name with letters or numbers.")
        return name


class CommentEditForm(forms.Form):
    body = forms.CharField(label="Comment", max_length=4000, widget=forms.Textarea(attrs={"rows": 4}))
