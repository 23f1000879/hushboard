from django import forms
from django.contrib.auth import get_user_model, password_validation
from django.contrib.auth.forms import AuthenticationForm, SetPasswordForm
from django.db.models.functions import Lower

User = get_user_model()


def users_with_username(username):
    return User.objects.alias(folded_username=Lower("username")).filter(
        folded_username=username.strip().lower()
    )


def username_field():
    return forms.RegexField(
        regex=r"\A[a-zA-Z0-9_]{3,32}\Z",
        max_length=32,
        label="Private username",
        help_text="Use 3 to 32 letters, numbers, or underscores. Capitalization does not matter.",
        widget=forms.TextInput(attrs={"autocomplete": "username", "autocapitalize": "none"}),
    )


class LoginForm(AuthenticationForm):
    username = username_field()

    def clean(self):
        if "username" in self.cleaned_data:
            username = self.cleaned_data["username"].lower()
            stored_username = users_with_username(username).values_list("username", flat=True).first()
            self.cleaned_data["username"] = stored_username or username
        return super().clean()


class SignupForm(forms.Form):
    username = username_field()
    password = forms.CharField(
        strip=False, max_length=128, widget=forms.PasswordInput(attrs={"autocomplete": "new-password"})
    )

    confirm_password = forms.CharField(
        label="Confirm password", strip=False, max_length=128,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )

    def clean_username(self):
        username = self.cleaned_data["username"].lower()
        if users_with_username(username).exists():
            raise forms.ValidationError("This username is unavailable.")
        return username

    def clean(self):
        data = super().clean()
        if "confirm_password" in data and "password" in data and data["confirm_password"] != data["password"]:
            self.add_error("confirm_password", "Passwords do not match.")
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
