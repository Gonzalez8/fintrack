from django.contrib import admin

from .models import ChangeRecord, UserAvatar


@admin.register(UserAvatar)
class UserAvatarAdmin(admin.ModelAdmin):
    list_display = ("user", "content_type", "updated_at")
    readonly_fields = ("user", "content_type", "created_at", "updated_at")
    exclude = ("data",)


@admin.register(ChangeRecord)
class ChangeRecordAdmin(admin.ModelAdmin):
    list_display = ("changed_at", "owner", "model", "action", "source", "token_name", "object_id")
    list_filter = ("action", "source", "model")
    readonly_fields = [f.name for f in ChangeRecord._meta.fields]
