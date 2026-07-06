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


@admin.register(models.CalcConfig)
class CalcConfigAdmin(admin.ModelAdmin):
    # Versioned engine config (GST/TDS/tier/renewal-hold %). Correct the
    # value by archiving the row and adding a new one (never edit in place),
    # mirroring RateGrid - so history is retained for audit.
    list_display = ('key', 'qualifier', 'value', 'effective_month',
                    'is_archived')
    list_filter = ('key', 'is_archived')


@admin.register(models.Insurer)
class InsurerAdmin(admin.ModelAdmin):
    list_display = ('canonical_name', 'normalized_key', 'is_active')
    search_fields = ('canonical_name', 'normalized_key')


@admin.register(models.InsurerAlias)
class InsurerAliasAdmin(admin.ModelAdmin):
    list_display = ('raw_name', 'insurer', 'normalized_key')
    search_fields = ('raw_name', 'normalized_key')


@admin.register(models.PartnerAlias)
class PartnerAliasAdmin(admin.ModelAdmin):
    list_display = ('raw_name', 'partner', 'normalized_key')
    search_fields = ('raw_name', 'normalized_key')


@admin.register(models.SourceTemplate)
class SourceTemplateAdmin(admin.ModelAdmin):
    list_display = ('name', 'source', 'sheet_name', 'header_row_index',
                    'is_active')


class IngestionRowInline(admin.TabularInline):
    model = models.IngestionRow
    extra = 0
    can_delete = False
    fields = ('source_row_number', 'status', 'reason', 'policy_no',
              'insurer_raw', 'partner_raw', 'net_premium', 'policy')
    readonly_fields = fields

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(models.IngestionBatch)
class IngestionBatchAdmin(admin.ModelAdmin):
    list_display = ('id', 'cycle_month', 'source', 'source_template', 'status',
                    'created_at')
    list_filter = ('status', 'source')
    inlines = [IngestionRowInline]


class InsurerMisRowInline(admin.TabularInline):
    model = models.InsurerMisRow
    extra = 0
    can_delete = False
    fields = ('source_row_number', 'status', 'reason', 'policy_no',
              'insurer_raw', 'insurer_premium', 'incoming_commission',
              'matched_policy')
    readonly_fields = fields

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(models.ReconciliationRun)
class ReconciliationRunAdmin(admin.ModelAdmin):
    list_display = ('id', 'cycle_month', 'status', 'original_filename',
                    'created_at')
    list_filter = ('status',)
    inlines = [InsurerMisRowInline]


@admin.register(models.ReconciliationItem)
class ReconciliationItemAdmin(admin.ModelAdmin):
    list_display = ('id', 'commission_record', 'cycle_month', 'match_result',
                    'payout_hold', 'hold_state', 'cycles_carried',
                    'first_held_cycle')
    list_filter = ('match_result', 'hold_state', 'payout_hold')


admin.site.register(models.Partner)
admin.site.register(models.RateGrid)
admin.site.register(models.Policy)
admin.site.register(models.CommissionRecord)
admin.site.register(models.Approval)
admin.site.register(models.PayoutBatch)
admin.site.register(models.Invoice)
