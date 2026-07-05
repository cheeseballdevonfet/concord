"""Admin registrations - basic visibility for the walking skeleton.

Real review/edit UX is the React front-end (S6); admin is an internal
inspection tool only. AuditLog is registered read-only: append-only is
enforced at the model layer and the admin must not fight it.
"""
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from core import models


@admin.register(models.User)
class ConcordUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (
        ('Concord', {'fields': ('role',)}),
    )
    list_display = ('username', 'email', 'role', 'is_active')


@admin.register(models.AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ('timestamp', 'actor', 'action', 'entity_type',
                    'entity_id')

    # Truly read-only: no add (else staff could forge history rows the
    # model layer would happily insert), no change, no delete.
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


admin.site.register(models.Partner)
admin.site.register(models.RateGrid)
admin.site.register(models.Policy)
admin.site.register(models.CommissionRecord)
admin.site.register(models.ReconciliationItem)
admin.site.register(models.Approval)
admin.site.register(models.PayoutBatch)
admin.site.register(models.Invoice)
