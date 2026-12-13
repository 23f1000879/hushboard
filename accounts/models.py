from django.conf import settings
from django.db import models


class RecoveryCredential(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    digest = models.CharField(max_length=64)


class RequestLimit(models.Model):
    digest = models.CharField(max_length=64, unique=True)
    started_at = models.DateTimeField(db_index=True)
    count = models.PositiveSmallIntegerField(default=0)
