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
