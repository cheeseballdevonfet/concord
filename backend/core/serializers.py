"""DRF serializers for the M1/M2 read surfaces (Sprint 2).

Read-only projections for the ingestion + grid endpoints. Write paths go
through the ingestion / grids SERVICES (which own the safety rules), not
through ModelSerializer.create - so the HTTP layer can never bypass validation
/ de-duplication / normalisation.
"""
from django.utils import timezone
from rest_framework import serializers

from core import batch_retire
from core import multi_year_base
from core import approvals, ingestion, insurers, invoices, models, partners, \
    payouts, rate_rules, zero_sweep


class IngestionRowSerializer(serializers.ModelSerializer):
    resolved_partner = serializers.CharField(
        source='resolved_partner.name', default=None, read_only=True)
    resolved_insurer = serializers.CharField(
        source='resolved_insurer.canonical_name', default=None, read_only=True)
    policy_id = serializers.IntegerField(source='policy.id', default=None,
                                         read_only=True)
    # IN-HOUSE-TAG-1: held only because the partner is BeyondSure's own
    # business (ingestion.is_in_house_row) - the screen tags it In-house.
    in_house = serializers.SerializerMethodField()

    def get_in_house(self, obj):
        return ingestion.is_in_house_row(obj)

    class Meta:
        model = models.IngestionRow
        # U-1(ii): the s25 grid-resolution keys (vehicle_type/ppt) + the
        # U-1(i) A1 output-contract columns are surfaced here so the
        # Business Closure staging panel can render EVERYTHING a row
        # captured (a held row's fix needs the full picture).
        fields = ('id', 'source_row_number', 'status', 'reason', 'policy_no',
                  'product', 'segment', 'plan_type', 'insurer_raw',
                  'partner_raw', 'net_premium', 'sum_insured', 'issue_date',
                  'vehicle_type', 'ppt', 'od_amount', 'tp_amount',
                  'gst_amount', 'customer_name', 'login_date', 'ncb', 'pt',
                  'lead_status', 'remark', 'product_attributes',
                  'resolved_partner', 'resolved_insurer', 'dedup_key',
                  'policy_id', 'in_house')


class IngestionBatchSerializer(serializers.ModelSerializer):
    source_template = serializers.CharField(
        source='source_template.name', default=None, read_only=True)
    counts = serializers.SerializerMethodField()
    # IN-HOUSE-TAG-1: of counts.HELD, how many are BeyondSure's own business
    # (ingestion.in_house_row_count) - the screen shows them apart.
    in_house_rows = serializers.SerializerMethodField()

    class Meta:
        model = models.IngestionBatch
        fields = ('id', 'cycle_month', 'source', 'source_template', 'status',
                  'original_filename', 'notes', 'counts', 'in_house_rows',
                  'created_at')

    def get_counts(self, obj):
        return obj.counts()

    def get_in_house_rows(self, obj):
        return ingestion.in_house_row_count(obj)


class IngestionBatchDetailSerializer(IngestionBatchSerializer):
    rows = IngestionRowSerializer(many=True, read_only=True)
    # The two onboarding lists (which insurer / partner spellings the masters
    # do not know, and how many rows wait on each). Derived SERVER-side by
    # ingestion.unresolved_masters - the single source; the screen words these
    # numbers and never rederives the classification.
    unresolved = serializers.SerializerMethodField()
    # UPLOAD-MONTH-GUARD-1: how the batch's dated rows sit against the month
    # it was uploaded for (ingestion.month_check - the single source).
    month_check = serializers.SerializerMethodField()
    # UPLOAD-WITHDRAW-1: may this user withdraw the upload, how much would
    # go, and what stops it (batch_retire.outlook - the single source).
    retire = serializers.SerializerMethodField()
    # RELIST-CONFIRM-1: the rows held as "listed again", each with the
    # earlier policy it is held against (ingestion.relisted_rows), and
    # whether this user may confirm they are two policies.
    relisted = serializers.SerializerMethodField()
    can_confirm_distinct = serializers.SerializerMethodField()
    # Resolve-UI capability flags (SPRINT_CLOSURE_RESOLVE_UI_PLAN task 1):
    # derived PER REQUEST by calling the imported single-source gates (the
    # ledger `can_edit` precedent) - the Closure screen hides/disables on
    # these, never a client-side role list; the write views stay the
    # enforcement point. No request in context -> False, fail-safe.
    can_revalidate = serializers.SerializerMethodField()
    can_edit_insurers = serializers.SerializerMethodField()
    can_edit_partners = serializers.SerializerMethodField()

    class Meta(IngestionBatchSerializer.Meta):
        fields = IngestionBatchSerializer.Meta.fields + (
            'rows', 'unresolved', 'month_check', 'retire', 'relisted',
            'can_confirm_distinct', 'can_revalidate', 'can_edit_insurers',
            'can_edit_partners')

    def get_unresolved(self, obj):
        return ingestion.unresolved_masters(obj)

    def get_month_check(self, obj):
        return ingestion.month_check(obj)

    def get_retire(self, obj):
        return batch_retire.outlook(obj, self._request_user())

    def get_relisted(self, obj):
        return ingestion.relisted_rows(obj)

    def get_can_confirm_distinct(self, obj):
        return ingestion.can_confirm_distinct(self._request_user())

    def _request_user(self):
        return getattr(self.context.get('request'), 'user', None)

    def get_can_revalidate(self, obj):
        return ingestion.can_close_business(self._request_user())

    def get_can_edit_insurers(self, obj):
        return insurers.can_edit_insurers(self._request_user())

    def get_can_edit_partners(self, obj):
        return partners.can_edit_partners(self._request_user())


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
    # DR-1 (RECON-SLA) hold-aging state. age_days / sla_aged are query-free: they
    # read `now` + `sla_days` from serializer context (the HoldQueue view passes
    # them once per response); with no context, sla_aged falls back to the
    # server-stamped sla_escalated_at (never a per-row config query).
    age_days = serializers.SerializerMethodField()
    sla_aged = serializers.SerializerMethodField()

    def _held_at(self, obj):
        return obj.first_held_at or obj.created_at

    def get_age_days(self, obj):
        if not obj.payout_hold or obj.hold_state != models.HoldState.OPEN:
            return None
        held_at = self._held_at(obj)
        if held_at is None:
            return None
        now = self.context.get('now') or timezone.now()
        return (now - held_at).days

    def get_sla_aged(self, obj):
        """True if this OPEN hold has been escalated (server-stamped) or is past
        the SLA the view supplied - so the UI can badge it without knowing the
        threshold. False when neither signal is present."""
        if obj.sla_escalated_at is not None:
            return True
        sla_days = self.context.get('sla_days')
        age = self.get_age_days(obj)
        return bool(sla_days is not None and age is not None and age >= sla_days)

    class Meta:
        model = models.ReconciliationItem
        fields = ('id', 'commission_record', 'run', 'cycle_month', 'policy_no',
                  'partner', 'insurer', 'match_result', 'insurer_mis_row',
                  'insurer_premium', 'premium_variance', 'premium_matched',
                  'incoming_commission', 'outgoing_commission',
                  'outgoing_basis', 'commission_margin',
                  'incoming_exceeds_outgoing', 'payout_hold', 'hold_state',
                  'hold_reason', 'first_held_cycle', 'cycles_carried',
                  'first_held_at', 'sla_escalated_at', 'age_days', 'sla_aged',
                  'released_by', 'released_at', 'release_note', 'created_at')


class MisColumnMappingSerializer(serializers.ModelSerializer):
    """U-4(iii): a per-insurer MIS column mapping (versioned+audited config
    DATA - the OQ-4 mitigation). Read shape; writes go through the
    recon.save_mapping SERVICE (which validates canonical keys + audits),
    never a serializer save."""
    insurer = serializers.CharField(
        source='insurer.canonical_name', default=None, read_only=True)
    insurer_id = serializers.IntegerField(
        source='insurer.id', default=None, read_only=True)

    class Meta:
        model = models.MisColumnMapping
        fields = ('id', 'name', 'insurer', 'insurer_id', 'column_map',
                  'sheet_name', 'header_row_index',
                  'policy_no_book_pattern', 'policy_no_statement_pattern',
                  'posting_ref_column', 'policy_no_prefix',
                  'policy_no_suffix', 'is_active', 'updated_at')


class InsurerSerializer(serializers.ModelSerializer):
    """DR-1b: an insurer-master row - the MIS-mapping editor's pinned-insurer
    picker (and the master-onboarding create response). The PICKER never
    auto-creates: an UNKNOWN insurer is HELD (surfaced); the create route is
    a separate, explicit, role-gated human act (views.InsurerListView.post)."""

    class Meta:
        model = models.Insurer
        fields = ('id', 'canonical_name')


class InsurerAliasSerializer(serializers.ModelSerializer):
    """Master-onboarding task 1: the created raw-spelling -> canonical-insurer
    mapping, echoed back by the alias-add route. `insurer` is the pk."""

    class Meta:
        model = models.InsurerAlias
        fields = ('id', 'insurer', 'raw_name', 'normalized_key')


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
    endpoint, never a serializer write.

    DR-5 [D-3 SEGREGATION]: prior_signer / same_actor_blocked mirror the
    server's same-actor guard (approvals.prior_step_approval - the single
    source decide() itself gates on) so the UI can say "you signed the prior
    stage" BEFORE a 403 - never a rederived client-side rule. The requesting
    user comes from the serializer context; without one the flag is False
    and the server guard still enforces."""
    policy_no = serializers.CharField(
        source='policy.policy_no', read_only=True)
    partner = serializers.CharField(
        source='policy.partner.name', read_only=True)
    insurer = serializers.CharField(source='policy.insurer', read_only=True)
    product = serializers.CharField(source='policy.product', read_only=True)
    product_label = serializers.SerializerMethodField()
    prior_signer = serializers.SerializerMethodField()
    same_actor_blocked = serializers.SerializerMethodField()
    batch_locked = serializers.SerializerMethodField()
    batch_locked_reason = serializers.SerializerMethodField()
    # s92 (AUD-B4-001): THE APPROVAL GATE is where a silent zero does its
    # damage - an approver signing a Rs 0.00 row that looks like every other
    # completed row. Same single source as the payout row; NULL for ordinary
    # records. It INFORMS, it does not block: whether a zero should pay or
    # HOLD is the client's open item 18, and inventing a refusal here would
    # be deciding it for them.
    zero_payout = serializers.SerializerMethodField()

    class Meta:
        model = models.CommissionRecord
        fields = ('id', 'policy_no', 'partner', 'insurer', 'product',
                  'product_label', 'status', 'current_step', 'rate_used',
                  'gross_referral', 'gst_amount',
                  'final_referral', 'tds_pct', 'tds_amount', 'net_payable',
                  'incoming_commission', 'hold_reason', 'updated_at',
                  'prior_signer', 'same_actor_blocked',
                  'batch_locked', 'batch_locked_reason', 'zero_payout',
                  'rule_priced', 'money_edited')

    def get_zero_payout(self, obj):
        return zero_sweep.flag_for(obj)

    # s102 review: the latest audited money EDIT, said at the moment of
    # signing - the figure is NOT the grid's. Single source
    # approvals.money_edit_for; informs, never blocks.
    money_edited = serializers.SerializerMethodField()

    def get_money_edited(self, obj):
        return approvals.money_edit_for(obj)

    # s101 (D-26 amended): a record priced by a terminal RateRule rather
    # than a grid cell - the SAAS portability 5% - said at the moment of
    # signing, with the rule's own reason verbatim. Single source
    # rate_rules.flag_for; it informs, it never blocks (the chain IS the
    # review Pooja asked for).
    rule_priced = serializers.SerializerMethodField()

    def get_rule_priced(self, obj):
        return rate_rules.flag_for(obj)

    def get_product_label(self, obj):
        # The ProductLine label is single-sourced in models; serve it here (as
        # the Master Payout serializer does) so the UI never redeclares it.
        return models.ProductLine(obj.policy.product).label

    def get_prior_signer(self, obj):
        # Who holds the governing sign-off of the stage before current_step
        # (None at the first step / no recorded prior APPROVE). Served to ANY
        # viewer - it is decision-history fact, not a secret.
        row = approvals.prior_step_approval(obj)
        return row.actor.username if row is not None else None

    def get_same_actor_blocked(self, obj):
        # True when the REQUESTING user is that governing signer - the one
        # person decide() will refuse an APPROVE from (DR-5/D-3).
        row = approvals.prior_step_approval(obj)
        if row is None:
            return False
        user = getattr(self.context.get('request'), 'user', None)
        pk = getattr(user, 'pk', None)
        return pk is not None and row.actor_id == pk

    def get_batch_locked_reason(self, obj):
        # SLICE 2: the SERVER's verdict on whether this record's money may
        # still be changed (its payout batch has been staged / sent / settled).
        # approvals.batch_lock_reason is the exact single source decide()
        # refuses on - never a rederived client-side rule. Identity-free, so
        # it is the same answer for every viewer; memoised per instance because
        # both methods want it and it costs a query.
        if not hasattr(obj, '_batch_lock'):
            obj._batch_lock = approvals.batch_lock_reason(obj)
        return obj._batch_lock

    def get_batch_locked(self, obj):
        return self.get_batch_locked_reason(obj) is not None


class ApprovalSerializer(serializers.ModelSerializer):
    """One approval-history row: WHO did WHAT at which step, with the
    BEFORE/AFTER snapshot of an EDIT (M10 audit trail)."""
    actor = serializers.CharField(source='actor.username', read_only=True)

    class Meta:
        model = models.Approval
        fields = ('id', 'policy', 'step', 'actor', 'decision', 'comment',
                  'before_values', 'after_values', 'timestamp')


# ---------------------------------------------------------------------------
# Master Payout read surfaces (M3 output, spec screen 5) - READ-ONLY over the
# engine's computed CommissionRecords. The composite display status + all
# derivations come from core.payouts (single source); NO money is recomputed
# and engine.py is not touched (seam (a)). A HELD record's money fields are
# NULL and are served as null (the UI shows a dash + reason - never a guess).
# ---------------------------------------------------------------------------

class PayoutRowSerializer(serializers.ModelSerializer):
    """A commission record as one Master Payout table row: policy facts + the
    already-computed figures + the composite status/step the row shows."""
    policy_no = serializers.CharField(source='policy.policy_no', read_only=True)
    partner = serializers.CharField(
        source='policy.partner.name', read_only=True)
    insurer = serializers.CharField(source='policy.insurer', read_only=True)
    product = serializers.CharField(source='policy.product', read_only=True)
    product_label = serializers.SerializerMethodField()
    segment = serializers.CharField(source='policy.segment', read_only=True)
    net_premium = serializers.DecimalField(
        source='policy.net_premium', max_digits=14, decimal_places=2,
        read_only=True)
    display_status = serializers.SerializerMethodField()
    status_label = serializers.SerializerMethodField()
    step_label = serializers.SerializerMethodField()
    # s92 (AUD-B4-001): the zero-payout verdict ON THE ROW. A zero rate is the
    # one failure shape that raises no hold and looks finished, and until now
    # it was surfaced only on a report someone had to choose to open. NULL for
    # every ordinary row; single source zero_sweep.flag_for - never a second
    # copy of the predicate. It ADDS a warning, it reclassifies nothing.
    zero_payout = serializers.SerializerMethodField()
    # PAY-7 / AUD-P6-001: the partner's payability, ON THE ROW. Since s91 a
    # non-payable partner's policies are SKIPPED by the run and REFUSED by
    # generate - correctly - but nothing said so anywhere, so a row simply
    # never acquired a figure and nobody could tell why. NULL for the ordinary
    # payable partner; a reason string for the in-house ones (D-04).
    non_payable = serializers.SerializerMethodField()
    # s101: the figure came from a RateRule, not a grid cell (the SAAS
    # portability 5%, D-26 amended). NULL for every ordinary row; the rule's
    # code + reason for the rest, so the sheet shows WHY a rate exists that
    # no grid cell explains. Single source rate_rules.flag_for.
    rule_priced = serializers.SerializerMethodField()

    class Meta:
        model = models.CommissionRecord
        fields = ('id', 'policy_no', 'partner', 'product', 'product_label',
                  'segment', 'insurer', 'net_premium', 'rate_used',
                  'gross_referral', 'gst_amount', 'tds_pct',
                  'tds_amount', 'net_payable', 'status', 'display_status',
                  'status_label', 'current_step', 'step_label', 'hold_reason',
                  # AUD-2ND-004: WHICH KIND of hold, as data. It rode inside
                  # hold_reason as a '[VERSION] ' prefix until s107 follow-on
                  # 54, so no consumer could filter or count by it.
                  'hold_category',
                  'zero_payout', 'non_payable', 'rule_priced', 'money_edited')

    def get_zero_payout(self, obj):
        return zero_sweep.flag_for(obj)

    # s102 review: the latest audited money EDIT ON THE ROW (the sheet showed
    # an edited 4% exactly like a grid 4%). Single source
    # approvals.money_edit_for.
    money_edited = serializers.SerializerMethodField()

    def get_money_edited(self, obj):
        return approvals.money_edit_for(obj)

    def get_rule_priced(self, obj):
        return rate_rules.flag_for(obj)

    def get_non_payable(self, obj):
        partner = obj.policy.partner
        if partner is None or partner.is_payable:
            return None
        return {
            'partner': partner.name,
            'reason': partner.non_payable_reason,
            # partners.non_payable_note is the SINGLE source of the refusal
            # sentence the run and the generate both quote - the row shows
            # the same words, never a second wording of the same rule.
            'note': partners.non_payable_note(partner),
        }

    def get_product_label(self, obj):
        return models.ProductLine(obj.policy.product).label

    def get_display_status(self, obj):
        return payouts.display_status(obj)

    def get_status_label(self, obj):
        return payouts.DISPLAY_LABELS[payouts.display_status(obj)]

    def get_step_label(self, obj):
        return payouts.step_label(obj)


class PayoutDetailSerializer(PayoutRowSerializer):
    """The row plus the drawer's explainability payload: the full derivation
    snapshots, partner-tier / TDS-basis labels, calc basis, the rate-grid
    provenance link, the reconciliation summary, and a real audit timeline."""
    partner_type = serializers.CharField(
        source='policy.partner.partner_type', read_only=True)
    partner_type_label = serializers.SerializerMethodField()
    tds_basis = serializers.CharField(
        source='policy.partner.tds_basis', read_only=True)
    tds_basis_label = serializers.SerializerMethodField()
    gst_registered = serializers.BooleanField(
        source='policy.partner.gst_registered', read_only=True)
    calc_basis = serializers.SerializerMethodField()
    calc_base = serializers.SerializerMethodField()
    rate_grid = serializers.SerializerMethodField()
    reconciliation = serializers.SerializerMethodField()
    audit = serializers.SerializerMethodField()
    # E7: the record's active payout-layer hold (50/50 renewal hold) - the
    # drawer's provenance line; single source payouts.payout_hold_5050.
    payout_hold = serializers.SerializerMethodField()
    # U-1(ii): the policy's s25 grid-resolution keys + A1 output-contract
    # provenance, surfaced in the drawer (read-only, straight off Policy).
    # source_gst_amount is Policy.gst_amount (the SOURCE-reported GST on
    # the premium) - named apart from the record's computed gst_amount so
    # the two can never be conflated in the UI.
    vehicle_type = serializers.CharField(
        source='policy.vehicle_type', read_only=True)
    ppt = serializers.IntegerField(source='policy.ppt', read_only=True)
    od_amount = serializers.DecimalField(
        source='policy.od_amount', max_digits=14, decimal_places=2,
        read_only=True)
    tp_amount = serializers.DecimalField(
        source='policy.tp_amount', max_digits=14, decimal_places=2,
        read_only=True)
    source_gst_amount = serializers.DecimalField(
        source='policy.gst_amount', max_digits=14, decimal_places=2,
        read_only=True)
    customer_name = serializers.CharField(
        source='policy.customer_name', read_only=True)
    login_date = serializers.DateField(
        source='policy.login_date', read_only=True)
    ncb = serializers.CharField(source='policy.ncb', read_only=True)
    pt = serializers.IntegerField(source='policy.pt', read_only=True)
    lead_status = serializers.CharField(
        source='policy.lead_status', read_only=True)
    remark = serializers.CharField(source='policy.remark', read_only=True)
    product_attributes = serializers.JSONField(
        source='policy.product_attributes', read_only=True)
    # REC-1 (GAP-S5a screen, s107 follow-on 40): what the record drawer's
    # "Record cancellation" act needs and what it shows afterwards. The
    # policy id is what the act posts; the payout batch is what decides the
    # consequence line (paid -> a recovery of the paid figures, unpaid ->
    # held); the cancellation is the read-only chip once one exists. All
    # read straight off the models - nothing here computes.
    policy_id = serializers.IntegerField(source='policy.id', read_only=True)
    payout_batch = serializers.SerializerMethodField()
    cancellation = serializers.SerializerMethodField()

    class Meta(PayoutRowSerializer.Meta):
        fields = PayoutRowSerializer.Meta.fields + (
            'final_referral', 'incoming_commission', 'partner_type',
            'partner_type_label', 'tds_basis', 'tds_basis_label',
            'gst_registered', 'calc_basis', 'calc_base', 'rate_grid',
            'reconciliation', 'audit', 'payout_hold', 'updated_at',
            'vehicle_type', 'ppt', 'od_amount', 'tp_amount',
            'source_gst_amount', 'customer_name', 'login_date', 'ncb',
            'pt', 'lead_status', 'remark', 'product_attributes',
            'policy_id', 'payout_batch', 'cancellation')

    def get_payout_batch(self, obj):
        """The batch this record is a member of, or None. `paid` is the ONE
        definition recoveries.is_paid uses (a non-DRAFT batch)."""
        if obj.payout_batch_id is None:
            return None
        from core import recoveries
        b = obj.payout_batch
        return {
            'id': b.id,
            'month': b.month.isoformat(),
            'run_no': b.run_no,
            'status': b.status,
            'status_label': models.PayoutBatchStatus(b.status).label,
            'paid': recoveries.is_paid(obj),
        }

    def get_cancellation(self, obj):
        """The recorded cancellation on this policy and its recovery, or
        None. Read through the guard's own lookup (one definition)."""
        from core import cancellation_guard, recoveries
        c = cancellation_guard.cancellation_for(obj.policy)
        if c is None:
            return None
        r = getattr(c, 'recovery', None)
        return {
            'id': c.id,
            'cancelled_on': c.cancelled_on.isoformat(),
            'source': c.source,
            'source_label': c.get_source_display(),
            'reference': c.reference,
            'note': c.note,
            'recovery': recoveries.row(r) if r is not None else None,
        }

    def get_partner_type_label(self, obj):
        return models.PartnerType(obj.policy.partner.partner_type).label

    def get_tds_basis_label(self, obj):
        return models.TdsBasis(obj.policy.partner.tds_basis).label

    def get_calc_basis(self, obj):
        return payouts.calc_basis_label(obj)

    def get_calc_base(self, obj):
        """The figure the derivation chain's first row multiplies - the
        engine's own motor_basis provenance when present (s107 motor
        release: an OD-basis row prices on od_amount), net premium
        everywhere else. The chain must start at the TRUE base or its
        arithmetic does not foot."""
        my = (obj.applied_rules or {}).get('multi_year_term') or {}
        if (my.get('divided_base') and obj.rate_used is not None
                and multi_year_base.confirmed_term(obj.policy)
                == my.get('term_years')):
            # MY-1: the rate multiplied the premium divided by the term -
            # said only while that confirmation stands (a withdrawn one
            # leaves the stamp until the next run rewrites the record).
            return {'field': 'multi_year_divided',
                    'label': '%s / %s years (multi-year)' % (
                        'OD premium' if my.get('base_field') == 'od_amount'
                        else 'Net premium', my.get('term_years')),
                    'value': my['divided_base']}
        mb = (obj.applied_rules or {}).get('motor_basis') or {}
        if mb.get('base_field') == 'od_amount':
            return {'field': 'od_amount', 'label': 'OD premium',
                    'value': (str(obj.policy.od_amount)
                              if obj.policy.od_amount is not None else None)}
        return {'field': 'net_premium', 'label': 'Net premium',
                'value': (str(obj.policy.net_premium)
                          if obj.policy.net_premium is not None else None)}

    def get_rate_grid(self, obj):
        return payouts.rate_grid_ref(obj)

    def get_reconciliation(self, obj):
        return payouts.reconciliation_summary(obj)

    def get_audit(self, obj):
        return payouts.audit_timeline(obj)

    def get_payout_hold(self, obj):
        return payouts.payout_hold_5050(obj)


# ---------------------------------------------------------------------------
# Audit log (M10, spec screen 13) - READ-ONLY over the append-only AuditLog.
# The row is served VERBATIM: the actor's username (or null = system-initiated)
# and the raw before/after JSON passed through unchanged (money kept as the
# recorded exact-decimal string - never reformatted as a live figure). No write
# path exposes this model; the model layer itself forbids update/delete.
# ---------------------------------------------------------------------------

class AuditLogSerializer(serializers.ModelSerializer):
    """One audit-trail row: WHO (username, or null=system) did WHAT (action) to
    which ENTITY, when, with the before/after snapshot. before/after are raw
    JSON passed through verbatim (the nullable FK -> null idiom, so a system-
    initiated row serialises actor as null)."""
    actor = serializers.CharField(
        source='actor.username', default=None, read_only=True)

    class Meta:
        model = models.AuditLog
        fields = ('id', 'actor', 'action', 'entity_type', 'entity_id',
                  'before_values', 'after_values', 'timestamp')


# ---------------------------------------------------------------------------
# Partners (U-5, spec screen 10) - the partner master directory + alias
# mappings + effective-dated slab provenance. READ projections; the write
# side (alias add/remove, slab assignment) goes through the partners / grids
# SERVICES so the HTTP layer never bypasses GAP-S2f validation / audit.
# Money-neutral: nothing here rates or pays.
# ---------------------------------------------------------------------------

class PartnerAliasSerializer(serializers.ModelSerializer):
    """One raw-spelling -> canonical-Partner mapping (M1 resolution DATA)."""
    class Meta:
        model = models.PartnerAlias
        fields = ('id', 'raw_name', 'normalized_key', 'created_at')


class PartnerSlabAssignmentSerializer(serializers.ModelSerializer):
    """One effective-dated slab assignment row (history retained; archived
    rows kept for provenance)."""
    slab_code = serializers.CharField(source='slab.code', read_only=True)
    slab_label = serializers.CharField(source='slab.label', read_only=True)

    class Meta:
        model = models.PartnerSlabAssignment
        fields = ('id', 'slab_code', 'slab_label', 'effective_month',
                  'is_archived', 'note', 'created_at')


class PartnerListSerializer(serializers.ModelSerializer):
    """Directory row. alias_count is annotated on the queryset (no N+1);
    partner_code is the stable backend key (U-5 increment 1) - the UI shows
    the NAME but carries the code. current_slab is the slab resolved as of
    today (full provenance in the detail)."""
    partner_type_label = serializers.CharField(
        source='get_partner_type_display', read_only=True)
    tds_basis_label = serializers.CharField(
        source='get_tds_basis_display', read_only=True)
    alias_count = serializers.IntegerField(read_only=True)
    current_slab = serializers.SerializerMethodField()

    class Meta:
        model = models.Partner
        fields = ('id', 'name', 'partner_code', 'partner_type',
                  'partner_type_label', 'gst_registered', 'tds_basis',
                  'tds_basis_label', 'rm', 'renewal_hold_flag',
                  'alias_count', 'current_slab',
                  # PAY-7 / AUD-P6-001: the payability switch was ENFORCED in
                  # calc_runs and invoices.generate_batch since s91 and
                  # appeared in NO serializer, view or frontend file - so
                  # Tirupati (partner id 9, D-04) was blocked in code and
                  # invisible on every screen. A rule nobody can see reads as
                  # the platform silently skipping a partner.
                  'is_payable', 'non_payable_reason')

    def get_current_slab(self, obj):
        return partners.slab_provenance(obj)['slab_code']


class PartnerDetailSerializer(PartnerListSerializer):
    """One partner's full record: every master field + its alias mappings +
    effective-dated slab assignments + the slab resolution (with SOURCE +
    reason - an unresolved slab surfaces WHY, never a borrowed one)."""
    aliases = PartnerAliasSerializer(many=True, read_only=True)
    slab_assignments = serializers.SerializerMethodField()
    slab_resolution = serializers.SerializerMethodField()
    # Place-of-supply master data (2026-07-22): READ-ONLY here on purpose. It
    # decides the CGST/SGST-vs-IGST presentation on the payout advice, and it
    # is BLANK until the partner-state list finance sent is loaded - surfacing
    # it makes the gap visible rather than silent. No field-edit write path
    # exists on this screen yet (the load route is its own small sprint).
    state_label = serializers.SerializerMethodField()

    class Meta(PartnerListSerializer.Meta):
        fields = PartnerListSerializer.Meta.fields + (
            'emails', 'aliases', 'slab_assignments', 'slab_resolution',
            'state_code', 'state_label', 'gstin',
            # PARTNER-DOC-FMT-1: on the DETAIL only - a PAN is not directory
            # data and stays off the list rows.
            'pan', 'registered_address',
            'created_at', 'updated_at')

    def get_state_label(self, obj):
        return invoices._state_label(obj.state_code)

    def get_slab_assignments(self, obj):
        rows = obj.slab_assignments.select_related('slab').order_by(
            '-effective_month', '-id')
        return PartnerSlabAssignmentSerializer(rows, many=True).data

    def get_slab_resolution(self, obj):
        return partners.slab_provenance(obj)


# ---------------------------------------------------------------------------
# Notifications (U-8, spec screen 11, M8) - the in-app feed / send-log row.
# READ-ONLY projection; every row is STAGED (seam (b): no dispatch path). Labels
# are single-sourced from the model choices (get_*_display). commission_record
# is the record the feed row deep-links to (null when the event is run/batch-
# level). Money-neutral: this serialises no blessed figure.
# ---------------------------------------------------------------------------

class NotificationSerializer(serializers.ModelSerializer):
    """One notification (U-8). actor is the triggering user (null = system);
    is_read mirrors read_at; recipient_* say who a future send WOULD reach
    (staged, never sent)."""
    kind_label = serializers.CharField(source='get_kind_display', read_only=True)
    severity_label = serializers.CharField(
        source='get_severity_display', read_only=True)
    status_label = serializers.CharField(
        source='get_status_display', read_only=True)
    actor = serializers.CharField(
        source='actor.username', default=None, read_only=True)
    is_read = serializers.BooleanField(read_only=True)

    class Meta:
        model = models.Notification
        fields = ('id', 'kind', 'kind_label', 'severity', 'severity_label',
                  'status', 'status_label', 'title', 'body', 'entity_type',
                  'entity_id', 'commission_record', 'recipient_emails',
                  'recipient_hint', 'actor', 'is_read', 'read_at', 'created_at')


# ---------------------------------------------------------------------------
# Vendor / Partner sync (DR-3) - staged payload review rows. READ-ONLY
# projection: staging writes go through vendor_sync.stage_payload and the
# commit through vendor_sync.commit_batch (role-gated + audited SERVICES),
# never a serializer save. Labels single-sourced from the model choices.
# ---------------------------------------------------------------------------

class VendorRowSerializer(serializers.ModelSerializer):
    """One staged vendor row (DR-3): the parsed candidate fields + the
    classification outcome + the match provenance + the CONFLICT diff /
    additive proposals the review screen renders."""
    status_label = serializers.CharField(source='get_status_display',
                                         read_only=True)
    matched_partner = serializers.CharField(
        source='matched_partner.name', default=None, read_only=True)
    matched_partner_id = serializers.IntegerField(
        source='matched_partner.id', default=None, read_only=True)

    class Meta:
        model = models.VendorRow
        fields = ('id', 'source_index', 'status', 'status_label', 'reason',
                  'commit_blocked_reason', 'vendor_code', 'name',
                  'partner_type', 'gst_registered', 'tds_basis', 'gstin',
                  'pan', 'registered_address',
                  'email', 'rm', 'state', 'match_basis', 'matched_partner',
                  'matched_partner_id', 'diff', 'raw')


class VendorSyncBatchSerializer(serializers.ModelSerializer):
    status_label = serializers.CharField(source='get_status_display',
                                         read_only=True)
    uploaded_by = serializers.CharField(
        source='uploaded_by.username', default=None, read_only=True)
    committed_by = serializers.CharField(
        source='committed_by.username', default=None, read_only=True)
    counts = serializers.SerializerMethodField()

    class Meta:
        model = models.VendorSyncBatch
        fields = ('id', 'source_label', 'original_filename', 'status',
                  'status_label', 'notes', 'uploaded_by', 'committed_by',
                  'committed_at', 'counts', 'created_at')

    def get_counts(self, obj):
        return obj.counts()


class VendorSyncBatchDetailSerializer(VendorSyncBatchSerializer):
    rows = VendorRowSerializer(many=True, read_only=True)

    class Meta(VendorSyncBatchSerializer.Meta):
        fields = VendorSyncBatchSerializer.Meta.fields + ('rows',)
