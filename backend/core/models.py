"""Concord core domain models (PROPOSAL.md section 8, walking skeleton).

Sprint 0 scope: structure only - relationships, constraints, and the
single-source choice sets. NO calculation logic lives here (that is
Sprint 1, sign-off seam (a)), and NO rate / GST / TDS / tier percentage
appears as a code constant anywhere in this file: those are versioned
CONFIG DATA (RateGrid now; engine config models land with the engine).

FULL-CHAIN single sources (CLAUDE.md lists the downstream surfaces):
  - ProductLine   -> RateGrid + calc basis + reports + dashboards
  - Role          -> RBAC scopes + UI gates + audit-log actor set
  - ApprovalStep  -> workflow state machine + Approval records + routing
Downstream layers must import these choices, never redeclare them.
"""
from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.db import models

from core import normalize


# ---------------------------------------------------------------------------
# Single-source choice sets
# ---------------------------------------------------------------------------

class ProductLine(models.TextChoices):
    HEALTH = 'HEALTH', 'Health'
    MOTOR = 'MOTOR', 'Motor'
    LIFE = 'LIFE', 'Life'
    SME = 'SME', 'SME'
    TRAVEL = 'TRAVEL', 'Travel'


class Role(models.TextChoices):
    ADMIN = 'ADMIN', 'Admin'
    OPERATIONS = 'OPERATIONS', 'Operations'
    FINANCE = 'FINANCE', 'Finance'
    VIEWER = 'VIEWER', 'Viewer'


class ApprovalStep(models.TextChoices):
    # BRD chain: Pooja (Operations) -> Rashi (Review) -> Deepak (Approve)
    # -> Finance (Release). Steps are stages, not people: actual approvers
    # are User assignments, so staffing changes are data, not code.
    OPERATIONS = 'OPERATIONS', 'Operations check'
    REVIEW = 'REVIEW', 'Review'
    APPROVE = 'APPROVE', 'Approve'
    RELEASE = 'RELEASE', 'Finance release'


# Canonical chain order - the S4 workflow state machine derives from this
# list; nothing else may hardcode the sequence.
APPROVAL_CHAIN = [
    ApprovalStep.OPERATIONS,
    ApprovalStep.REVIEW,
    ApprovalStep.APPROVE,
    ApprovalStep.RELEASE,
]


class PartnerType(models.TextChoices):
    # Drives the partner-tier share of incoming commission. The tier
    # PERCENTAGES are config data (engine config, Sprint 1) - never code.
    TYPE_1 = 'TYPE_1', 'Type 1 (current)'
    TYPE_2 = 'TYPE_2', 'Type 2 (SaaS)'


class TdsBasis(models.TextChoices):
    # TDS percentages themselves are config data, never code constants.
    ORGANISATION = 'ORGANISATION', 'Organisation / GST-registered'
    INDIVIDUAL = 'INDIVIDUAL', 'Individual'


class ConfigKey(models.TextChoices):
    # The commission engine's versioned config KEYS (Sprint 1). The
    # PERCENTAGES are CalcConfig DATA, never code constants - this enum names
    # WHICH knob, not its value. Single source: the engine + config admin
    # import these; nothing redeclares them (FULL-CHAIN PROPAGATION).
    GST_PCT = 'GST_PCT', 'GST percent (added to gross referral)'
    TDS_PCT = 'TDS_PCT', 'TDS percent (on gross referral), keyed by TDS basis'
    TIER_PCT = 'TIER_PCT', 'Partner tier percent, keyed by partner type'
    RENEWAL_HOLD_PCT = ('RENEWAL_HOLD_PCT',
                        'Renewal-only held fraction (split deferred, GAP-S1b)')


class PolicySource(models.TextChoices):
    PORTAL = 'PORTAL', 'Portal'
    LEAD = 'LEAD', 'Lead sheet'
    UPLOAD = 'UPLOAD', 'Bulk upload'


class IngestionBatchStatus(models.TextChoices):
    # M1 lifecycle (Sprint 2). A batch is a Business-Closure ingestion run.
    UPLOADED = 'UPLOADED', 'Uploaded / parsed'
    VALIDATED = 'VALIDATED', 'Validated'
    CONSOLIDATED = 'CONSOLIDATED', 'Consolidated to policies'
    FAILED = 'FAILED', 'Failed (file could not be parsed)'


class IngestionRowStatus(models.TextChoices):
    # Per-row outcome of validation + resolution (M1). Every non-VALID/
    # non-CONSOLIDATED row is SURFACED with a reason - NO SILENT WRONG PAYOUT
    # extends to ingestion: a broken/ambiguous row is held or errored, never
    # coerced to a guessed value and never silently dropped.
    VALID = 'VALID', 'Valid (ready to consolidate)'
    CONSOLIDATED = 'CONSOLIDATED', 'Consolidated to a policy'
    ERROR = 'ERROR', 'Validation error (missing / invalid required field)'
    DUPLICATE = 'DUPLICATE', 'Duplicate of an existing policy'
    HELD = 'HELD', 'Held (unresolved partner / insurer or identity conflict)'


class CommissionStatus(models.TextChoices):
    CALCULATED = 'CALCULATED', 'Calculated'
    HOLD = 'HOLD', 'Hold'
    APPROVED = 'APPROVED', 'Approved'
    # Terminal: an approver KILLED this record in the S4 approval chain -
    # distinct from HOLD (held for a later cycle). GAP-S4a. Deliberately
    # NOT in MONEY_REQUIRED_STATUSES: a rejected record carries no payable
    # (exempt from the money constraint, like HOLD) and falls OUT of the
    # recon / payout scope. FULL-CHAIN: the status_valid CheckConstraint
    # (auto via CommissionStatus.values), serializers, admin, recon scope.
    REJECTED = 'REJECTED', 'Rejected'


# Statuses that assert a real payable figure: the computed money + the
# explainability snapshots MUST be present (the GAP-S1c CheckConstraint
# enforces it at the DB). HOLD is deliberately absent - a held record carries
# NULL money + a hold_reason, never fabricated numbers. Single source: the
# constraint AND the engine import this; nothing redeclares the set.
MONEY_REQUIRED_STATUSES = (
    CommissionStatus.CALCULATED,
    CommissionStatus.APPROVED,
)


class MatchResult(models.TextChoices):
    MATCHED = 'MATCHED', 'Matched'
    MISMATCH = 'MISMATCH', 'Mismatch'
    # Distinct from MISMATCH: no insurer MIS row was found at all. Kept
    # separate because it splits Pending Payout (non-receipt) from the
    # Error Report (variance / out>in) downstream, and matches the
    # "explicit unknown, never coerce" rule.
    NOT_FOUND = 'NOT_FOUND', 'No insurer MIS row found'


class ReconciliationRunStatus(models.TextChoices):
    # M4 lifecycle (Sprint 3): one insurer-MIS reconciliation run per cycle.
    UPLOADED = 'UPLOADED', 'Uploaded / parsed'
    RECONCILED = 'RECONCILED', 'Reconciled against the Master Payout'
    FAILED = 'FAILED', 'Failed (file could not be parsed)'


class InsurerMisRowStatus(models.TextChoices):
    # Per-row outcome of an insurer-MIS row against the Master Payout (M4).
    # Every non-MATCHED row is SURFACED with a reason - NO SILENT WRONG PAYOUT
    # extends to reconciliation: an unresolvable, ambiguous or unmatched MIS
    # row is held for review, never silently dropped or coerced.
    MATCHED = 'MATCHED', 'Matched to a Master Payout record'
    UNMATCHED = 'UNMATCHED', 'No Master Payout record found for this MIS row'
    AMBIGUOUS = 'AMBIGUOUS', 'Conflicting MIS rows share one policy identity'
    ERROR = 'ERROR', 'Invalid / unparseable field or unresolved insurer'
    DUPLICATE = 'DUPLICATE', 'Duplicate MIS row within this run'


class HoldState(models.TextChoices):
    # Payout-hold lifecycle (GAP-S3c). A blank value = never held (matched).
    # Exactly one OPEN item exists per record (the current hold): re-reconciling
    # supersedes the record's prior OPEN item, so a stale item can neither be
    # released nor re-carried.
    OPEN = 'OPEN', 'On hold (carries to the next cycle)'
    RELEASED = 'RELEASED', 'Released by a reviewer'
    SUPERSEDED = 'SUPERSEDED', 'Superseded by a later reconciliation'


class ApprovalDecision(models.TextChoices):
    APPROVE = 'APPROVE', 'Approve'
    REJECT = 'REJECT', 'Reject'
    SEND_BACK = 'SEND_BACK', 'Send back'
    EDIT = 'EDIT', 'Edit'


class PayoutBatchStatus(models.TextChoices):
    # Provisional lifecycle (Stage C of the process flow); S5 confirms.
    DRAFT = 'DRAFT', 'Draft'
    GENERATED = 'GENERATED', 'Generated'
    SENT = 'SENT', 'Sent'
    PAID = 'PAID', 'Paid'


class InvoiceParty(models.TextChoices):
    INSURER = 'INSURER', 'Insurer'
    PARTNER = 'PARTNER', 'Partner'


class InvoiceStatus(models.TextChoices):
    # Provisional lifecycle; S5 (invoicing) confirms.
    DRAFT = 'DRAFT', 'Draft'
    RAISED = 'RAISED', 'Raised'
    PAID = 'PAID', 'Paid'


# ---------------------------------------------------------------------------
# Users & roles (M9)
# ---------------------------------------------------------------------------

class User(AbstractUser):
    """Platform user. Role default is VIEWER: least privilege by default."""
    role = models.CharField(
        max_length=20, choices=Role.choices, default=Role.VIEWER)

    def __str__(self):
        return '%s (%s)' % (self.username, self.role)


# ---------------------------------------------------------------------------
# Partner master
# ---------------------------------------------------------------------------

class Partner(models.Model):
    """Referral partner master. partner_type IS the rate-tier link
    (PROPOSAL section 5 rules); no separate tier mapping table needed yet."""
    name = models.CharField(
        max_length=200, unique=True,
        help_text='Canonical partner name (M1 normalises inbound variants '
                  'to this).')
    normalized_key = models.CharField(
        max_length=200, unique=True, blank=True, default='',
        help_text='normalize_name(name); the trivial-noise (case/whitespace) '
                  'match key for M1 resolution. Semantic variants map via '
                  'PartnerAlias. Computed on save (default is a migration '
                  'placeholder only - never persists past the first save).')
    partner_type = models.CharField(
        max_length=20, choices=PartnerType.choices)
    gst_registered = models.BooleanField(
        help_text='GST registration status - affects TDS basis.')
    tds_basis = models.CharField(max_length=20, choices=TdsBasis.choices)
    rm = models.CharField(
        max_length=200, blank=True, help_text='Relationship manager.')
    emails = models.JSONField(
        default=list, blank=True,
        help_text='List of notification recipient email addresses.')
    renewal_hold_flag = models.BooleanField(
        default=False,
        help_text='Renewal-only partner: the partial-release hold rule '
                  'applies (percentages are engine config, not code).')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def save(self, *args, **kwargs):
        self.normalized_key = normalize.normalize_name(self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


# ---------------------------------------------------------------------------
# Referral rate grids (M2) - versioned config DATA, never code
# ---------------------------------------------------------------------------

class RateGrid(models.Model):
    """One versioned referral-rate cell. History is retained for audit:
    supersede by archiving + inserting a new row, never by editing in
    place. Rows referenced by a CommissionRecord cannot be deleted
    (PROTECT from CommissionRecord.rate_grid)."""
    product = models.CharField(max_length=20, choices=ProductLine.choices)
    segment = models.CharField(max_length=100)
    insurer = models.CharField(max_length=200)
    partner_type = models.CharField(
        max_length=20, choices=PartnerType.choices)
    sum_insured_band = models.CharField(
        max_length=100, blank=True,
        help_text='Sum-insured banding label; blank = applies to all bands. '
                  '(Band scheme is locked in Sprint 2 with the grid '
                  'template.)')
    rate = models.DecimalField(
        max_digits=9, decimal_places=4,
        help_text='Referral rate in PERCENT units: 17.5 means 17.5%.')
    effective_month = models.DateField(
        help_text='First day of the month this grid version applies to '
                  '(the version key).')
    is_archived = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            # Partial unique: only ONE ACTIVE (non-archived) row per version
            # key. Archived rows are unconstrained, so the documented
            # supersede-by-archive-then-reinsert correction workflow is
            # possible (a full unique key would block it). Partial unique
            # indexes work on both SQLite and PostgreSQL.
            models.UniqueConstraint(
                fields=['product', 'segment', 'insurer', 'partner_type',
                        'sum_insured_band', 'effective_month'],
                condition=models.Q(is_archived=False),
                name='uniq_active_rategrid_version_key'),
            # A referral rate is never negative. Stop a sign-flipped / fat-
            # fingered rate at the source so the engine can never compute a
            # negative payout (defence in depth with the engine HOLD guard).
            models.CheckConstraint(
                condition=models.Q(rate__gte=0),
                name='rategrid_rate_non_negative'),
        ]

    def __str__(self):
        return '%s/%s/%s %s @%s' % (
            self.product, self.segment, self.insurer, self.partner_type,
            self.effective_month)


class CalcConfig(models.Model):
    """One versioned commission-engine config value (GST %, TDS % per basis,
    tier % per partner type, renewal-hold %). CONFIG NOT CODE: finance/ops
    adjust these without a release and every change is versioned for audit.

    Versioning mirrors RateGrid exactly: supersede by archiving + inserting a
    new row (never edit in place), and a partial-unique index allows only ONE
    active row per version key so archived history is retained. The engine
    resolves the active value effective on-or-before a cycle month; a missing
    value routes the affected policy to HOLD, never a hardcoded default
    (NO SILENT WRONG PAYOUT)."""
    key = models.CharField(max_length=32, choices=ConfigKey.choices)
    qualifier = models.CharField(
        max_length=32, blank=True,
        help_text='Dimension the value is keyed by: a TdsBasis value for '
                  'TDS_PCT, a PartnerType value for TIER_PCT; blank for the '
                  'global keys (GST_PCT, RENEWAL_HOLD_PCT). The resolver keys '
                  'strictly by this string against the owning choice set - a '
                  'mis-keyed qualifier is simply not matched, so the affected '
                  'policy routes to HOLD (never a silent wrong value).')
    value = models.DecimalField(
        max_digits=7, decimal_places=4,
        help_text='PERCENT units: 18 means 18%, 2 means 2%. Versioned config '
                  'DATA - never a code constant.')
    effective_month = models.DateField(
        help_text='First day of the month this value applies from '
                  '(the version key).')
    is_archived = models.BooleanField(default=False)
    note = models.CharField(
        max_length=200, blank=True,
        help_text='Provenance / sign-off reference for this value.')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            # Partial unique: exactly one ACTIVE row per (key, qualifier,
            # effective_month). Archived rows are unconstrained so the
            # archive-then-reinsert correction workflow is possible. Works on
            # SQLite and PostgreSQL alike.
            models.UniqueConstraint(
                fields=['key', 'qualifier', 'effective_month'],
                condition=models.Q(is_archived=False),
                name='uniq_active_calcconfig_version_key'),
            # GST / TDS / tier / renewal-hold percentages are never negative.
            # Reject a bad config value at the source (defence in depth with
            # the engine HOLD guard) so no negative payout can be computed.
            models.CheckConstraint(
                condition=models.Q(value__gte=0),
                name='calcconfig_value_non_negative'),
        ]

    def __str__(self):
        q = ('/%s' % self.qualifier) if self.qualifier else ''
        return '%s%s = %s%% @%s' % (self.key, q, self.value,
                                    self.effective_month)


# ---------------------------------------------------------------------------
# Policies (M1) - unified across product lines
# ---------------------------------------------------------------------------

class Policy(models.Model):
    """Unified policy row (consolidates the per-product masters).
    Product-line-specific fields go in product_attributes."""
    # GAP-S2a (resolved Sprint 2): policy_no is NO LONGER globally unique.
    # The real data proves it is not clean-unique - a RENEWAL reuses the
    # number in a new period, and numbers can collide across insurers. The
    # de-duplication identity is dedup_key (insurer + policy_no + issue_date),
    # unique below; policy_no alone is just an indexed lookup field.
    policy_no = models.CharField(max_length=100, db_index=True)
    partner = models.ForeignKey(
        Partner, on_delete=models.PROTECT, related_name='policies')
    insurer_ref = models.ForeignKey(
        'Insurer', on_delete=models.PROTECT, null=True, blank=True,
        related_name='policies',
        help_text='Canonical insurer master link (M2 normalisation). The '
                  'engine still joins rate grids on the insurer STRING; this '
                  'FK is provenance / reporting. NULL for rows not created '
                  'via M1 ingestion.')
    ingestion_batch = models.ForeignKey(
        'IngestionBatch', on_delete=models.PROTECT, null=True, blank=True,
        related_name='policies',
        help_text='The Business-Closure ingestion run that consolidated this '
                  'policy (M1 provenance). NULL for fixtures / manual rows.')
    dedup_key = models.CharField(
        max_length=400, blank=True, default='', db_index=True,
        help_text='Business-identity key (insurer + policy_no + issue_date), '
                  'computed on save. Unique: it de-duplicates re-uploads while '
                  'permitting renewals (same number, new period). GAP-S2a. '
                  '(default is a migration placeholder - recomputed on save.)')
    product = models.CharField(max_length=20, choices=ProductLine.choices)
    segment = models.CharField(max_length=100, blank=True)
    plan_type = models.CharField(
        max_length=100, blank=True, help_text='Type / plan.')
    insurer = models.CharField(max_length=200)
    net_premium = models.DecimalField(max_digits=14, decimal_places=2)
    od_amount = models.DecimalField(
        max_digits=14, decimal_places=2, null=True, blank=True,
        help_text='Motor only: Own Damage premium. NULL = not applicable '
                  'or not yet known - never coerced to 0.')
    tp_amount = models.DecimalField(
        max_digits=14, decimal_places=2, null=True, blank=True,
        help_text='Motor only: Third Party premium. NULL = not applicable '
                  'or not yet known - never coerced to 0.')
    gst_amount = models.DecimalField(
        max_digits=14, decimal_places=2, null=True, blank=True,
        help_text='GST on the premium as reported by the source.')
    sum_insured = models.DecimalField(
        max_digits=16, decimal_places=2, null=True, blank=True)
    issue_date = models.DateField(null=True, blank=True)
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)
    product_attributes = models.JSONField(
        default=dict, blank=True,
        help_text='Product-line-specific fields (vehicle category, policy '
                  'structure, etc.).')
    source = models.CharField(max_length=20, choices=PolicySource.choices)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = 'policies'
        constraints = [
            # De-duplication identity (GAP-S2a). Exactly one Policy per
            # (insurer, policy_no, issue_date). The M1 consolidation service
            # never attempts a colliding insert (it routes duplicates to a
            # surfaced DUPLICATE row); this constraint is the DB backstop
            # against a race / bug silently creating a twin.
            models.UniqueConstraint(
                fields=['dedup_key'], name='uniq_policy_dedup_key'),
        ]

    def save(self, *args, **kwargs):
        # Identity is derived, never hand-set: recompute on every save so it
        # can never drift from the fields it summarises.
        self.dedup_key = normalize.policy_dedup_key(
            self.insurer, self.policy_no, self.issue_date)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.policy_no


# ---------------------------------------------------------------------------
# Commission records (M3 output) - structure only in Sprint 0
# ---------------------------------------------------------------------------

class CommissionRecord(models.Model):
    """Per-policy calculation result. Values are snapshots for
    explainability: rate_used + tier_pct_used + tds_pct + rate_grid record
    exactly which config produced the figures. The ENGINE that fills this
    in is Sprint 1 (sign-off seam (a)) - nothing here computes anything.

    All computed-money fields are NULLABLE ON PURPOSE: a record routed to
    HOLD (e.g. an unresolved rate or motor OD/TP basis) exists with NULL
    money + status=HOLD + hold_reason, never with fabricated numbers
    (NO SILENT WRONG PAYOUT). A future sprint may add a conditional
    CheckConstraint (status in (CALCULATED, APPROVED) => money NOT NULL)
    once the engine defines exactly which fields each status requires."""
    policy = models.OneToOneField(
        Policy, on_delete=models.PROTECT, related_name='commission_record')
    rate_grid = models.ForeignKey(
        RateGrid, on_delete=models.PROTECT, null=True, blank=True,
        related_name='commission_records',
        help_text='Grid row the rate came from (provenance). PROTECT: a '
                  'used grid row can be archived but never deleted.')
    rate_used = models.DecimalField(
        max_digits=9, decimal_places=4, null=True, blank=True,
        help_text='Exact rate applied, PERCENT units - explainability '
                  'snapshot. NULL until computed / for HOLD records.')
    tier_pct_used = models.DecimalField(
        max_digits=5, decimal_places=2, null=True, blank=True,
        help_text='Partner-tier percent applied (Type 1 / Type 2) - '
                  'snapshot of mutable config at calc time so the tier '
                  'component stays explainable after finance edits it.')
    gross_referral = models.DecimalField(
        max_digits=14, decimal_places=2, null=True, blank=True)
    gst_amount = models.DecimalField(
        max_digits=14, decimal_places=2, null=True, blank=True)
    final_referral = models.DecimalField(
        max_digits=14, decimal_places=2, null=True, blank=True)
    tds_pct = models.DecimalField(
        max_digits=5, decimal_places=2, null=True, blank=True,
        help_text='TDS applied, PERCENT units - snapshot of config at calc '
                  'time. NULL until computed / for HOLD records.')
    tds_amount = models.DecimalField(
        max_digits=14, decimal_places=2, null=True, blank=True)
    net_payable = models.DecimalField(
        max_digits=14, decimal_places=2, null=True, blank=True)
    incoming_commission = models.DecimalField(
        max_digits=14, decimal_places=2, null=True, blank=True,
        help_text='Commission receivable from the insurer for this policy '
                  '(for the out-vs-in reconciliation check). NULL until '
                  'known from insurer MIS - never assumed.')
    status = models.CharField(
        max_length=20, choices=CommissionStatus.choices,
        help_text='No default on purpose: the writer must state the status '
                  'explicitly (HOLD beats a plausible guess). A DB '
                  'CheckConstraint rejects an empty/invalid value so an '
                  'omitted status cannot silently persist as "".')
    hold_reason = models.CharField(
        max_length=500, blank=True,
        help_text='Why this record is on HOLD (unresolved rate, ambiguous '
                  'motor basis, ...) - surfaced, never silently defaulted.')
    current_step = models.CharField(
        max_length=20, choices=ApprovalStep.choices, blank=True,
        help_text='S4 approval-chain pointer: the step whose approver must '
                  'act next (blank = not in the chain / terminal). A '
                  'CALCULATED record is enqueued at APPROVAL_CHAIN[0]; '
                  'APPROVE advances it, the final APPROVE sets '
                  'status=APPROVED, REJECT sets status=REJECTED, SEND_BACK '
                  'moves it to the prior step. Order single source: '
                  'core.models.APPROVAL_CHAIN.')
    payout_batch = models.ForeignKey(
        'PayoutBatch', on_delete=models.PROTECT, null=True, blank=True,
        related_name='commission_records')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            # Machine-enforce "state the status explicitly": an omitted
            # status would otherwise persist as '' (CharField empty-string
            # default) - an invalid limbo matching no workflow queue.
            models.CheckConstraint(
                condition=models.Q(status__in=CommissionStatus.values),
                name='commissionrecord_status_valid'),
            # GAP-S1c: a record asserting a payable figure (CALCULATED /
            # APPROVED) must carry the full computed money set AND the
            # explainability snapshots - never partial, never NULL. A HOLD
            # record is exempt (NULL money + hold_reason). The engine only
            # ever writes these two shapes; the DB refuses any other.
            models.CheckConstraint(
                condition=(
                    ~models.Q(status__in=MONEY_REQUIRED_STATUSES)
                    | (
                        models.Q(rate_used__isnull=False)
                        & models.Q(tier_pct_used__isnull=False)
                        & models.Q(gross_referral__isnull=False)
                        & models.Q(gst_amount__isnull=False)
                        & models.Q(final_referral__isnull=False)
                        & models.Q(tds_pct__isnull=False)
                        & models.Q(tds_amount__isnull=False)
                        & models.Q(net_payable__isnull=False)
                    )
                ),
                name='commissionrecord_calculated_money_present'),
        ]

    def __str__(self):
        return 'commission for %s [%s]' % (self.policy_id, self.status)


# ---------------------------------------------------------------------------
# Reconciliation (M4, Sprint 3) - insurer MIS vs Master Payout
# ---------------------------------------------------------------------------

class ReconciliationRun(models.Model):
    """One insurer-MIS reconciliation run for a payout cycle (mirrors
    IngestionBatch): an insurer MIS file/feed parsed into staged InsurerMisRow
    records, then matched against the Master Payout's CommissionRecords to
    produce per-record ReconciliationItems. Counts are DERIVED live from the
    rows/items, never a stored, drift-prone snapshot."""
    cycle_month = models.DateField(
        help_text='First day of the payout cycle this run reconciles.')
    original_filename = models.CharField(max_length=500, blank=True)
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True,
        blank=True, related_name='reconciliation_runs')
    status = models.CharField(
        max_length=20, choices=ReconciliationRunStatus.choices,
        default=ReconciliationRunStatus.UPLOADED)
    notes = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def mis_counts(self):
        """Per-status insurer-MIS row counts + total (always live)."""
        out = {s: 0 for s in InsurerMisRowStatus.values}
        for row in (self.mis_rows.values('status').order_by()
                    .annotate(n=models.Count('id'))):
            out[row['status']] = row['n']
        out['total'] = sum(out[s] for s in InsurerMisRowStatus.values)
        return out

    def item_counts(self):
        """Per-match-result item counts + total + the live on-hold count."""
        out = {s: 0 for s in MatchResult.values}
        for row in (self.items.values('match_result').order_by()
                    .annotate(n=models.Count('id'))):
            out[row['match_result']] = row['n']
        out['total'] = sum(out[s] for s in MatchResult.values)
        out['on_hold'] = self.items.filter(
            payout_hold=True, hold_state=HoldState.OPEN).count()
        return out

    def __str__(self):
        return 'recon run %s / %s [%s]' % (
            self.pk, self.cycle_month, self.status)


class InsurerMisRow(models.Model):
    """One staged insurer-MIS row (mirrors IngestionRow): raw provenance +
    parsed policy_no / insurer / premium / incoming commission, resolved
    against the insurer master, plus its cross-reference outcome against the
    Master Payout. A row that cannot be parsed or whose insurer does not
    resolve is ERRORed and surfaced; a valid row matching no policy stays
    UNMATCHED (an insurer reporting a policy we do not have is itself a
    finding) - never silently dropped (NO SILENT WRONG PAYOUT)."""
    run = models.ForeignKey(
        ReconciliationRun, on_delete=models.CASCADE, related_name='mis_rows')
    source_row_number = models.IntegerField(
        help_text='1-based row number in the source sheet.')
    raw = models.JSONField(
        default=dict, blank=True,
        help_text='Raw source cells keyed by source header - full provenance.')
    policy_no = models.CharField(max_length=100, blank=True)
    insurer_raw = models.CharField(max_length=200, blank=True)
    insurer_premium = models.DecimalField(
        max_digits=14, decimal_places=2, null=True, blank=True,
        help_text='Premium as reported by the insurer MIS. NULL = not present '
                  'in the MIS (an explicit unknown, never 0).')
    incoming_commission = models.DecimalField(
        max_digits=14, decimal_places=2, null=True, blank=True,
        help_text='Commission the insurer pays BeyondSure for this policy. '
                  'NULL = not present in the MIS - never assumed.')
    resolved_insurer = models.ForeignKey(
        'Insurer', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='mis_rows')
    match_key = models.CharField(
        max_length=400, blank=True, db_index=True,
        help_text='canonical-insurer|normalised-policy-no - the key a Policy '
                  'is matched on. Excludes issue_date (an insurer MIS rarely '
                  'carries it); a key shared by >1 policy is surfaced as '
                  'ambiguous, never silently picked.')
    matched_policy = models.ForeignKey(
        'Policy', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='mis_rows',
        help_text='The Policy this row reconciled against (NULL until/if '
                  'matched).')
    status = models.CharField(
        max_length=20, choices=InsurerMisRowStatus.choices,
        help_text='No default: the recon service states the outcome '
                  'explicitly (mirrors IngestionRow.status).')
    reason = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['run_id', 'source_row_number']

    def __str__(self):
        return 'mis row %s of run %s [%s]' % (
            self.source_row_number, self.run_id, self.status)


class ReconciliationItem(models.Model):
    """One CommissionRecord's reconciliation outcome for ONE cycle. GAP-S3b:
    this is per-cycle HISTORY - a fresh item per run, so carry-forward across
    cycles is expressible rather than an in-place overwrite (the FK, not the
    old OneToOne, is what makes that possible). GAP-S3a: it holds PROPOSAL
    section 6's three checks as TYPED fields (policy match / premium match /
    incoming>outgoing). GAP-S3c: the payout-hold lifecycle is typed too - which
    cycle it was first held, how many cycles it has carried, and who released
    it - so Pending-Payout aging and release accountability no longer fall back
    to AuditLog prose.

    NO SILENT WRONG PAYOUT: any value that cannot be confirmed (no MIS row,
    missing insurer premium, an uncomputed outgoing figure) is left NULL and
    the record is held + surfaced, never coerced to a passing 0 / True."""
    commission_record = models.ForeignKey(
        CommissionRecord, on_delete=models.PROTECT,
        related_name='reconciliations')
    run = models.ForeignKey(
        ReconciliationRun, on_delete=models.PROTECT, null=True, blank=True,
        related_name='items')
    cycle_month = models.DateField(
        help_text='Payout cycle this reconciliation is for (the history key).')

    # Check 1 - policy-number match (PROPOSAL section 6).
    insurer_mis_row = models.ForeignKey(
        InsurerMisRow, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='items',
        help_text='The matched insurer MIS row; NULL = NOT_FOUND (no MIS row '
                  'for this policy).')

    # Check 2 - premium-amount match (exact; any difference is surfaced).
    insurer_premium = models.DecimalField(
        max_digits=14, decimal_places=2, null=True, blank=True,
        help_text='Insurer-reported premium (snapshot). NULL = not in MIS.')
    premium_variance = models.DecimalField(
        max_digits=14, decimal_places=2, null=True, blank=True,
        help_text='insurer_premium - policy.net_premium; NULL when either '
                  'side is missing (not computable).')
    premium_matched = models.BooleanField(
        null=True,
        help_text='True only if both premiums are present and exactly equal. '
                  'False = differ or not confirmable. NULL = not evaluated '
                  '(NOT_FOUND).')

    # Check 3 - incoming commission > outgoing commission (loss check).
    incoming_commission = models.DecimalField(
        max_digits=14, decimal_places=2, null=True, blank=True,
        help_text='Commission the insurer pays BeyondSure (from MIS).')
    outgoing_commission = models.DecimalField(
        max_digits=14, decimal_places=2, null=True, blank=True,
        help_text='The Master Payout figure compared against incoming (a '
                  'snapshot of outgoing_basis). NULL for a held / uncomputed '
                  'record.')
    outgoing_basis = models.CharField(
        max_length=32, blank=True,
        help_text='WHICH CommissionRecord figure outgoing_commission snapshots '
                  '(net_payable - confirmed with BeyondSure finance as the '
                  'amount paid to the partner; see recon.OUTGOING_BASIS). '
                  'Recorded per item so an item stays explainable if the basis '
                  'is ever changed.')
    commission_margin = models.DecimalField(
        max_digits=14, decimal_places=2, null=True, blank=True,
        help_text='incoming_commission - outgoing_commission; NULL when not '
                  'computable.')
    incoming_exceeds_outgoing = models.BooleanField(
        null=True,
        help_text='True if incoming strictly exceeds outgoing (healthy). '
                  'False = out >= in (loss / zero-margin, flagged). NULL = not '
                  'computable.')

    match_result = models.CharField(
        max_length=20, choices=MatchResult.choices)

    # Payout-hold lifecycle (GAP-S3c) - typed, not AuditLog prose.
    payout_hold = models.BooleanField(
        default=False,
        help_text='On payout hold (mismatch / not-found / out>=in). Carried '
                  'to the next cycle until a reviewer releases it.')
    hold_state = models.CharField(
        max_length=20, choices=HoldState.choices, blank=True,
        help_text='OPEN = held and carrying (at most one per record); '
                  'RELEASED = a reviewer cleared it; SUPERSEDED = replaced by '
                  'a later cycle/run evaluation; blank = never held (matched '
                  'clean).')
    hold_reason = models.CharField(max_length=500, blank=True)
    first_held_cycle = models.DateField(
        null=True, blank=True,
        help_text='Earliest cycle this record went on hold - carried forward '
                  'unchanged across cycles for Pending-Payout aging.')
    cycles_carried = models.IntegerField(
        default=0,
        help_text='How many PRIOR cycles this record was already on hold '
                  '(0 = first hold).')
    released_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True,
        blank=True, related_name='released_reconciliations')
    released_at = models.DateTimeField(null=True, blank=True)
    release_note = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            # One reconciliation of a given record per run (a run must not
            # double-evaluate a record). Per-cycle HISTORY lives across runs.
            models.UniqueConstraint(
                fields=['commission_record', 'run'],
                name='uniq_recon_item_record_run'),
        ]
        ordering = ['-cycle_month', 'commission_record_id']

    def __str__(self):
        return 'recon for record %s @%s: %s' % (
            self.commission_record_id, self.cycle_month, self.match_result)


# ---------------------------------------------------------------------------
# Approvals (M5) - records only; the state machine is Sprint 4
# ---------------------------------------------------------------------------

class Approval(models.Model):
    policy = models.ForeignKey(
        Policy, on_delete=models.PROTECT, related_name='approvals')
    step = models.CharField(max_length=20, choices=ApprovalStep.choices)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        related_name='approvals')
    decision = models.CharField(
        max_length=20, choices=ApprovalDecision.choices)
    comment = models.TextField(blank=True)
    before_values = models.JSONField(
        null=True, blank=True,
        help_text='Values before an EDIT decision; NULL for non-edits.')
    after_values = models.JSONField(null=True, blank=True)
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['timestamp']

    def __str__(self):
        return '%s %s on %s by %s' % (
            self.step, self.decision, self.policy_id, self.actor_id)


# ---------------------------------------------------------------------------
# Payout batches + invoices (M6) - structure only in Sprint 0
# ---------------------------------------------------------------------------

class PayoutBatch(models.Model):
    month = models.DateField(
        help_text='First day of the payout-cycle month.')
    partner = models.ForeignKey(
        Partner, on_delete=models.PROTECT, related_name='payout_batches')
    total_gross_referral = models.DecimalField(
        max_digits=16, decimal_places=2, null=True, blank=True,
        help_text='NULL until computed from member records - never a '
                  'fake 0.')
    total_gst = models.DecimalField(
        max_digits=16, decimal_places=2, null=True, blank=True)
    total_tds = models.DecimalField(
        max_digits=16, decimal_places=2, null=True, blank=True)
    total_net_payable = models.DecimalField(
        max_digits=16, decimal_places=2, null=True, blank=True)
    status = models.CharField(
        max_length=20, choices=PayoutBatchStatus.choices,
        default=PayoutBatchStatus.DRAFT)
    mis_file_ref = models.CharField(
        max_length=500, blank=True,
        help_text='Document-store reference of the generated partner MIS.')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = 'payout batches'
        constraints = [
            models.UniqueConstraint(
                fields=['month', 'partner'],
                name='uniq_payoutbatch_month_partner'),
        ]

    def __str__(self):
        return 'batch %s / %s [%s]' % (
            self.partner_id, self.month, self.status)


class Invoice(models.Model):
    payout_batch = models.ForeignKey(
        PayoutBatch, on_delete=models.PROTECT, related_name='invoices')
    party = models.CharField(max_length=20, choices=InvoiceParty.choices)
    amount = models.DecimalField(max_digits=16, decimal_places=2)
    gst_amount = models.DecimalField(
        max_digits=16, decimal_places=2, null=True, blank=True,
        help_text='GST on the invoice. NULL = not yet computed (an explicit '
                  'unknown); a genuine zero-GST line is stored as 0.00, not '
                  'NULL, so the two are never conflated on a rendered '
                  'invoice.')
    status = models.CharField(
        max_length=20, choices=InvoiceStatus.choices,
        default=InvoiceStatus.DRAFT)
    doc_ref = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return '%s invoice %s [%s]' % (self.party, self.pk, self.status)


# ---------------------------------------------------------------------------
# Audit log (M10) - append-only, machine-enforced
# ---------------------------------------------------------------------------

class AuditLogQuerySet(models.QuerySet):
    def update(self, **kwargs):
        raise TypeError('AuditLog is append-only: update() is forbidden.')

    def delete(self):
        raise TypeError('AuditLog is append-only: delete() is forbidden.')

    def bulk_update(self, *args, **kwargs):
        raise TypeError('AuditLog is append-only: bulk_update() is '
                        'forbidden.')

    def bulk_create(self, objs, *args, update_conflicts=False, **kwargs):
        # Pure-insert bulk_create is a legitimate append. The update path
        # (INSERT ... ON CONFLICT DO UPDATE) would rewrite existing rows,
        # so only that variant is blocked.
        if update_conflicts:
            raise TypeError('AuditLog is append-only: '
                            'bulk_create(update_conflicts=True) can rewrite '
                            'existing rows.')
        return super().bulk_create(
            objs, *args, update_conflicts=update_conflicts, **kwargs)


class AuditLog(models.Model):
    """Append-only audit trail spanning all entities. The model layer
    blocks every app-level ORM write-that-modifies path: instance
    save-as-update, QuerySet.update / delete / bulk_update, and
    bulk_create(update_conflicts=True). Inserts force INSERT semantics, so
    a recycled primary key raises IntegrityError instead of silently
    updating the existing row. Direct raw SQL / DB access remains the only
    bypass and is out of scope for app code."""
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        null=True, blank=True, related_name='audit_entries',
        help_text='NULL = system-initiated action.')
    action = models.CharField(max_length=100)
    entity_type = models.CharField(max_length=100)
    entity_id = models.CharField(max_length=100)
    before_values = models.JSONField(null=True, blank=True)
    after_values = models.JSONField(null=True, blank=True)
    timestamp = models.DateTimeField(auto_now_add=True)

    objects = AuditLogQuerySet.as_manager()

    class Meta:
        indexes = [
            models.Index(fields=['entity_type', 'entity_id']),
        ]
        ordering = ['timestamp']

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise TypeError(
                'AuditLog is append-only: rows cannot be modified.')
        # Force INSERT: a fresh instance carrying a recycled pk still has
        # _state.adding=True and would otherwise take Django's UPDATE-first
        # path and silently overwrite the existing row. force_insert makes
        # that collision a loud IntegrityError instead.
        kwargs.setdefault('force_insert', True)
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise TypeError('AuditLog is append-only: rows cannot be deleted.')

    def __str__(self):
        return '%s %s %s@%s' % (
            self.timestamp, self.action, self.entity_type, self.entity_id)


# ---------------------------------------------------------------------------
# Insurer master + normalisation (M2, GAP-S2b)
# ---------------------------------------------------------------------------

class Insurer(models.Model):
    """Canonical insurer master. Referral-rate resolution joins a RateGrid to
    a Policy on the insurer STRING; without a master, name variants
    ('ICICI Lombard General Insurance...' vs 'ICICI (Kolkata)') silently fail
    to resolve. M1/M2 normalise every inbound insurer to a canonical row here
    and write its canonical_name into the Policy / RateGrid string - so the
    ENGINE's join (unchanged, seam (a) untouched) always compares like with
    like. Trivial noise (case/whitespace) matches via normalized_key; semantic
    variants map via InsurerAlias. An UNKNOWN insurer is HELD (surfaced),
    never auto-created - a typo must not silently mint a new insurer."""
    canonical_name = models.CharField(max_length=200, unique=True)
    normalized_key = models.CharField(
        max_length=200, unique=True, blank=True,
        help_text='normalize_name(canonical_name); primary match key. '
                  'Computed on save.')
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        self.normalized_key = normalize.normalize_name(self.canonical_name)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.canonical_name


class InsurerAlias(models.Model):
    """A raw inbound insurer spelling mapped to a canonical Insurer (M2). This
    holds the SEMANTIC variants normalisation cannot infer. Matching is by
    normalized_key, unique so one spelling can never map to two insurers."""
    insurer = models.ForeignKey(
        Insurer, on_delete=models.CASCADE, related_name='aliases')
    raw_name = models.CharField(max_length=200)
    normalized_key = models.CharField(
        max_length=200, unique=True, blank=True,
        help_text='normalize_name(raw_name). Computed on save.')
    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        self.normalized_key = normalize.normalize_name(self.raw_name)
        super().save(*args, **kwargs)

    def __str__(self):
        return '%s -> %s' % (self.raw_name, self.insurer.canonical_name)


class PartnerAlias(models.Model):
    """A raw inbound partner spelling mapped to a canonical Partner (M1). The
    real Master Payout maintains this by hand as a 'Partner Name Cleaned'
    column ('MMPL - Naman Pansari' -> 'MMPL'); this is that mapping as
    auditable data. Unmatched partner names are HELD (never auto-created:
    partner drives tier % and payout, so a typo must not mint a new partner
    with a guessed tier). Matching is by normalized_key, unique."""
    partner = models.ForeignKey(
        Partner, on_delete=models.CASCADE, related_name='aliases')
    raw_name = models.CharField(max_length=200)
    normalized_key = models.CharField(
        max_length=200, unique=True, blank=True,
        help_text='normalize_name(raw_name). Computed on save.')
    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        self.normalized_key = normalize.normalize_name(self.raw_name)
        super().save(*args, **kwargs)

    def __str__(self):
        return '%s -> %s' % (self.raw_name, self.partner.name)


# ---------------------------------------------------------------------------
# Ingestion (M1) - source templates + Business-Closure batches + staging rows
# ---------------------------------------------------------------------------

class SourceTemplate(models.Model):
    """A named column-mapping for one inbound Excel layout (M1). PROPOSAL
    assumes standardised upload templates and configurable import mappings so
    different formats (a Customer Report export vs a per-product master)
    ingest without code changes: the map is DATA, not a hardcoded parser.
    (Upload-template LOCKING with finance is OQ-5 - still open; these are
    provisional, derived from the real layouts.)"""
    name = models.CharField(max_length=200, unique=True)
    source = models.CharField(max_length=20, choices=PolicySource.choices)
    sheet_name = models.CharField(
        max_length=200, blank=True,
        help_text='Worksheet to read; blank = the first sheet.')
    header_row_index = models.IntegerField(
        default=0,
        help_text='0-based row holding the column headers; banner/title rows '
                  'above it are skipped (the real Customer Report export puts '
                  'headers on row index 3).')
    column_map = models.JSONField(
        help_text='Canonical policy field -> source header label. Canonical '
                  'keys: policy_no, product, segment, plan_type, insurer, '
                  'partner, net_premium, sum_insured, issue_date. An unmapped '
                  'canonical field is simply absent; validation decides '
                  'whether it was required.')
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name


class IngestionBatch(models.Model):
    """One Business-Closure ingestion run (M1): a file (or feed) brought in
    for a payout cycle, parsed into staging rows, validated, then consolidated
    into Policy records. Counts are DERIVED from the rows (never a stored,
    drift-prone snapshot)."""
    cycle_month = models.DateField(
        help_text='First day of the payout cycle this batch feeds.')
    source = models.CharField(max_length=20, choices=PolicySource.choices)
    source_template = models.ForeignKey(
        SourceTemplate, on_delete=models.PROTECT, null=True, blank=True,
        related_name='batches')
    original_filename = models.CharField(max_length=500, blank=True)
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True,
        blank=True, related_name='ingestion_batches')
    status = models.CharField(
        max_length=20, choices=IngestionBatchStatus.choices,
        default=IngestionBatchStatus.UPLOADED)
    notes = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = 'ingestion batches'

    def counts(self):
        """Per-status row counts + total, derived live from the staging rows
        (the validation panel's numbers - always current, never stale)."""
        out = {s: 0 for s in IngestionRowStatus.values}
        for row in (self.rows.values('status').order_by()
                    .annotate(n=models.Count('id'))):
            out[row['status']] = row['n']
        out['total'] = sum(out[s] for s in IngestionRowStatus.values)
        return out

    def __str__(self):
        return 'batch %s / %s [%s]' % (self.pk, self.cycle_month, self.status)


class IngestionRow(models.Model):
    """One staged source row (M1). Carries the RAW cells (provenance) plus the
    parsed candidate fields, its resolution outcome, and - once consolidated -
    the Policy it became. Every non-VALID row states WHY in `reason`: a broken
    or ambiguous row is ERRORed or HELD and surfaced, never coerced to a
    guessed value and never silently dropped (NO SILENT WRONG PAYOUT)."""
    batch = models.ForeignKey(
        IngestionBatch, on_delete=models.CASCADE, related_name='rows')
    source_row_number = models.IntegerField(
        help_text='1-based row number in the source sheet (for error report '
                  'back-reference).')
    raw = models.JSONField(
        default=dict, blank=True,
        help_text='Raw source cells keyed by source header - full provenance.')
    policy_no = models.CharField(max_length=100, blank=True)
    product = models.CharField(max_length=20, blank=True)
    segment = models.CharField(max_length=100, blank=True)
    plan_type = models.CharField(max_length=100, blank=True)
    insurer_raw = models.CharField(max_length=200, blank=True)
    partner_raw = models.CharField(max_length=200, blank=True)
    net_premium = models.DecimalField(
        max_digits=14, decimal_places=2, null=True, blank=True)
    sum_insured = models.DecimalField(
        max_digits=16, decimal_places=2, null=True, blank=True)
    issue_date = models.DateField(null=True, blank=True)
    resolved_partner = models.ForeignKey(
        Partner, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='ingestion_rows')
    resolved_insurer = models.ForeignKey(
        Insurer, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='ingestion_rows')
    dedup_key = models.CharField(max_length=400, blank=True, db_index=True)
    status = models.CharField(
        max_length=20, choices=IngestionRowStatus.choices,
        help_text='No default: the ingestion service states the outcome '
                  'explicitly (mirrors CommissionRecord.status).')
    reason = models.CharField(max_length=500, blank=True)
    policy = models.ForeignKey(
        Policy, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='ingestion_rows',
        help_text='The Policy this row became once consolidated (NULL until '
                  'then / for non-VALID rows).')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['batch_id', 'source_row_number']

    def __str__(self):
        return 'row %s of batch %s [%s]' % (
            self.source_row_number, self.batch_id, self.status)
