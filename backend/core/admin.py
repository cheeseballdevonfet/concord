"""Admin registrations - basic visibility for the walking skeleton.

Real review/edit UX is the React front-end (S6); admin is an internal
inspection tool only. AuditLog is registered read-only: append-only is
enforced at the model layer and the admin must not fight it.

AUD-E2-001 / AUD-B7-001 (s87 lockdown): every money/state model whose
writes belong to a gated, audited app service is VIEW-ONLY here - a bare
admin write carried no AuditLog row and no app-role check, hand-editing
the whole money snapshot and releasing recon holds past the release gate.
Deliberate exceptions (pinned in tests_admin_lockdown): CalcConfig (its
admin writes ARE audited below) and User (the emergency-bootstrap path -
restricting it is Tanish's recorded open call, not a silent change).
"""
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from core import models


@admin.register(models.User)
class ConcordUserAdmin(UserAdmin):
    # DELIBERATELY writable (AUD-E2-001 carve-out): this is how an
    # emergency admin gets bootstrapped; bootstrap_users handles real
    # accounts. Whether to restrict role/password editing here is Tanish's
    # open call - do not lock it silently.
    fieldsets = UserAdmin.fieldsets + (
        ('Concord', {'fields': ('role',)}),
    )
    list_display = ('username', 'email', 'role', 'is_active')


class ReadOnlyAdmin(admin.ModelAdmin):
    """View-only base (AUD-E2-001/AUD-B7-001): list + read-only detail
    stay (admin remains an inspection tool), add/change/delete are denied
    even to a superuser. Writes happen through the gated, audited app
    services (insurers/partners/grids/config/approvals/recon/ledger...),
    never the admin."""

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(models.AuditLog)
class AuditLogAdmin(ReadOnlyAdmin):
    # Truly read-only: no add (else staff could forge history rows the
    # model layer would happily insert), no change, no delete.
    list_display = ('timestamp', 'actor', 'action', 'entity_type',
                    'entity_id')


def _calc_config_snapshot(obj):
    """The audited shape of one CalcConfig row (exact-decimal strings)."""
    return {
        'key': obj.key, 'qualifier': obj.qualifier,
        'value': str(obj.value),
        'effective_month': str(obj.effective_month),
        'is_archived': obj.is_archived,
    }


@admin.register(models.CalcConfig)
class CalcConfigAdmin(admin.ModelAdmin):
    # Versioned engine config (GST/TDS/tier/renewal-hold %). Correct the
    # value by archiving the row and adding a new one (never edit in place),
    # mirroring RateGrid - so history is retained for audit.
    # U-2: every admin write to a money-rule row lands in AuditLog (the
    # React Calc Config screen's write path audits via its own endpoint;
    # this covers the admin back door so NO config write is unaudited).
    list_display = ('key', 'qualifier', 'value', 'effective_month',
                    'is_archived')
    list_filter = ('key', 'is_archived')

    def save_model(self, request, obj, form, change):
        before = None
        if change:
            prior = models.CalcConfig.objects.get(pk=obj.pk)
            before = _calc_config_snapshot(prior)
        super().save_model(request, obj, form, change)
        models.AuditLog.objects.create(
            actor=request.user,
            action=('calc_config_changed' if change
                    else 'calc_config_created'),
            entity_type='CalcConfig', entity_id=str(obj.pk),
            before_values=before, after_values=_calc_config_snapshot(obj))

    def delete_model(self, request, obj):
        before = _calc_config_snapshot(obj)
        entity_id = str(obj.pk)
        super().delete_model(request, obj)
        models.AuditLog.objects.create(
            actor=request.user, action='calc_config_deleted',
            entity_type='CalcConfig', entity_id=entity_id,
            before_values=before, after_values=None)


@admin.register(models.Insurer)
class InsurerAdmin(ReadOnlyAdmin):
    # Writes: insurers.create_insurer / add_alias (Ops/Finance/Admin,
    # audited, s59) - an unaudited admin edit could silently re-route a
    # spelling's whole history.
    list_display = ('canonical_name', 'normalized_key', 'is_active')
    search_fields = ('canonical_name', 'normalized_key')


@admin.register(models.InsurerAlias)
class InsurerAliasAdmin(ReadOnlyAdmin):
    list_display = ('raw_name', 'insurer', 'normalized_key')
    search_fields = ('raw_name', 'normalized_key')


@admin.register(models.PartnerAlias)
class PartnerAliasAdmin(ReadOnlyAdmin):
    list_display = ('raw_name', 'partner', 'normalized_key')
    search_fields = ('raw_name', 'normalized_key')


@admin.register(models.SourceTemplate)
class SourceTemplateAdmin(ReadOnlyAdmin):
    # Writes: the ensure_source_template command (audited, s71) - a
    # template quietly re-pointed at another column mis-prices a book.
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
class IngestionBatchAdmin(ReadOnlyAdmin):
    # Writes: the CLOSURE_ROLES-gated ingestion services (upload /
    # consolidate / revalidate) - the front door for the Policy rows money
    # is computed on.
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
class ReconciliationRunAdmin(ReadOnlyAdmin):
    list_display = ('id', 'cycle_month', 'status', 'original_filename',
                    'created_at')
    list_filter = ('status',)
    inlines = [InsurerMisRowInline]


@admin.register(models.ReconciliationItem)
class ReconciliationItemAdmin(ReadOnlyAdmin):
    # AUD-E2-001 named this one specifically: an admin hold_state edit is
    # a hold RELEASE bypassing recon.RELEASE_ROLES and the s17 import/
    # release segregation. Releases happen through the gated release act.
    list_display = ('id', 'commission_record', 'cycle_month', 'match_result',
                    'payout_hold', 'hold_state', 'cycles_carried',
                    'first_held_cycle')
    list_filter = ('match_result', 'hold_state', 'payout_hold')


# --- M5 / M10 approvals: visibility for the sign-off chain + audit ---------

class ApprovalInline(admin.TabularInline):
    # The per-policy sign-off history. Read-only: decisions are made through the
    # approvals service (which writes the Approval + AuditLog atomically and
    # gates RBAC), never hand-forged in the admin.
    model = models.Approval
    extra = 0
    can_delete = False
    fields = ('timestamp', 'step', 'actor', 'decision', 'comment',
              'before_values', 'after_values')
    readonly_fields = fields

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(models.Policy)
class PolicyAdmin(ReadOnlyAdmin):
    # Writes: ingestion.consolidate only - a Policy row is what money is
    # computed on (net_premium, product, the grid join keys).
    list_display = ('policy_no', 'partner', 'insurer', 'product',
                    'net_premium')
    list_filter = ('product', 'source')
    search_fields = ('policy_no',)
    inlines = [ApprovalInline]


@admin.register(models.CommissionRecord)
class CommissionRecordAdmin(ReadOnlyAdmin):
    # THE money row (AUD-B7-001): every stored figure is a blessed-engine
    # snapshot or an audited approvals EDIT override (mandatory reason,
    # before/after recorded). A bare admin write was neither.
    list_display = ('id', 'policy', 'status', 'current_step', 'net_payable',
                    'incoming_commission', 'updated_at')
    list_filter = ('status', 'current_step')


@admin.register(models.Approval)
class ApprovalAdmin(admin.ModelAdmin):
    list_display = ('timestamp', 'policy', 'step', 'actor', 'decision')
    list_filter = ('step', 'decision')

    # Truly read-only (mirrors AuditLogAdmin): an Approval row is a recorded
    # SIGNATURE - since DR-5 it is also the evidence the same-actor guard
    # reads (prior_step_approval). A hand-added row would forge a sign-off,
    # an edit/delete would erase or reassign the governing signature.
    # Decisions happen ONLY through approvals.decide.
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(models.Partner)
class PartnerAdmin(ReadOnlyAdmin):
    # AUD-B7-001: the bare registration left tds_basis / gst_registered /
    # partner_type hand-editable with no audit row - and partner_type
    # SELECTS the rate grid. Writes: partners.create_partner / add_alias /
    # vendor_sync.commit_batch (gated, audited).
    list_display = ('name', 'partner_code', 'partner_type', 'gst_registered',
                    'tds_basis', 'state_code')
    search_fields = ('name', 'partner_code')
    list_filter = ('partner_type', 'gst_registered', 'tds_basis')


@admin.register(models.RateGrid)
class LegacyRateGridAdmin(ReadOnlyAdmin):
    # The LEGACY flat grid (M2 preview only since s62, but still
    # money-steering config). Writes: the GRID_UPLOAD_ROLES-gated upload
    # (archive-and-supersede), never in place.
    list_display = ('product', 'segment', 'insurer', 'partner_type', 'rate',
                    'effective_month', 'is_archived')
    list_filter = ('product', 'is_archived')


@admin.register(models.PayoutBatch)
class PayoutBatchAdmin(ReadOnlyAdmin):
    # Batch totals are FOOTED by the invoices service (advice vertical
    # identity, s65); a hand edit desyncs them from the documents.
    list_display = ('id', 'partner', 'month', 'run_no', 'status',
                    'total_net_payable', 'total_adjustments',
                    'total_recovered')
    list_filter = ('status',)


@admin.register(models.Invoice)
class InvoiceAdmin(ReadOnlyAdmin):
    list_display = ('id', 'payout_batch', 'party', 'amount', 'gst_amount',
                    'status')
    list_filter = ('party', 'status')


# --- D2 dimensional rate-grid model: TRULY inspection-only. Grid data is
# --- versioned, audit-logged DATA (design section 0/2): corrections happen
# --- by archive-and-supersede through the (finance-gated) load services,
# --- never an in-place admin edit of an ACTIVE cell/rule with no history.
# --- Until those services exist, the admin cannot write these tables at
# --- all (mirrors AuditLogAdmin).

class ReadOnlyGridAdmin(ReadOnlyAdmin):
    # Kept as a named subclass: the D2 registrations below read as grid
    # policy; the mechanics live in ReadOnlyAdmin (s87 lockdown base).
    pass


class ReadOnlyTabularInline(admin.TabularInline):
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(models.PartnerSlab)
class PartnerSlabAdmin(ReadOnlyGridAdmin):
    list_display = ('code', 'label', 'slab_pct', 'is_active', 'ordering')


class RateGridCellInline(ReadOnlyTabularInline):
    model = models.RateGridCell
    extra = 0
    fields = ('key_signature', 'rate', 'basis', 'specificity',
              'is_archived', 'note')
    readonly_fields = fields


@admin.register(models.RateGridVersion)
class RateGridVersionAdmin(ReadOnlyGridAdmin):
    list_display = ('id', 'product', 'partner_slab', 'effective_month',
                    'status', 'source_ref')
    list_filter = ('product', 'status')
    inlines = [RateGridCellInline]


@admin.register(models.RateDimension)
class RateDimensionAdmin(ReadOnlyGridAdmin):
    list_display = ('product', 'name', 'match_kind', 'source_ref',
                    'specificity_weight', 'group_specificity_weight',
                    'is_required', 'is_active')
    list_filter = ('product', 'match_kind', 'is_active')


@admin.register(models.RateGridCell)
class RateGridCellAdmin(ReadOnlyGridAdmin):
    list_display = ('id', 'version', 'key_signature', 'rate', 'basis',
                    'specificity', 'is_archived')
    list_filter = ('version__product', 'basis', 'is_archived')
    search_fields = ('key_signature',)


class BandIntervalInline(ReadOnlyTabularInline):
    model = models.BandInterval
    extra = 0
    fields = ('label', 'lower', 'lower_inclusive', 'upper',
              'upper_inclusive', 'ordering')
    readonly_fields = fields


@admin.register(models.BandScheme)
class BandSchemeAdmin(ReadOnlyGridAdmin):
    list_display = ('product', 'dimension_name', 'source_field',
                    'effective_month', 'is_archived')
    list_filter = ('product', 'is_archived')
    inlines = [BandIntervalInline]


class MembershipEntryInline(ReadOnlyTabularInline):
    model = models.MembershipEntry
    extra = 0
    # s101: `alternatives` is part of what an entry MEANS (a candidate set);
    # hiding it would show the HDFC five-row set as a single-row pin - the
    # exact shape grid_name_maps refuses. Every surface that shows an entry
    # shows the whole set (docs/PROPAGATION_MAP.md, candidate-set entry).
    fields = ('source_key', 'match_attrs', 'member_value', 'alternatives')
    readonly_fields = fields


@admin.register(models.MembershipTable)
class MembershipTableAdmin(ReadOnlyGridAdmin):
    list_display = ('product', 'name', 'source_field', 'effective_month',
                    'is_archived')
    list_filter = ('product', 'is_archived')
    inlines = [MembershipEntryInline]


@admin.register(models.RateRule)
class RateRuleAdmin(ReadOnlyGridAdmin):
    list_display = ('product', 'code', 'priority', 'outcome_type',
                    'outcome_value', 'is_terminal', 'effective_month',
                    'is_archived')
    list_filter = ('product', 'outcome_type', 'is_archived')


@admin.register(models.MotorBasisRule)
class MotorBasisRuleAdmin(ReadOnlyGridAdmin):
    # S-2: versioned config, written only by the audited loader service
    # (core.motor_basis) - read-only here like every grid table.
    list_display = ('vehicle_type', 'policy_type', 'basis',
                    'effective_month', 'is_archived', 'source_ref')
    list_filter = ('vehicle_type', 'policy_type', 'basis', 'is_archived')


@admin.register(models.PartnerSlabAssignment)
class PartnerSlabAssignmentAdmin(ReadOnlyGridAdmin):
    # S-6: written only by the audited assignment service
    # (core.partner_slabs.assign_slab) - read-only here.
    list_display = ('partner', 'slab', 'effective_month', 'is_archived',
                    'note')
    list_filter = ('slab', 'is_archived')


class VendorRowInline(ReadOnlyTabularInline):
    model = models.VendorRow
    extra = 0
    fields = ('source_index', 'status', 'name', 'vendor_code', 'match_basis',
              'matched_partner', 'reason')
    readonly_fields = fields


@admin.register(models.GridLoadBatch)
class GridLoadBatchAdmin(ReadOnlyGridAdmin):
    # OPERABILITY-1 slice C: written only by grid_month_load (stage /
    # load_draft / activate / abandon - each role-gated and audited) -
    # read-only here. The pinned workbook bytes are deliberately NOT shown.
    list_display = ('id', 'shape_code', 'slab', 'effective_month', 'status',
                    'original_filename', 'book_md5', 'created_by',
                    'drafted_by', 'activated_by', 'closed_by', 'created_at')
    list_filter = ('status', 'shape_code', 'effective_month')
    exclude = ('book_blob',)


@admin.register(models.VendorSyncBatch)
class VendorSyncBatchAdmin(ReadOnlyGridAdmin):
    # DR-3: written only by the vendor_sync services (stage_payload /
    # commit_batch - staged, audited, commit role-gated) - read-only here.
    list_display = ('id', 'source_label', 'status', 'uploaded_by',
                    'committed_by', 'committed_at', 'created_at')
    list_filter = ('status',)
    inlines = [VendorRowInline]


@admin.register(models.PaymentLedgerEntry)
class PaymentLedgerEntryAdmin(ReadOnlyGridAdmin):
    # E5: written only by the ledger service (record_payment / record_tds_deposit
    # / record_gst_deposit - audited, Finance/Admin-gated) - read-only here.
    list_display = ('id', 'batch', 'payment_status', 'amount_paid',
                    'tds_deposit_status', 'gst_deposit_status', 'updated_at')
    list_filter = ('payment_status', 'tds_deposit_status', 'gst_deposit_status')


@admin.register(models.CommissionHold)
class CommissionHoldAdmin(ReadOnlyGridAdmin):
    # E7: written only by the payout-hold derivation inside the audited
    # generate flow (payout_holds.py, Finance/Admin-gated) - read-only here.
    list_display = ('id', 'record', 'kind', 'status', 'held_amount',
                    'hold_pct', 'batch', 'released_batch', 'created_at')
    list_filter = ('kind', 'status')


@admin.register(models.Document)
class DocumentAdmin(ReadOnlyGridAdmin):
    # E2: written only by the audited core.documents.store (a write-once frozen
    # artifact; in-place update is blocked at the model layer) - read-only here.
    list_display = ('id', 'kind', 'original_filename', 'byte_size',
                    'storage_backend', 'payout_batch', 'partner', 'created_at')
    list_filter = ('kind', 'storage_backend')

    def get_queryset(self, request):
        # Never SELECT the (potentially large) blob column in the changelist -
        # it is bytes the list never renders; the byte_size column reports size.
        return super().get_queryset(request).defer('blob')


@admin.register(models.TemplateProposal)
class TemplateProposalAdmin(ReadOnlyGridAdmin):
    """OPERABILITY-1 slice D: read-only here too. A proposal is applied
    through the reviewed route or not at all - the admin back door would
    skip the diff, the lint and the Finance gate."""
    list_display = ('id', 'name', 'status', 'created_at')
    list_filter = ('status',)
    search_fields = ('name',)


@admin.register(models.AdjustmentEntry)
class AdjustmentEntryAdmin(ReadOnlyAdmin):
    """ADJ-1: read-only in admin - the service is the only writer."""
    list_display = ('id', 'cycle_month', 'partner', 'kind', 'gross_amount',
                    'net_payable', 'status', 'current_step', 'raised_by',
                    'payout_batch')
    list_filter = ('status', 'kind', 'cycle_month')
    search_fields = ('partner__name', 'reason', 'linked_policy_no')


@admin.register(models.AdjustmentDecision)
class AdjustmentDecisionAdmin(ReadOnlyAdmin):
    list_display = ('id', 'entry', 'step', 'decision', 'decided_by', 'timestamp')
