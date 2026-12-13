from django.contrib.admin.apps import AdminConfig


class HushboardAdminConfig(AdminConfig):
    default_site = "hushboard.staff.HushboardAdminSite"
