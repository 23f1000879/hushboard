from django import forms
from django.contrib.auth import get_user_model, password_validation
from django.contrib.auth.forms import AuthenticationForm, SetPasswordForm

User = get_user_model()


def username_field():
    return forms.RegexField(
        regex=r"\A[a-zA-Z0-9_]{3,32}\Z",
        max_length=32,
        label="Private username",
        help_text="Use 3 to 32 letters, numbers, or underscores.",
        widget=forms.TextInput(attrs={"autocomplete": "username", "autocapitalize": "none"}),
    )


class LoginForm(AuthenticationForm):
    username = username_field()

    def clean(self):
        if "username" in self.cleaned_data:
            self.cleaned_data["username"] = self.cleaned_data["username"].lower()
        return super().clean()


class SignupForm(forms.Form):
    username = username_field()
    password = forms.CharField(
        strip=False, max_length=128, widget=forms.PasswordInput(attrs={"autocomplete": "new-password"})
    )

    def clean_username(self):
        return self.cleaned_data["username"].lower()

    def clean(self):
        data = super().clean()
        if "username" in data and "password" in data:
            try:
                password_validation.validate_password(data["password"], User(username=data["username"]))
            except forms.ValidationError as error:
                self.add_error("password", error)
        return data


class RecoveryForm(SetPasswordForm):
    username = username_field()
    recovery_code = forms.CharField(
        max_length=100, widget=forms.PasswordInput(attrs={"autocomplete": "off"})
    )
