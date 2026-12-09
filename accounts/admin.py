from django.contrib import admin

from .models import SystemUpdateDismissal, SystemUpdateNotice


@admin.register(SystemUpdateNotice)
class SystemUpdateNoticeAdmin(admin.ModelAdmin):
    list_display = ('id', 'message', 'is_active', 'created_by', 'created_at', 'updated_at')
    list_filter = ('is_active',)
    search_fields = ('message',)


@admin.register(SystemUpdateDismissal)
class SystemUpdateDismissalAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'notice', 'dismissed_at')
    list_filter = ('notice',)
    search_fields = ('user__username',)
