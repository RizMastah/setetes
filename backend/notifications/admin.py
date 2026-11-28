from django.contrib import admin

from core.admin_mixins import SuperuserOnlyAdmin

from .models import Notification


@admin.register(Notification)
class NotificationAdmin(SuperuserOnlyAdmin, admin.ModelAdmin):
    list_display = ("user", "type", "created_at", "sent_at", "read_at")
    list_filter = ("type", "created_at")
    search_fields = ("user__email",)
