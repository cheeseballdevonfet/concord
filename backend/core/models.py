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


class PolicySource(models.TextChoices):
    PORTAL = 'PORTAL', 'Portal'
    LEAD = 'LEAD', 'Lead sheet'
    UPLOAD = 'UPLOAD', 'Bulk upload'


class CommissionStatus(models.TextChoices):
    CALCULATED = 'CALCULATED', 'Calculated'
    HOLD = 'HOLD', 'Hold'
    APPROVED = 'APPROVED', 'Approved'


class MatchResult(models.TextChoices):
    MATCHED = 'MATCHED', 'Matched'
    MISMATCH = 'MISMATCH', 'Mismatch'
    # Distinct from MISMATCH: no insurer MIS row was found at all. Kept
    # separate because it splits Pending Payout (non-receipt) from the
    # Error Report (variance / out>in) downstream, and matches the
    # "explicit unknown, never coerce" rule.
    NOT_FOUND = 'NOT_FOUND', 'No insurer MIS row found'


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
        ]

    def __str__(self):
        return '%s/%s/%s %s @%s' % (
            self.product, self.segment, self.insurer, self.partner_type,
            self.effective_month)


# ---------------------------------------------------------------------------
# Policies (M1) - unified across product lines
# ---------------------------------------------------------------------------

class Policy(models.Model):
    """Unified policy row (consolidates the per-product masters).
    Product-line-specific fields go in product_attributes."""
    policy_no = models.CharField(max_length=100, unique=True)
    partner = models.ForeignKey(
        Partner, on_delete=models.PROTECT, related_name='policies')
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
        ]

    def __str__(self):
        return 'commission for %s [%s]' % (self.policy_id, self.status)


# ---------------------------------------------------------------------------
# Reconciliation (M4) - structure only in Sprint 0
# ---------------------------------------------------------------------------

class ReconciliationItem(models.Model):
    commission_record = models.OneToOneField(
        CommissionRecord, on_delete=models.PROTECT,
        related_name='reconciliation')
    insurer_mis_value = models.DecimalField(
        max_digits=14, decimal_places=2, null=True, blank=True,
        help_text='Value from insurer MIS. NULL = no MIS row found - an '
                  'explicit unknown, never 0.')
    match_result = models.CharField(
        max_length=20, choices=MatchResult.choices)
    variance = models.DecimalField(
        max_digits=14, decimal_places=2, null=True, blank=True,
        help_text='Difference vs Master Payout; NULL when not computable.')
    hold_reason = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return 'recon for record %s: %s' % (
            self.commission_record_id, self.match_result)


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
