"""DRF serializers for the M1/M2 read surfaces (Sprint 2).

Read-only projections for the ingestion + grid endpoints. Write paths go
through the ingestion / grids SERVICES (which own the safety rules), not
through ModelSerializer.create - so the HTTP layer can never bypass validation
/ de-duplication / normalisation.
"""
from rest_framework import serializers

from core import models


class IngestionRowSerializer(serializers.ModelSerializer):
    resolved_partner = serializers.CharField(
        source='resolved_partner.name', default=None, read_only=True)
    resolved_insurer = serializers.CharField(
        source='resolved_insurer.canonical_name', default=None, read_only=True)
    policy_id = serializers.IntegerField(source='policy.id', default=None,
                                         read_only=True)

    class Meta:
        model = models.IngestionRow
        fields = ('id', 'source_row_number', 'status', 'reason', 'policy_no',
                  'product', 'segment', 'plan_type', 'insurer_raw',
                  'partner_raw', 'net_premium', 'sum_insured', 'issue_date',
                  'resolved_partner', 'resolved_insurer', 'dedup_key',
                  'policy_id')


class IngestionBatchSerializer(serializers.ModelSerializer):
    source_template = serializers.CharField(
        source='source_template.name', default=None, read_only=True)
    counts = serializers.SerializerMethodField()

    class Meta:
        model = models.IngestionBatch
        fields = ('id', 'cycle_month', 'source', 'source_template', 'status',
                  'original_filename', 'notes', 'counts', 'created_at')

    def get_counts(self, obj):
        return obj.counts()


class IngestionBatchDetailSerializer(IngestionBatchSerializer):
    rows = IngestionRowSerializer(many=True, read_only=True)

    class Meta(IngestionBatchSerializer.Meta):
        fields = IngestionBatchSerializer.Meta.fields + ('rows',)


class RateGridSerializer(serializers.ModelSerializer):
    class Meta:
        model = models.RateGrid
        fields = ('id', 'product', 'segment', 'insurer', 'partner_type',
                  'sum_insured_band', 'rate', 'effective_month', 'is_archived',
                  'created_at')


class SourceTemplateSerializer(serializers.ModelSerializer):
    class Meta:
        model = models.SourceTemplate
        fields = ('id', 'name', 'source', 'sheet_name', 'header_row_index',
                  'column_map', 'is_active')


# ---------------------------------------------------------------------------
# M4 - reconciliation read surfaces (Sprint 3)
# ---------------------------------------------------------------------------

class InsurerMisRowSerializer(serializers.ModelSerializer):
    resolved_insurer = serializers.CharField(
        source='resolved_insurer.canonical_name', default=None, read_only=True)
    matched_policy_no = serializers.CharField(
        source='matched_policy.policy_no', default=None, read_only=True)

    class Meta:
        model = models.InsurerMisRow
        fields = ('id', 'source_row_number', 'status', 'reason', 'policy_no',
                  'insurer_raw', 'resolved_insurer', 'insurer_premium',
                  'incoming_commission', 'match_key', 'matched_policy_no')


class ReconciliationItemSerializer(serializers.ModelSerializer):
    policy_no = serializers.CharField(
        source='commission_record.policy.policy_no', read_only=True)
    partner = serializers.CharField(
        source='commission_record.policy.partner.name', read_only=True)
    insurer = serializers.CharField(
        source='commission_record.policy.insurer', read_only=True)
    released_by = serializers.CharField(
        source='released_by.username', default=None, read_only=True)

    class Meta:
        model = models.ReconciliationItem
        fields = ('id', 'commission_record', 'run', 'cycle_month', 'policy_no',
                  'partner', 'insurer', 'match_result', 'insurer_mis_row',
                  'insurer_premium', 'premium_variance', 'premium_matched',
                  'incoming_commission', 'outgoing_commission',
                  'outgoing_basis', 'commission_margin',
                  'incoming_exceeds_outgoing', 'payout_hold', 'hold_state',
                  'hold_reason', 'first_held_cycle', 'cycles_carried',
                  'released_by', 'released_at', 'release_note', 'created_at')


class ReconciliationRunSerializer(serializers.ModelSerializer):
    mis_counts = serializers.SerializerMethodField()
    item_counts = serializers.SerializerMethodField()

    class Meta:
        model = models.ReconciliationRun
        fields = ('id', 'cycle_month', 'status', 'original_filename', 'notes',
                  'mis_counts', 'item_counts', 'created_at')

    def get_mis_counts(self, obj):
        return obj.mis_counts()

    def get_item_counts(self, obj):
        return obj.item_counts()


class ReconciliationRunDetailSerializer(ReconciliationRunSerializer):
    mis_rows = InsurerMisRowSerializer(many=True, read_only=True)
    items = ReconciliationItemSerializer(many=True, read_only=True)

    class Meta(ReconciliationRunSerializer.Meta):
        fields = ReconciliationRunSerializer.Meta.fields + ('mis_rows',
                                                            'items')


# ---------------------------------------------------------------------------
# M5/M10 - approval workflow + audit read surfaces (Sprint 4)
# ---------------------------------------------------------------------------

class CommissionRecordApprovalSerializer(serializers.ModelSerializer):
    """A record as it appears in an approval queue / decision response: its
    workflow pointer (current_step / status) plus the figures + provenance an
    approver needs to decide. Read-only; state moves only through the decide
    endpoint, never a serializer write."""
    policy_no = serializers.CharField(
        source='policy.policy_no', read_only=True)
    partner = serializers.CharField(
        source='policy.partner.name', read_only=True)
    insurer = serializers.CharField(source='policy.insurer', read_only=True)
    product = serializers.CharField(source='policy.product', read_only=True)

    class Meta:
        model = models.CommissionRecord
        fields = ('id', 'policy_no', 'partner', 'insurer', 'product',
                  'status', 'current_step', 'rate_used', 'tier_pct_used',
                  'gross_referral', 'gst_amount', 'final_referral', 'tds_pct',
                  'tds_amount', 'net_payable', 'incoming_commission',
                  'hold_reason', 'updated_at')


class ApprovalSerializer(serializers.ModelSerializer):
    """One approval-history row: WHO did WHAT at which step, with the
    BEFORE/AFTER snapshot of an EDIT (M10 audit trail)."""
    actor = serializers.CharField(source='actor.username', read_only=True)

    class Meta:
        model = models.Approval
        fields = ('id', 'policy', 'step', 'actor', 'decision', 'comment',
                  'before_values', 'after_values', 'timestamp')
