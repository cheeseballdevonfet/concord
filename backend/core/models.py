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
import json
from decimal import Decimal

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
    # PARTNER-PORTAL-1 (s110, Tanish's GO 2026-09-22): a PORTAL-ONLY login.
    # The project-default permission (core.permissions.InternalSurface)
    # refuses it on EVERY internal endpoint; it reaches only /api/portal/*
    # (own-partner data) + the auth endpoints. It is a member of NO role
    # gate anywhere - adding it to one would be a propagation-map change.
    PARTNER = 'PARTNER', 'Partner'
    # HIER-1: a person in a partner's own team (sub-broker, member, POSP).
    # A PORTAL-side role like PARTNER: linked to its Partner AND to one
    # HierarchyMember, it reaches only /api/member/*.
    MEMBER = 'MEMBER', 'Team member'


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
    # A3b (finance 2.10, approved 2026-07-13): the TDS basis is a PURE
    # ENTITY test - 2% for organisations (with or without GST), 1% for
    # individuals. GST registration decides whether GST is re-added on
    # the payout (engine G1), NEVER the TDS basis.
    ORGANISATION = 'ORGANISATION', 'Organisation'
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


class StatementTrackerState(models.TextChoices):
    # STMT-TRACKER-1: one insurer's statement standing for one month, as the
    # Reconciliation tracker shows it. Derived on read, never stored - so no
    # column and no migration. Exactly two statuses reach the user (Uploaded,
    # Pending); NONE and UNKNOWN say why there is no status. "No statement
    # recorded" is a line under PENDING, not a state of its own (the spec's
    # rule). Downstream: statement_tracker.py, the tracker screen
    # (frontend/src/screens/reconcile/trackerLogic.ts) - docs/PROPAGATION_MAP.md.
    UPLOADED = 'UPLOADED', 'Uploaded (a statement for the month was read)'
    PENDING = 'PENDING', 'Pending (policies that month, no statement in)'
    NONE = 'NONE', 'No business (no policy, no statement)'
    UNKNOWN = 'UNKNOWN', 'Not known yet (policy file not consolidated)'


class StatementRowResult(models.TextChoices):
    # STMT-ROWS-VIEW-1: what became of one statement row, in the six words
    # the Reconciliation drawer shows. Derived on read from the stored
    # InsurerMisRowStatus (ERROR splits by recon.NO_POLICY_REASON), never
    # stored - no column, no migration. Downstream: statement_rows.py, the
    # drawer (frontend/src/screens/reconcile/uploadsLogic.ts) -
    # docs/PROPAGATION_MAP.md.
    UNREAD = 'UNREAD', 'Could not be read'
    CONFLICTING = 'CONFLICTING', 'Conflicting'
    REPEATED = 'REPEATED', 'Repeated'
    NO_RECORD = 'NO_RECORD', 'No record matched'
    TOTAL_LINE = 'TOTAL_LINE', 'Total or note line'
    MATCHED = 'MATCHED', 'Matched'


class HoldState(models.TextChoices):
    # Payout-hold lifecycle (GAP-S3c). A blank value = never held (matched).
    # Exactly one OPEN item exists per record (the current hold): re-reconciling
    # supersedes the record's prior OPEN item, so a stale item can neither be
    # released nor re-carried.
    OPEN = 'OPEN', 'On hold (carries to the next cycle)'
    RELEASED = 'RELEASED', 'Released by a reviewer'
    SUPERSEDED = 'SUPERSEDED', 'Superseded by a later reconciliation'


class ReconConfigKey(models.TextChoices):
    # DR-1: reconciliation-layer operational thresholds - versioned + audited
    # DATA (CONFIG, NOT CODE), read by recon.py via the recon_config resolver.
    # DELIBERATELY DISTINCT from the engine's ConfigKey: these never touch the
    # money path (seam (a)) - they tune MATCH tolerance + the hold-aging SLA -
    # so they are kept out of the ConfigKey vocabulary and never surface on the
    # Calc Config screen or the engine resolver. Single source: recon_config +
    # admin import these; nothing redeclares them.
    PREMIUM_TOLERANCE = ('PREMIUM_TOLERANCE',
                         'Premium-match tolerance (absolute rupees; 0 = exact)')
    HOLD_SLA_DAYS = ('HOLD_SLA_DAYS',
                     'Hold-aging SLA in days before a first escalation')


class CommitmentSlab(models.TextChoices):
    # VOLUME-GRIDS-1: the four columns of a commitment slab grid ("Partner
    # Slab Grid" sheet: No / Rs 2L / Rs 5L / Rs 10L Net Premium Commitment).
    # The SINGLE SOURCE of the slab tokens: the grid cells key on them
    # (dimension `commitment_slab`), volume_slabs earns them, the resolver
    # reads them. The rupee thresholds are NOT here - they are VolumeConfig
    # data. Ordered lowest to highest; volume_slabs relies on the order.
    NONE = 'SLAB_NONE', 'No commitment'
    L2 = 'SLAB_2L', 'Rs 2 lakh'
    L5 = 'SLAB_5L', 'Rs 5 lakh'
    L10 = 'SLAB_10L', 'Rs 10 lakh'


class VolumeConfigKey(models.TextChoices):
    # VOLUME-GRIDS-1: what earns a commitment slab and the qualifying
    # conditions that travel with the slab grids - versioned + audited DATA
    # (CONFIG, NOT CODE), read by volume_slabs only. Kept OUT of the engine
    # ConfigKey vocabulary: none of these is a rate. NO CODE DEFAULT on
    # purpose: an unset key means the slab cannot be worked out, and a
    # policy that needs it HOLDS (NO SILENT WRONG PAYOUT).
    SLAB_2L_MIN = ('SLAB_2L_MIN',
                   'Fresh net premium with one insurer in the month that '
                   'earns the Rs 2 lakh slab (rupees)')
    SLAB_5L_MIN = ('SLAB_5L_MIN',
                   'Fresh net premium with one insurer in the month that '
                   'earns the Rs 5 lakh slab (rupees)')
    SLAB_10L_MIN = ('SLAB_10L_MIN',
                    'Fresh net premium with one insurer in the month that '
                    'earns the Rs 10 lakh slab (rupees)')
    HEALTH_SHARE_MIN_PCT = ('HEALTH_SHARE_MIN_PCT',
                            'Health as a share of the partner\'s book, '
                            'at least (percent)')
    MOTOR_SHARE_MIN_PCT = ('MOTOR_SHARE_MIN_PCT',
                           'Motor as a share of the partner\'s book, '
                           'at least (percent)')
    POCKET_SHARE_MIN_PCT = ('POCKET_SHARE_MIN_PCT',
                            'Pocket as a share of the partner\'s book, at '
                            'least (percent; 0 = Pocket is left out of the '
                            'checks)')
    FRESH_MIX_MIN_PCT = ('FRESH_MIX_MIN_PCT',
                         'Health fresh premium as a share of fresh + '
                         'portability + renewal, at least (percent)')


class IndianState(models.TextChoices):
    # GST state codes (the statutory list) - the SINGLE SOURCE for a place of
    # supply. Codes, not names, because a name arrives spelt a dozen ways in
    # partner sheets; the code is unambiguous and is what a GSTIN's first two
    # digits carry. Consumed by Partner.state_code + DocumentConfig
    # HOME_STATE_CODE + invoices.place_of_supply; nothing redeclares it.
    # A partner whose state is NOT on record is blank -> UNKNOWN place of
    # supply -> the CGST/SGST-vs-IGST split is WITHHELD, never assumed.
    JK = '01', 'Jammu and Kashmir'
    HP = '02', 'Himachal Pradesh'
    PB = '03', 'Punjab'
    CH = '04', 'Chandigarh'
    UK = '05', 'Uttarakhand'
    HR = '06', 'Haryana'
    DL = '07', 'Delhi'
    RJ = '08', 'Rajasthan'
    UP = '09', 'Uttar Pradesh'
    BR = '10', 'Bihar'
    SK = '11', 'Sikkim'
    AR = '12', 'Arunachal Pradesh'
    NL = '13', 'Nagaland'
    MN = '14', 'Manipur'
    MZ = '15', 'Mizoram'
    TR = '16', 'Tripura'
    ML = '17', 'Meghalaya'
    AS = '18', 'Assam'
    WB = '19', 'West Bengal'
    JH = '20', 'Jharkhand'
    OR = '21', 'Odisha'
    CG = '22', 'Chhattisgarh'
    MP = '23', 'Madhya Pradesh'
    GJ = '24', 'Gujarat'
    DNHDD = '26', 'Dadra and Nagar Haveli and Daman and Diu'
    MH = '27', 'Maharashtra'
    KA = '29', 'Karnataka'
    GA = '30', 'Goa'
    LD = '31', 'Lakshadweep'
    KL = '32', 'Kerala'
    TN = '33', 'Tamil Nadu'
    PY = '34', 'Puducherry'
    AN = '35', 'Andaman and Nicobar Islands'
    TG = '36', 'Telangana'
    AP = '37', 'Andhra Pradesh'
    LA = '38', 'Ladakh'
    OT = '97', 'Other territory'


# Inbound state NAME -> statutory GST code (IndianState value). BUILT from the
# IndianState labels (single source - never a redeclared name list). Inbound
# partner data (the vendor API, partner sheets) sends a state NAME spelt
# loosely (case / whitespace); this normalises both sides and matches. A name
# NOT on the statutory list resolves to '' -> the caller leaves state_code
# UNSET, never a guessed code: a wrong state silently flips a payout advice's
# CGST/SGST-vs-IGST split (NO SILENT WRONG PAYOUT extends to place of supply).
def _norm_state_name(name):
    return ' '.join(str(name).upper().split()) if name else ''


_STATE_CODE_BY_NAME = {
    _norm_state_name(label): value for value, label in IndianState.choices
}


def state_code_for_name(name):
    """Map a loosely-spelt Indian state NAME to its statutory GST code
    (an IndianState value), or '' when the name is not on the statutory list.
    Case- and whitespace-insensitive; an unrecognised name is HELD ('' ->
    state_code stays unset), never guessed into a code."""
    return _STATE_CODE_BY_NAME.get(_norm_state_name(name), '')


def state_code_for_gstin(gstin):
    """The statutory GST state code ENCODED in a GSTIN's first two digits
    (the registration-state prefix), or '' when the prefix is not a statutory
    IndianState code. A deterministic DECODE of the statutory encoding, never
    an inference; on an out-of-range prefix the caller leaves state_code
    unset and NOTES the row, never guesses (s63 partner-load S-1: the
    sub-broker sheet has no State column, so a GST-registered partner's
    state rides its GSTIN)."""
    prefix = str(gstin or '').strip()[:2]
    if prefix in IndianState.values:
        return prefix
    return ''


class DocumentConfigKey(models.TextChoices):
    # Outbound-DOCUMENT presentation config - versioned + audited TEXT DATA
    # (CONFIG, NOT CODE), read by document_config.py for the partner-facing
    # payout advice / MIS. DELIBERATELY DISTINCT from the engine ConfigKey
    # (seam (a)) AND from ReconConfigKey: these values never enter the money
    # path - they decide what a document PRINTS, never what it pays. Kept out
    # of the Calc Config screen for the same reason.
    # Every key is UNSET by default: an unset value renders a LOUD
    # "not on record" on the document, never an invented number or a guessed
    # tax split (finance inputs owed 2026-07-22).
    HOME_STATE_CODE = ('HOME_STATE_CODE',
                       "The paying entity's own GST state code (IndianState "
                       'value) - the place-of-supply comparison point')
    HSN_SAC_CODE = ('HSN_SAC_CODE',
                    'HSN / SAC code printed for the referral-fee line')
    PAYMENT_TERMS = ('PAYMENT_TERMS',
                     'Payment terms printed on the payout advice')
    # PAY-4 / D-14 (Pooja, 2026-08-12): the LEGAL entity whose name every
    # partner-facing document carries. It was hardcoded 'BeyondSure' in three
    # places while the GST certificate says SHRIGODA INSURANCE BROKERS
    # LIMITED, so 72 partners were about to receive documents in a name that
    # is not the payer's. Config like every other document field - a wrong
    # entity name is a legal defect, not a typo, and must be changeable
    # without a release and auditable when it changes.
    ENTITY_NAME = ('ENTITY_NAME',
                   'Legal name of the entity raising the payout - printed on '
                   'every partner-facing document')
    # PARTNER-DOC-FMT-1 (finance, 2026-10-08: "Our registered/address
    # details", GST details and PAN on the partner document). Unset renders
    # "not on record" on the advice, like every key above.
    ENTITY_ADDRESS = ('ENTITY_ADDRESS',
                      "The paying entity's registered address, printed on "
                      'the payout advice')
    ENTITY_GSTIN = ('ENTITY_GSTIN',
                    "The paying entity's own GSTIN, printed on the payout "
                    'advice')
    ENTITY_PAN = ('ENTITY_PAN',
                  "The paying entity's own PAN, printed on the payout advice")


class ApprovalDecision(models.TextChoices):
    APPROVE = 'APPROVE', 'Approve'
    REJECT = 'REJECT', 'Reject'
    SEND_BACK = 'SEND_BACK', 'Send back'
    EDIT = 'EDIT', 'Edit'


class PayoutBatchStatus(models.TextChoices):
    # Lifecycle (Stage C of the process flow). GENERATED = the batch's
    # documents (partner MIS + tax invoice) are built from its member records;
    # STAGED = queued for send but NOT dispatched (seam (b): no send path
    # exists, mirrors Notifications' STAGED). SENT/PAID are declared for the
    # future gated-sends sprint and are NEVER reached by current code.
    DRAFT = 'DRAFT', 'Draft'
    GENERATED = 'GENERATED', 'Generated'
    STAGED = 'STAGED', 'Staged'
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
    # PARTNER-PORTAL-1: the Partner a PORTAL account belongs to. Set exactly
    # for Role.PARTNER logins (the portal refuses an unlinked one), NULL for
    # staff - and the belt runs the OTHER way too: core.permissions refuses
    # ANY linked account on internal surfaces whatever its role, so a
    # mis-set role can never hand an outside login the internal workspace.
    partner = models.ForeignKey(
        'Partner', on_delete=models.PROTECT, null=True, blank=True,
        related_name='portal_users',
        help_text='PARTNER-PORTAL-1: the Partner this PORTAL login belongs '
                  'to. Required for the PARTNER role; NULL for staff.')
    member = models.ForeignKey(
        'HierarchyMember', on_delete=models.PROTECT, null=True, blank=True,
        related_name='logins',
        help_text='HIER-1: the team member this MEMBER login belongs to. '
                  'Required for the MEMBER role; NULL for everyone else.')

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
    partner_code = models.CharField(
        max_length=50, null=True, blank=True, unique=True,
        help_text='Canonical partner CODE - the stable backend business '
                  'key (user directive 2026-07-14: prefer code over '
                  'id/name for backend joins; the UI shows the name). '
                  'Arrives in the partner-data Excels; NULL until then. '
                  'null=True (not empty string) so unique binds only on '
                  'ASSIGNED codes - many partners sit unassigned. No '
                  'engine/rating read yet - identity/joins only.')
    normalized_key = models.CharField(
        max_length=200, unique=True, blank=True, default='',
        help_text='normalize_name(name); the trivial-noise (case/whitespace) '
                  'match key for M1 resolution. Semantic variants map via '
                  'PartnerAlias. Computed on save (default is a migration '
                  'placeholder only - never persists past the first save).')
    partner_type = models.CharField(
        max_length=20, choices=PartnerType.choices)
    partner_slab = models.ForeignKey(
        'PartnerSlab', on_delete=models.PROTECT, null=True, blank=True,
        related_name='partners',
        help_text='D2 dimensional-grid slab (data, N slabs - design '
                  '2.1). Read by the NEW resolver only; NULL = not '
                  'yet assigned (the resolver HOLDs). S-6 groundwork: '
                  'when a partner has ANY active PartnerSlabAssignment '
                  'rows those are AUTHORITATIVE (effective-dated) and '
                  'this FK is ignored - see partner_slabs.slab_for. '
                  'partner_type stays the legacy engine/grid key until '
                  'the bless-sprint enum flip (OQ-10 pinned s24; the '
                  'flip itself is bless-sprint, full-chain).')
    gst_registered = models.BooleanField(
        help_text='GST registration status - decides whether GST is '
                  're-added on the payout (engine G1). It does NOT decide '
                  'the TDS basis (finance 2.10, approved 2026-07-13: TDS '
                  'is a pure entity test - see TdsBasis).')
    tds_basis = models.CharField(max_length=20, choices=TdsBasis.choices)
    state_code = models.CharField(
        max_length=2, blank=True, default='', choices=IndianState.choices,
        help_text='Registered GST state (place of supply) as an IndianState '
                  'code. Decides the intra-state CGST+SGST vs inter-state '
                  'IGST split on the partner payout advice - it does NOT '
                  'change the GST AMOUNT or the net payable (the same '
                  'amount either way), only how that amount is presented. Blank = NOT ON '
                  'RECORD: the split is WITHHELD and flagged on the '
                  'document, never assumed intra-state (finance sent a '
                  'partner-state list 2026-07-22; not yet received).')
    gstin = models.CharField(
        max_length=15, blank=True, default='',
        help_text="The partner's GSTIN, printed on the payout advice when "
                  'held. Blank = not on record (the document says so). Not '
                  'read by the engine or by any rating path.')
    # PARTNER-DOC-FMT-1 (finance, 2026-10-08: the partner document carries
    # "GST details, PAN, Partner's registered/address details"). Presentation
    # only, like the GSTIN: printed, never read by the engine or any rating
    # path. Blank = not on record, and the document says so.
    pan = models.CharField(
        max_length=10, blank=True, default='',
        help_text="The partner's PAN (five letters, four digits, one "
                  'letter), printed on the payout advice. Blank = not on '
                  'record.')
    registered_address = models.CharField(
        max_length=500, blank=True, default='',
        help_text="The partner's registered address, on one line, printed "
                  'on the payout advice. Blank = not on record.')
    rm = models.CharField(
        max_length=200, blank=True, help_text='Relationship manager.')
    emails = models.JSONField(
        default=list, blank=True,
        help_text='List of notification recipient email addresses.')
    renewal_hold_flag = models.BooleanField(
        default=False,
        help_text='Renewal-only partner: the partial-release hold rule '
                  'applies (percentages are engine config, not code).')
    is_payable = models.BooleanField(
        default=True,
        help_text='THE PAYABILITY SWITCH (s91). False = this master row '
                  'exists and its policies are ingested and reportable, but '
                  'NO commission is ever computed for it: calc_runs.classify '
                  'skips every one of its policies with a counted reason, and '
                  'invoices.generate_batch refuses LOUDLY. Built for the '
                  'in-house case - BeyondSure books its own direct business '
                  'in the closure file and pays itself no referral (Pooja '
                  '2026-08-11, mail items 14/15) - but the field states a '
                  'GENERAL fact ("do not pay this partner"), not a reason. '
                  'core.inhouse_entities guards CREATES; this guards a row '
                  'that already exists, which that module deliberately '
                  'cannot do. Deleting such a partner is NOT the answer: its '
                  'policies are real source data that must keep reporting. '
                  'REVERSIBLE by design - flipping it back restores normal '
                  'payment, and every flip is audited both ways '
                  '(partners.set_payable / partner_payable_changed).')
    non_payable_reason = models.CharField(
        max_length=300, blank=True, default='',
        help_text='WHY this partner is not payable, required whenever '
                  'is_payable is False (enforced by the '
                  'partner_non_payable_has_reason CheckConstraint). A '
                  'partner that silently stops earning with no stated cause '
                  'is indistinguishable from a bug - the refusal messages '
                  'and the skip reasons quote this verbatim. Blank is only '
                  'legal while is_payable is True.')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            # A partner can only be switched off WITH a stated reason. The
            # service refuses it at entry too; this is the DB backstop, so a
            # direct write (admin, shell, a future importer) cannot create an
            # unexplained non-payable partner.
            models.CheckConstraint(
                condition=(models.Q(is_payable=True)
                           | ~models.Q(non_payable_reason='')),
                name='partner_non_payable_has_reason'),
        ]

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
    # de-duplication identity is dedup_key (insurer + policy_no + issue_date
    # + customer_name; the 4th part is the DR-4 2026-07-15 domain-review
    # amendment - numbers also collide across CUSTOMERS), unique below;
    # policy_no alone is just an indexed lookup field.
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
        max_length=600, blank=True, default='', db_index=True,
        help_text='Business-identity key (insurer + policy_no + issue_date '
                  '+ customer_name; DR-4), computed on save. Unique: it '
                  'de-duplicates re-uploads while permitting renewals (same '
                  'number, new period) and same-number policies of DIFFERENT '
                  'customers. GAP-S2a. (default is a migration placeholder - '
                  'recomputed on save. Max real length 513; 600 for slack.)')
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
    vehicle_type = models.CharField(
        max_length=100, blank=True, default='',
        help_text='Motor: trivially-normalised (case/whitespace only) '
                  'Vehicle Type token from the source (Master Payout '
                  'col N; GAP-S2g, finance 1.3 approved 2026-07-13). '
                  'Blank = unknown -> motor grid/basis resolution HOLDs, '
                  'never guessed. The mapping to grid vocabulary / '
                  'MotorVehicleType is versioned DATA, not code.')
    ppt = models.PositiveIntegerField(
        null=True, blank=True,
        help_text='Life: Premium Paying Term in whole YEARS (Master '
                  'Payout col R; GAP-S2g). Binning lives in the versioned '
                  'BandScheme, not here: PPT 0 is its own band and PPT 1-4 '
                  'take the PPT 5 slab (Pooja 2026-08-05, July-confirmed '
                  '2026-08-07; LIFE-PPT-1). NULL = unknown/not applicable -> Life '
                  'resolution HOLDs; a non-integral source value stays '
                  'NULL (surfaced), never rounded into a band.')
    # U-1(i): A1 OUTPUT-CONTRACT columns (s21 finance reply: "we have
    # to show all fields" - the client's Master Payout format, headers
    # verified first-hand 2026-07-14). Capture-when-present provenance
    # for the M6/M7 exports; blank/NULL = not supplied by the source ->
    # exported blank, never fabricated. None of these is read by the
    # engine or the D2 resolver.
    customer_name = models.CharField(
        max_length=200, blank=True, default='',
        help_text='A1 col C. PII (OQ-9): the production capture/'
                  'retention rule is a client question to settle '
                  'BEFORE real data lands; dev/synthetic capture '
                  'only until then.')
    login_date = models.DateField(
        null=True, blank=True,
        help_text='A1 col D: the date the business was logged.')
    ncb = models.CharField(
        max_length=50, blank=True, default='',
        help_text='A1 col P: No Claim Bonus as supplied (verbatim '
                  'token - an output-contract column, not a '
                  'computation input).')
    pt = models.PositiveIntegerField(
        null=True, blank=True,
        help_text='A1 col Q: Policy Term in whole years; a '
                  'non-integral source value stays NULL (surfaced '
                  'via the staged raw), never rounded. '
                  'Output-contract only (PPT, not PT, keys the '
                  'Life grid).')
    lead_status = models.CharField(
        max_length=100, blank=True, default='',
        help_text='A1 col Y: lead/business status as supplied.')
    remark = models.CharField(
        max_length=500, blank=True, default='',
        help_text='A1 col AA ("Rational if changes in the policy/ '
                  'remark") as supplied.')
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
            # De-duplication identity (GAP-S2a + DR-4). Exactly one Policy
            # per (insurer, policy_no, issue_date, customer_name). The M1
            # consolidation service never attempts a colliding insert (it
            # routes duplicates to a surfaced DUPLICATE row); this
            # constraint is the DB backstop against a race / bug silently
            # creating a twin.
            models.UniqueConstraint(
                fields=['dedup_key'], name='uniq_policy_dedup_key'),
        ]

    def save(self, *args, **kwargs):
        # Identity is derived, never hand-set: recompute on every save so it
        # can never drift from the fields it summarises.
        self.dedup_key = normalize.policy_dedup_key(
            self.insurer, self.policy_no, self.issue_date,
            self.customer_name)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.policy_no


# ---------------------------------------------------------------------------
# Commission records (M3 output) - structure only in Sprint 0
# ---------------------------------------------------------------------------

# MOVED HERE s107 follow-on 54 (AUD-2ND-012), body unchanged: it
# used to sit with the other D2 sets further down, which was fine
# while only CODE referenced it. CommissionRecord.hold_category now
# uses it as a model field's choices, and a class body evaluates at
# import - so the set has to be declared before the model, like
# every other TextChoices in this file.
class ResolveHoldCategory(models.TextChoices):
    # The resolver HOLD taxonomy (design section 5) - the spine of NO
    # SILENT WRONG PAYOUT. Every resolver HOLD carries exactly one of
    # these plus a specific human reason. RULE_GATE is one member beyond
    # the doc's section-5 list: a DELIBERATELY FIRING FORCE_HOLD gate
    # (design section 4 item 1), distinct from OVERRIDE_INPUT (a gate
    # whose decisive input is missing so it cannot be DECIDED).
    VERSION = 'VERSION', 'No resolvable grid version for the date'
    # AUD-2ND-004 sub-defect (b), s107 follow-on 54: a STEP-0 slab miss used
    # to be reported as VERSION, which reads as "the grid book has no
    # version for this month" and sends the reader to the grid loader. It is
    # a different problem with a different owner and a different fix: the
    # PARTNER has no slab assignment, so there is no book to look in yet.
    # VERSION's own label loses "/ slab" for the same reason.
    SLAB = 'SLAB', 'No partner slab assignment for the date'
    DIMENSION = 'DIMENSION', 'Required exact dimension underivable'
    MEMBERSHIP = 'MEMBERSHIP', 'No / ambiguous membership entry'
    BAND = 'BAND', 'Band underivable / no interval / ambiguous'
    MATCH = 'MATCH', 'Ambiguous/no selection (cells, rules, guard)'
    OVERRIDE_INPUT = 'OVERRIDE_INPUT', 'Rule decisive input missing'
    RULE_GATE = 'RULE_GATE', 'A FORCE_HOLD rule fired'
    MODIFIER = 'MODIFIER', 'Modifier underivable / rate underflow'
    BASIS = 'BASIS', 'OD basis without a usable od_amount'
    CONFIG = 'CONFIG', 'GST / TDS config missing'
    GUARD = 'GUARD', 'Negative / corrupt resolved value'
    BASE = 'BASE', 'Net premium missing or negative'
    # s106: the LABEL cited OQ-14, a CLOSED question, so this choice
    # carried the same client-blocked framing as the two hold texts -
    # and a TextChoices label propagates to every serializer, screen
    # and report (docs/PROPAGATION_MAP.md). The stored VALUE is
    # unchanged; only what a human reads is.
    # RETIRED s107 follow-on 56 (PLATFORM-MEMBER-1), NOT removed. Its
    # producing site was the resolver's motor refusal, deleted with
    # the motor release (52337ef, 2026-09-02) - so nothing can emit
    # it any more. It stays because the member is what makes a
    # HISTORICAL row carrying this value readable rather than blank,
    # and because removing a member of a single-source choice set
    # costs a choices migration plus every surface in
    # docs/PROPAGATION_MAP.md that derives labels from it - to
    # delete something that costs nothing. Measured 2026-09-07: 0
    # records store it on local. tests_hold_category pins that it has
    # NO producing site, so re-introducing one is a deliberate act
    # that fails the suite first rather than quietly reviving a
    # refusal the motor release removed.
    PLATFORM = 'PLATFORM', ('Product not activated yet - ours, not the client (RETIRED: motor released 2026-08-31)')


class CommissionRecord(models.Model):
    """Per-policy calculation result. Values are snapshots for
    explainability: rate_used + tds_pct + rate_grid record exactly which
    config produced the figures. The ENGINE that fills this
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
    rate_cell = models.ForeignKey(
        'RateGridCell', on_delete=models.PROTECT, null=True, blank=True,
        related_name='commission_records',
        help_text='D2 dimensional-grid cell the rate came from '
                  '(provenance for NEW-resolver calcs; the legacy '
                  'rate_grid FK stays for historical rows - design '
                  '2.8). NULL until the resolver is wired into the '
                  'engine (a later finance-gated sprint, seam (a)).')
    applied_rules = models.JSONField(
        null=True, blank=True,
        help_text='D2 provenance snapshot: which RateGridVersion / '
                  'cell / RateRule / MembershipTable / BandScheme '
                  'versions fired (design 2.8). NULL for legacy '
                  'engine-path rows.')
    rate_used = models.DecimalField(
        max_digits=9, decimal_places=4, null=True, blank=True,
        help_text='Exact rate applied, PERCENT units - explainability '
                  'snapshot. NULL until computed / for HOLD records. The '
                  'partner tier is baked into this per-partner-type grid rate '
                  '(no separate tier snapshot - see the session-20 re-bless).')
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
                  'motor basis, ...) - surfaced, never silently defaulted. '
                  'The CATEGORY is hold_category, not a prefix on this text.')
    hold_category = models.CharField(
        max_length=20, choices=ResolveHoldCategory.choices,
        blank=True,
        help_text='AUD-2ND-004 / AUD-2ND-012: WHICH KIND of hold this is, '
                  'as structured data. The resolver has always produced '
                  'exactly one ResolveHoldCategory per hold; the engine used '
                  'to flatten it into hold_reason as a "[VERSION] ..." '
                  'prefix and truncate the result at 500, so nothing could '
                  'read it back and a long reason lost its tail rather than '
                  'its label. Blank = not a resolver hold (a run-site guard '
                  'or a gate upstream of the resolver), never "unknown".')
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

class MisColumnMapping(models.Model):
    """U-4(iii): a named, per-insurer column mapping for insurer-MIS
    imports - the standing OQ-4 mitigation. Insurer MIS formats are NOT
    locked, so how a given insurer's headers map to the canonical MIS
    columns (recon.MIS_COLUMNS: policy_no / insurer / premium /
    incoming_commission) must be operator-editable DATA, never code. A
    mapping row also pins the sheet + header row so an operator picks ONE
    thing at import time. Writes are audited (AuditLog rows with
    before/after - the version history); resolution semantics: when an
    import names a mapping, ONLY its labels match (exact, normalised) -
    the built-in generic header aliases apply only when no mapping is
    chosen."""
    name = models.CharField(max_length=200, unique=True)
    insurer = models.ForeignKey(
        'Insurer', on_delete=models.PROTECT, null=True, blank=True,
        related_name='mis_mappings',
        help_text='The insurer whose MIS layout this maps; NULL = a '
                  'generic/shared layout.')
    column_map = models.JSONField(
        help_text='Canonical MIS column -> source header label. Canonical '
                  'keys = recon.MIS_COLUMNS (the single source - never '
                  'enumerate them here). An unmapped canonical column is '
                  'absent; staging validation decides whether it was '
                  'required.')
    sheet_name = models.CharField(
        max_length=200, blank=True,
        help_text='Worksheet to read; blank = the first sheet.')
    header_row_index = models.IntegerField(
        default=0,
        help_text='0-based row holding the column headers.')
    # s109 follow-on 5 (Raheja QBE): some insurers print only the CORE of
    # the number the client's book carries - Raheja's 'POLICY NUMBER'
    # H0029558 is the book's 010H002955800000 with '010' before and '00000'
    # after. A DECLARED per-insurer wrap rebuilds the book's spelling
    # before the match key is built; blank = no wrap (every other layout).
    # Measured on the real statement, never inferred: a wrong wrap makes
    # NOT_FOUND holds, never a false match with the same core elsewhere.
    policy_no_prefix = models.CharField(
        max_length=20, blank=True, default='',
        help_text='Prepended to every statement policy number before '
                  'matching (blank = none). Raheja QBE: 010.')
    policy_no_suffix = models.CharField(
        max_length=20, blank=True, default='',
        help_text='Appended to every statement policy number before '
                  'matching (blank = none). Raheja QBE: 00000.')
    # RECON-MATCH-1 (s109 follow-on 10): some insurers print the same policy
    # under a different spelling than the book - Tata AIG drops the book's
    # 2/4-digit endorsement suffix ('6206496433' vs '6206496433 00 00'),
    # ICICI Lombard's health file wraps it ('4225/1000815738/00/0000' vs
    # '100081573800'), HDFC ERGO's file drops the spaces. A DECLARED rule per
    # insurer: with either pattern set, both sides key on the letters-and-
    # digits form of the number, and a number that FULLY matches its side's
    # pattern keys on the pattern's one captured group. Measured on the real
    # statements; a number that fits no pattern keys on its whole form, and
    # two book policies sharing a core are AMBIGUOUS (held), never merged.
    policy_no_book_pattern = models.CharField(
        max_length=100, blank=True, default='',
        help_text='Regex with ONE group, fully matched against the book '
                  "policy number's letters and digits; the group is the "
                  'match core (blank = the whole form). Tata AIG: '
                  '([0-9]{10})(?:[0-9]{2}|[0-9]{4}).')
    policy_no_statement_pattern = models.CharField(
        max_length=100, blank=True, default='',
        help_text='Regex with ONE group, fully matched against the '
                  "statement policy number's letters and digits (after any "
                  'prefix/suffix wrap). Tata AIG: ([0-9]{10}).')
    # RECON-POSTINGS-1 (D-76, Pooja 2026-10-05 "Consider it received"): some
    # insurers pay ONE policy's commission in several postings - Tata AIG's
    # July statement carries a weekly line and a monthly line per motor
    # policy, each under its own SAP posting number. A DECLARED column: when
    # a policy's statement rows carry the SAME premium and DISTINCT values
    # in this column they are separate postings and their commission is
    # SUMMED; anything else (no column, a blank or repeated value, differing
    # premiums) stays the ambiguous HOLD it always was.
    posting_ref_column = models.CharField(
        max_length=120, blank=True, default='',
        help_text='Statement header whose value tells separate postings of '
                  'one policy apart (blank = none; rows with differing '
                  'amounts then HOLD as ambiguous). Tata AIG: '
                  'sap_doc_posting_no.')
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name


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
    # DR-1 (RECON-SLA) day-granularity aging anchors (first_held_cycle is
    # month-granularity - too coarse for a 7-day SLA). Both carry forward
    # unchanged across cycles/runs, exactly like first_held_cycle.
    first_held_at = models.DateTimeField(
        null=True, blank=True,
        help_text='Timestamp this record FIRST went on payout hold - carried '
                  'forward unchanged; the anchor the hold-aging SLA escalation '
                  'ages from.')
    sla_escalated_at = models.DateTimeField(
        null=True, blank=True,
        help_text='When a RECON_HOLD_AGED escalation was first STAGED for this '
                  'hold - guards the sweep against re-escalating the same hold '
                  '(first-escalation semantics). Fresh when the hold reopens.')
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


class ReconConfig(models.Model):
    """DR-1: a versioned, audited reconciliation-layer threshold. Mirrors
    CalcConfig's effective-dated, append-only shape but for RECON operational
    knobs (premium-match tolerance, hold-aging SLA), NOT the money path - so
    recon.py reads CONFIG rather than a hardcoded constant (CONFIG-NOT-CODE)
    while staying entirely OUT of the engine ConfigKey vocabulary. When no
    active row exists the recon_config resolver falls back to a safe code
    default (tolerance 0 = today's exact match; SLA 7 days), so behaviour is
    defined + byte-identical until finance sets a value (gating input D-4).
    """
    key = models.CharField(max_length=40, choices=ReconConfigKey.choices)
    value = models.DecimalField(max_digits=14, decimal_places=4)
    effective_month = models.DateField(
        help_text='First day of the month this value takes effect.')
    is_archived = models.BooleanField(default=False)
    note = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['key', '-effective_month', '-id']

    def __str__(self):
        return '%s=%s @%s' % (self.key, self.value, self.effective_month)


class DocumentConfig(models.Model):
    """A versioned, audited OUTBOUND-DOCUMENT presentation value (home state /
    HSN-SAC / payment terms). Mirrors CalcConfig + ReconConfig's effective-dated,
    append-only shape, but the value is TEXT (a state code, an HSN/SAC, a terms
    line) rather than a Decimal - and it is read only by the document builders,
    never by the engine (seam (a)) and never by recon.

    No safe code default exists on purpose: unlike a recon tolerance, there is
    no defensible fallback for "which state are we in" or "what HSN applies".
    Unset resolves to None and the document prints a LOUD "not on record"
    marker - the document-layer form of NO SILENT WRONG PAYOUT.
    """
    key = models.CharField(max_length=40, choices=DocumentConfigKey.choices)
    value = models.CharField(max_length=200)
    effective_month = models.DateField(
        help_text='First day of the month this value takes effect.')
    is_archived = models.BooleanField(default=False)
    note = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['key', '-effective_month', '-id']

    def __str__(self):
        return '%s=%s @%s' % (self.key, self.value, self.effective_month)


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
    run_no = models.PositiveIntegerField(
        default=1,
        help_text='GAP-S5b supplementary-run sequence within a (month, '
                  'partner): the first batch is run 1; a mid-cycle release / '
                  'correction run for the SAME partner-month is run 2, 3, ... '
                  'The uniqueness key is (month, partner, run_no) - one batch '
                  'per run, many runs allowed. default=1 keeps a single-run '
                  'install backward-compatible and the migration populate-safe.')
    status = models.CharField(
        max_length=20, choices=PayoutBatchStatus.choices,
        default=PayoutBatchStatus.DRAFT)
    mis_file_ref = models.CharField(
        max_length=500, blank=True,
        help_text='Document-store reference of the generated partner MIS.')
    # GAP-S5a R2 (D-61): the OPEN recoveries generate_batch netted into this
    # batch, summed in Python from the Recovery rows it APPLIED (each one
    # names this batch as applied_batch). The four member totals above stay
    # what the members are worth (net is the anchor the advice reconciles
    # to); what the partner is actually PAID is amount_payable = net minus
    # this. 0.00 is a real figure here (nothing applied), not a fake - a
    # batch always knows how much it recovered, unlike a NULL member total.
    total_recovered = models.DecimalField(
        max_digits=16, decimal_places=2, default=Decimal('0.00'),
        help_text='Sum of the recoveries APPLIED in this batch (GAP-S5a '
                  'R2). amount_payable = total_net_payable - this.')
    # ADJ-1 build note 4 (D-39): the net of the RELEASED partner adjustments
    # generate_batch printed on this batch as their own lines. Their gross /
    # GST / TDS / net are INSIDE the four totals above (an adjustment is
    # additional referral fee - finance's own sheet foots it with the policy
    # rows), so this is the 'of which' figure the ledger and the drawer
    # show, never added again. Summed in Python from the AdjustmentEntry
    # rows that name this batch as payout_batch. 0.00 is a real figure here
    # (nothing printed), not a fake.
    total_adjustments = models.DecimalField(
        max_digits=16, decimal_places=2, default=Decimal('0.00'),
        help_text='Net of the released partner adjustments printed on this '
                  'batch (ADJ-1 build note 4) - INSIDE total_net_payable, '
                  'shown as "of which"; never added to amount_payable.')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    @property
    def amount_payable(self):
        """What the partner is paid on this batch: the net (policy rows and
        released adjustment lines, footed together) less the recoveries
        netted into it. None while the net is uncomputed (DRAFT) - never a
        fake 0."""
        if self.total_net_payable is None:
            return None
        return self.total_net_payable - (self.total_recovered or Decimal('0'))

    class Meta:
        verbose_name_plural = 'payout batches'
        constraints = [
            # GAP-S5b escape hatch: uniqueness is per RUN, so a supplementary /
            # mid-cycle-release batch for the same partner-month is a new run,
            # never blocked. (Replaces the bare unique(month, partner).)
            models.UniqueConstraint(
                fields=['month', 'partner', 'run_no'],
                name='uniq_payoutbatch_month_partner_run'),
            # GAP-S5b: a batch past DRAFT asserts a payable total, so all four
            # totals must be present - a GENERATED/STAGED/SENT/PAID batch can
            # never carry a NULL (fake-0) total. DRAFT is exempt (a batch may
            # exist before its figures are computed). Mirrors the
            # CommissionRecord GAP-S1c money constraint.
            models.CheckConstraint(
                condition=(
                    models.Q(status=PayoutBatchStatus.DRAFT)
                    | (models.Q(total_gross_referral__isnull=False)
                       & models.Q(total_gst__isnull=False)
                       & models.Q(total_tds__isnull=False)
                       & models.Q(total_net_payable__isnull=False))),
                name='payoutbatch_nondraft_totals_present'),
            # GAP-S5a R2: a recovery is never negative, and a batch never
            # recovers more than its members are worth - generate applies
            # only whole recoveries that fit within the net, so amount_payable
            # is >= 0 by construction and this pins it at the store.
            models.CheckConstraint(
                condition=models.Q(total_recovered__gte=0),
                name='payoutbatch_recovered_nonnegative'),
            models.CheckConstraint(
                condition=(models.Q(total_net_payable__isnull=True)
                           | models.Q(total_recovered__lte=models.F(
                               'total_net_payable'))),
                name='payoutbatch_recovered_within_net'),
            # ADJ-1 build note 4: an adjustment ADDS referral fee, never
            # subtracts - a negative total here would be a recovery wearing
            # the wrong name - and it is INSIDE the net, so it can never
            # exceed it. Each entry's gross > 0 pins the line; these pin the
            # sum at the store.
            models.CheckConstraint(
                condition=models.Q(total_adjustments__gte=0),
                name='payoutbatch_adjustments_nonnegative'),
            models.CheckConstraint(
                condition=(models.Q(total_net_payable__isnull=True)
                           | models.Q(total_adjustments__lte=models.F(
                               'total_net_payable'))),
                name='payoutbatch_adjustments_within_net'),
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
# E7 payout-layer hold ledger (docs/SPRINT_E7_5050_PLAN.md, session 66)
# ---------------------------------------------------------------------------

class HoldKind(models.TextChoices):
    # WHY a payout-layer hold exists. Closed set - the derivation writes
    # members, every downstream label imports them (FULL-CHAIN PROPAGATION).
    RENEWAL_5050 = 'RENEWAL_5050', 'Renewal 50/50 hold'


class HoldStatus(models.TextChoices):
    # HELD is what batch generation writes. RELEASED is written by ONE act,
    # core.hold_release.release (REL-1, 2026-10-08): Finance releases the
    # held half once the partner meets the client's 30% test (D-81 / D-83).
    # The constraint below pins the RELEASED evidence shape.
    HELD = 'HELD', 'Held'
    RELEASED = 'RELEASED', 'Released'


class CommissionHold(models.Model):
    """E7: ONE payout-layer withholding fact - money the batch generation
    withheld from an otherwise-payable record (the 50/50 HEALTH renewal
    rule, Pooja 2026-08-05: hold HALF OF THE GROSS referral fee BEFORE
    TDS/GST; GST + TDS are computed on the half actually paid).

    The CommissionRecord's stored money stays the FULL engine figures
    (provenance - the engine's number is the engine's number); this row is
    the explicit "half now, half later" data home GAP-S1b lacked. It is
    DERIVED inside invoices.generate_batch (payout_holds.py), never by the
    engine (seam (a) untouched). held_amount is the held GROSS; the paid
    half's own GST/TDS/net are printed on the frozen batch documents.

    RELEASE (REL-1, 2026-10-08) is a human act - core.hold_release.release,
    Finance or Admin, with a note - and it pays through the route the
    platform already has for money owed outside a policy row: ONE released
    adjustment line per release (AdjustmentKind.HOLD_RELEASE, the held
    gross, GST and TDS derived on it), printed on the partner's next
    payout. A payout pipeline with one batch per partner-month has no
    separate run-2 batch to point at, so the evidence a RELEASED hold must
    carry is that adjustment (`released_adjustment`), the fresh policy that
    justified it and the timestamp; `released_batch` stays for a release
    that names a batch directly. A release with no paying row, no trigger
    or no timestamp is unstorable (mirroring GAP-S1c)."""
    record = models.ForeignKey(
        CommissionRecord, on_delete=models.PROTECT,
        related_name='payout_holds',
        help_text='The payable record part of whose figure is withheld. '
                  'PROTECT: a record with hold evidence is never deleted.')
    kind = models.CharField(
        max_length=20, choices=HoldKind.choices,
        help_text='Why the money is held (closed HoldKind vocabulary).')
    status = models.CharField(
        max_length=20, choices=HoldStatus.choices,
        help_text='No default on purpose: the writer states the status '
                  'explicitly (mirrors CommissionRecord.status).')
    held_amount = models.DecimalField(
        max_digits=14, decimal_places=2,
        help_text='The held GROSS referral (BEFORE TDS/GST - the Q3 '
                  'answer). Always > 0: a zero hold is no hold.')
    hold_pct = models.DecimalField(
        max_digits=5, decimal_places=2,
        help_text='RENEWAL_HOLD_PCT applied, PERCENT units - snapshot of '
                  'the config at generate time (explainability).')
    batch = models.ForeignKey(
        PayoutBatch, on_delete=models.PROTECT, related_name='holds_withheld',
        help_text='The run-1 batch whose generation withheld this money.')
    released_batch = models.ForeignKey(
        PayoutBatch, on_delete=models.PROTECT, null=True, blank=True,
        related_name='holds_released',
        help_text='A batch that paid the held amount directly. NULL for a '
                  'release paid through an adjustment line (REL-1).')
    released_adjustment = models.ForeignKey(
        'AdjustmentEntry', on_delete=models.PROTECT, null=True, blank=True,
        related_name='holds_released',
        help_text='REL-1: the released adjustment line that pays this held '
                  'amount on the partner\'s next payout. PROTECT: the line '
                  'that carries released money cannot vanish under it.')
    released_trigger = models.ForeignKey(
        Policy, on_delete=models.PROTECT, null=True, blank=True,
        related_name='hold_releases_triggered',
        help_text='The qualifying fresh policy that justified the release - '
                  'the evidence, NULL until released.')
    released_at = models.DateTimeField(null=True, blank=True)
    notes = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(kind__in=HoldKind.values),
                name='commissionhold_kind_valid'),
            models.CheckConstraint(
                condition=models.Q(status__in=HoldStatus.values),
                name='commissionhold_status_valid'),
            # A hold IS withheld money: zero/negative is no hold at all -
            # the derivation skips a zero-gross (code-change NIL) record.
            models.CheckConstraint(
                condition=models.Q(held_amount__gt=0),
                name='commissionhold_amount_positive'),
            # The snapshot pct is a real percentage of a positive hold:
            # 0 < pct <= 100 (a >100% hold would pay a negative figure).
            models.CheckConstraint(
                condition=(models.Q(hold_pct__gt=0)
                           & models.Q(hold_pct__lte=100)),
                name='commissionhold_pct_in_range'),
            # Release-evidence biconditional (mirrors GAP-S1c / the ledger
            # amount-present discipline): HELD carries NO release fields;
            # RELEASED carries the trigger, the timestamp and WHAT PAYS IT -
            # a batch or (REL-1) an adjustment line. No third shape is
            # storable.
            models.CheckConstraint(
                condition=(
                    (models.Q(status=HoldStatus.HELD)
                     & models.Q(released_batch__isnull=True)
                     & models.Q(released_adjustment__isnull=True)
                     & models.Q(released_trigger__isnull=True)
                     & models.Q(released_at__isnull=True))
                    | (models.Q(status=HoldStatus.RELEASED)
                       & (models.Q(released_batch__isnull=False)
                          | models.Q(released_adjustment__isnull=False))
                       & models.Q(released_trigger__isnull=False)
                       & models.Q(released_at__isnull=False))),
                name='commissionhold_release_shape'),
            # ONE active hold per record (the brief's model spec): a second
            # withholding of the same record must supersede, never stack.
            models.UniqueConstraint(
                fields=['record'],
                condition=models.Q(status=HoldStatus.HELD),
                name='uniq_active_hold_per_record'),
        ]

    def __str__(self):
        return 'hold %s on record %s [%s]' % (
            self.held_amount, self.record_id, self.status)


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
        # AUD-2ND-007: Django's internal _base_manager was a plain
        # vanilla Manager, so _base_manager.update()/.delete() rewrote
        # and deleted append-only rows (pure ORM, no raw SQL). Naming
        # the guarded manager as the base manager makes the queryset
        # write-overrides fire on that path too. Safe per Django's own
        # base-manager rule: the guarded queryset never FILTERS rows,
        # it only refuses writes.
        base_manager_name = 'objects'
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

class SourceDateFormat(models.TextChoices):
    """AUD-E1-003 / AUD-E1-004: which way round a source file writes
    D/M/Y dates. BLANK means UNDECLARED - not "day-first by default",
    which is the silent global assumption this replaces."""

    DAY_FIRST = 'DAY_FIRST', 'Day first (DD-MM-YYYY)'
    MONTH_FIRST = 'MONTH_FIRST', 'Month first (MM-DD-YYYY)'


class SourceTemplate(models.Model):
    """A named column-mapping for one inbound Excel layout (M1). PROPOSAL
    assumes standardised upload templates and configurable import mappings so
    different formats (a Customer Report export vs a per-product master)
    ingest without code changes: the map is DATA, not a hardcoded parser.
    (The upload-template LOCK that OQ-5 once wanted has no object - the
    platform hands out no fill-in template, the client's own export IS the
    layout (D-55), and the >15-digit numeric-id guard in ingestion is the
    enforceable control; GAP-S2d closed 2026-09-14.)"""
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
        help_text='Canonical policy field -> source header label. The '
                  'canonical key vocabulary is core.ingestion.'
                  'CANONICAL_FIELDS (the single source - never '
                  'enumerate it here). An unmapped canonical field is '
                  'simply absent; validation decides whether it was '
                  'required.')
    date_format = models.CharField(
        max_length=20, choices=SourceDateFormat.choices, blank=True,
        help_text=('AUD-E1-004: which way round this file writes D/M/Y '
                   'dates. BLANK = UNDECLARED, and an AMBIGUOUS value (both '
                   'components <= 12) is then an ERROR naming both readings '
                   'rather than a guess - the issue date picks WHICH '
                   "MONTH's grid a policy prices on (D-43/D-49), so reading "
                   'it the wrong way round moves money. A value that PROVES '
                   'its own order (one component > 12) is read that way '
                   'whatever this says, and a contradiction is refused.'))
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name


class TemplateProposalStatus(models.TextChoices):
    """OPERABILITY-1 slice D. A proposal is REVIEWABLE work, never a live
    map: it writes to SourceTemplate only at APPLIED, and only once."""
    PROPOSED = 'PROPOSED', 'Proposed'
    APPLIED = 'APPLIED', 'Applied'
    DISCARDED = 'DISCARDED', 'Discarded'


class TemplateProposal(models.Model):
    """A PROPOSED inbound column layout, staged for review (OPERABILITY-1
    slice D, s107 follow-on 24).

    Re-pointing what a column MEANS mis-prices a whole book and nothing
    downstream looks wrong: the s101 measurement found 'Partner Name' on
    column C holding the RAW spelling while column A held the cleaned one,
    a one-line fork worth 15 unresolved partners. The CLI answer is
    `ensure_source_template --update-map`, which REFUSES a changed key
    unless the operator says the word and prints before -> after for each.
    This model is that refusal shape as a reviewable object: the proposed
    map, the diff against the live row, the findings, and (when a real
    file is attached) whether every mapped label actually EXISTS in that
    file's header row.

    Holds no policy row: the sample's HEADERS and a few values of the
    columns being changed are kept for the review, never the book."""
    template = models.ForeignKey(
        SourceTemplate, on_delete=models.PROTECT, null=True, blank=True,
        related_name='proposals',
        help_text='The row this proposal edits; NULL proposes a new layout.')
    name = models.CharField(max_length=200)
    source = models.CharField(max_length=20, choices=PolicySource.choices)
    sheet_name = models.CharField(max_length=200, blank=True)
    header_row_index = models.IntegerField(default=0)
    # UPLOAD-LAYOUT-DATE-1: the date order the proposal declares for the
    # layout (it becomes SourceTemplate.date_format on apply). Blank =
    # undeclared: an ambiguous D/M/Y date is then refused at upload.
    date_format = models.CharField(
        max_length=20, choices=SourceDateFormat.choices, blank=True,
        default='')
    column_map = models.JSONField(
        help_text='The FULL proposed map (canonical field -> source header '
                  'label). A key the live row has and this does not is an '
                  'explicit UNMAP, listed in the diff like any other change.')
    live_fingerprint = models.CharField(
        max_length=64, blank=True,
        help_text='Digest of the live row as the diff was computed against. '
                  'A row that moved since refuses the apply.')
    sample_filename = models.CharField(max_length=500, blank=True)
    sample_md5 = models.CharField(max_length=32, blank=True)
    sample_size = models.BigIntegerField(default=0)
    report = models.JSONField(
        default=dict,
        help_text='The diff, the findings and the sample header inventory '
                  'the reviewer saw. Written once, never recomputed for '
                  'display.')
    status = models.CharField(
        max_length=20, choices=TemplateProposalStatus.choices,
        default=TemplateProposalStatus.PROPOSED)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True,
        blank=True, related_name='template_proposals_created')
    created_at = models.DateTimeField(auto_now_add=True)
    note = models.CharField(max_length=500, blank=True)
    closed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True,
        blank=True, related_name='template_proposals_closed')
    closed_at = models.DateTimeField(null=True, blank=True)
    close_reason = models.CharField(max_length=500, blank=True)

    class Meta:
        ordering = ('-id',)

    def __str__(self):
        return '%s proposal for %s' % (self.status, self.name)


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
    layout_snapshot = models.JSONField(
        default=dict, blank=True,
        help_text='The layout (column_map) this batch was STAGED with (s107 '
                  'follow-on 45). Re-validation under an edited layout is '
                  'refused - the staged fields were parsed under this one - '
                  'and the file is uploaded again. Empty on batches staged '
                  'before the field existed.')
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
        max_digits=14, decimal_places=2, null=True, blank=True,
        help_text='Stored at 2dp: quantized ROUND_HALF_UP at the staging-row '
                  'build (D-06, s107 follow-on 45); the source cell keeps '
                  'its own precision in `raw`.')
    sum_insured = models.DecimalField(
        max_digits=16, decimal_places=2, null=True, blank=True,
        help_text='Stored at 2dp (ROUND_HALF_UP at staging, D-06); the '
                  'source cell keeps its own precision in `raw`.')
    issue_date = models.DateField(null=True, blank=True)
    vehicle_type = models.CharField(
        max_length=100, blank=True,
        help_text='S-1 staged Vehicle Type token (Master Payout col N), '
                  'copied to Policy.vehicle_type on consolidation.')
    ppt = models.PositiveIntegerField(
        null=True, blank=True,
        help_text='S-1 staged Premium Paying Term in whole years (Master '
                  'Payout col R); a non-integral source value stays NULL '
                  'with the raw preserved in `raw`.')
    od_amount = models.DecimalField(
        max_digits=14, decimal_places=2, null=True, blank=True,
        help_text='U-1 staged A1 col T (Own Damage premium), copied '
                  'to Policy.od_amount on consolidation; NULL = not '
                  'supplied - never coerced to 0. Stored at 2dp '
                  '(ROUND_HALF_UP at staging, D-06).')
    tp_amount = models.DecimalField(
        max_digits=14, decimal_places=2, null=True, blank=True,
        help_text='U-1 staged A1 col U (Third Party premium), copied '
                  'to Policy.tp_amount on consolidation; NULL = not '
                  'supplied - never coerced to 0. Stored at 2dp '
                  '(ROUND_HALF_UP at staging, D-06).')
    gst_amount = models.DecimalField(
        max_digits=14, decimal_places=2, null=True, blank=True,
        help_text='U-1 staged A1 col W (source-reported GST on the '
                  'premium), copied to Policy.gst_amount on '
                  'consolidation. Stored at 2dp (ROUND_HALF_UP at '
                  'staging, D-06).')
    customer_name = models.CharField(
        max_length=200, blank=True,
        help_text='U-1 staged A1 col C (PII - OQ-9; see the Policy '
                  'field).')
    login_date = models.DateField(null=True, blank=True)
    ncb = models.CharField(max_length=50, blank=True)
    pt = models.PositiveIntegerField(
        null=True, blank=True,
        help_text='Policy Term in whole years; a non-integral source '
                  'value stays NULL with the raw cell preserved in '
                  '`raw`.')
    lead_status = models.CharField(max_length=100, blank=True)
    remark = models.CharField(max_length=500, blank=True)
    product_attributes = models.JSONField(
        default=dict, blank=True,
        help_text='S-1 staged product-line-specific fields copied to '
                  'Policy.product_attributes on consolidation (the HDFC '
                  'variant discriminator columns, finance 2.4: plan_name '
                  '/ plan_sub_type / type_of_policy - captured when the '
                  'template maps them; absent stays absent, never '
                  'defaulted).')
    resolved_partner = models.ForeignKey(
        Partner, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='ingestion_rows')
    resolved_insurer = models.ForeignKey(
        Insurer, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='ingestion_rows')
    dedup_key = models.CharField(max_length=600, blank=True, db_index=True)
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


# ---------------------------------------------------------------------------
# D2 dimensional rate-grid model (GAP-S2h, built session 22) - DATA layer.
#
# Spec: docs/RATE_GRID_MODEL_DESIGN.md. The real referral grids are
# multi-dimensional (rate-row clusters, SA/age/PPT bands, Cat A/B scopes,
# named-insurer overrides) and the legacy scalar RateGrid cannot express
# them. These tables are ADDITIVE - nothing legacy is deleted; the engine's
# production money path is UNTOUCHED (seam (a)); NO real grid is loaded, NO
# rate is blessed, and the PartnerType enum is NOT flipped (OQ-10/OQ-11
# unpinned). The single resolver over this model is core/rate_resolver.py;
# it has NO production caller until the finance-gated bless/load sprint.
#
# FULL-CHAIN single sources added here (import, never redeclare):
#   GridVersionStatus, DimensionMatchKind, RateBasis, RateRuleOutcome (+
#   TERMINAL_RULE_OUTCOMES), ResolveHoldCategory.
# ---------------------------------------------------------------------------

class GridVersionStatus(models.TextChoices):
    # RateGridVersion publish lifecycle. The resolver reads ACTIVE only; a
    # superseded grid is ARCHIVED (history retained for audit) and a DRAFT
    # has never been resolvable (activation is an explicit, auditable act).
    DRAFT = 'DRAFT', 'Draft'
    ACTIVE = 'ACTIVE', 'Active'
    ARCHIVED = 'ARCHIVED', 'Archived (superseded)'


class DimensionMatchKind(models.TextChoices):
    # HOW a RateDimension derives a policy's token (design section 2.3).
    # The resolver switches on this; per-product differences are DATA.
    EXACT = 'EXACT', 'Exact policy-field / attribute token'
    MEMBERSHIP = 'MEMBERSHIP', 'Mapped via a MembershipTable'
    BAND = 'BAND', 'Numeric value binned via a BandScheme'
    SCOPE = 'SCOPE', 'Set of concrete token + its membership group'


class RateBasis(models.TextChoices):
    # WHICH premium component a resolved rate multiplies (motor OD vs net,
    # design 6.3). The money arithmetic itself stays in engine.py (seam a).
    NET = 'NET', 'Net premium'
    OD = 'OD', 'Own Damage component'


class RateRuleOutcome(models.TextChoices):
    # Cross-cutting override/gate/modifier outcomes (design 2.7 + 4).
    FORCE_HOLD = 'FORCE_HOLD', 'Force HOLD (manual routing gate)'
    FORCE_NIL = 'FORCE_NIL', 'Force NIL (rate 0, modifiers skipped)'
    FORCE_RATE = 'FORCE_RATE', 'Force a flat replacement rate'
    RATE_DELTA = 'RATE_DELTA', 'Additive percentage-point delta'


# Outcomes that TERMINATE resolution (first match by ascending priority
# wins; RATE_DELTA rules are collected as modifiers, never terminal).
# Single source: the RateRule constraints and the resolver import this.
TERMINAL_RULE_OUTCOMES = (
    RateRuleOutcome.FORCE_HOLD,
    RateRuleOutcome.FORCE_NIL,
    RateRuleOutcome.FORCE_RATE,
)


def grid_key_signature(key):
    """Deterministic canonical serialization of a RateGridCell.key dict:
    'dim=token' pairs sorted by dimension name, '|'-joined; the empty key
    (every dimension ANY) canonicalizes to '*'. The UNIQUE index lives on
    the derived TextField because JSON is not portably unique-indexable
    (SQLite local / Postgres staging - design section 9). Separator
    characters are REFUSED inside names/tokens: a '|' or '=' in a token
    could collide two different keys into one signature."""
    if not isinstance(key, dict):
        raise ValueError('cell key must be a dict {dimension_name: token}; '
                         'got %s' % type(key).__name__)
    parts = []
    for name in sorted(key):
        token = key[name]
        if not isinstance(name, str) or not name.strip():
            raise ValueError('cell key dimension names must be non-empty '
                             'strings (got %r)' % (name,))
        if not isinstance(token, str) or not token.strip():
            raise ValueError(
                'token for dimension %r must be a non-empty string - OMIT '
                'the dimension entirely for ANY/wildcard (a blank token '
                'would be a silent second spelling of ANY)' % name)
        for ch in ('|', '='):
            if ch in name or ch in token:
                raise ValueError(
                    'separator %r is not allowed in dimension names or '
                    'tokens (%r=%r) - it would corrupt the canonical '
                    'signature' % (ch, name, token))
        parts.append('%s=%s' % (name, token))
    return '|'.join(parts) if parts else '*'


def require_first_of_month(value, owner):
    """Versioned grid data is keyed by CALENDAR MONTH (design section 2
    preamble + 9). The ACTIVE partial-unique key is the exact DATE, so a
    mid-month effective date would silently split one month across two
    active versions - refuse it at save time, loudly."""
    if value is not None and getattr(value, 'day', 1) != 1:
        raise ValueError(
            '%s.effective_month must be the FIRST day of the month '
            '(got %s) - grid versioning is calendar-month keyed'
            % (owner, value))


class ComputedSignatureQuerySet(models.QuerySet):
    """Guards computed-on-save derived fields (key_signature /
    specificity / entry_signature) against save()-bypassing ORM writes
    (the AuditLog append-only precedent): a bulk path would silently
    desync the signature from the key it summarises, corrupting the
    uniqueness guarantee the resolver relies on."""
    PROTECTED_FIELDS = ()

    def update(self, **kwargs):
        hit = sorted(set(kwargs) & set(self.PROTECTED_FIELDS))
        if hit:
            raise TypeError(
                'queryset.update() on %s would bypass the computed-'
                'signature save() path; update instances via save()'
                % hit)
        return super().update(**kwargs)

    def bulk_create(self, *args, **kwargs):
        raise TypeError(
            'bulk_create bypasses the computed-signature save() path; '
            'create rows via save()/create()')


class RateGridCellQuerySet(ComputedSignatureQuerySet):
    PROTECTED_FIELDS = ('key', 'key_signature', 'specificity')


class MembershipEntryQuerySet(ComputedSignatureQuerySet):
    PROTECTED_FIELDS = ('source_key', 'match_attrs', 'entry_signature')


class PartnerSlab(models.Model):
    """One partner slab (design 2.1): the N slabs as DATA rather than the
    2-value PartnerType enum. The slab selects WHICH grid a partner reads;
    the resolved cell IS the final rate (tier baked in, session-20
    re-bless) - adding a slab is an INSERT plus publishing its grid
    versions, never a release."""
    code = models.CharField(
        max_length=32, unique=True,
        help_text='Stable machine key, e.g. TYPE_1. Grid versions and '
                  'partners reference the slab through this row.')
    label = models.CharField(max_length=100)
    slab_pct = models.DecimalField(
        max_digits=7, decimal_places=4, null=True, blank=True,
        help_text='INFORMATIONAL / AUDIT ONLY - the share finance calls '
                  'this slab (e.g. 85). NEVER a multiplier: the per-slab '
                  'grid cell is already the final rate. NULL = not yet '
                  'pinned in writing (OQ-10 slab direction).')
    is_active = models.BooleanField(default=True)
    is_volume = models.BooleanField(
        default=False,
        help_text='VOLUME-GRIDS-1: this slab reads a commitment slab '
                  'grid - the rate depends on the partner\'s month '
                  '(volume_slabs). False for every slab that existed '
                  'before the volume grids.')
    ordering = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['ordering', 'code']
        constraints = [
            models.CheckConstraint(
                condition=(models.Q(slab_pct__isnull=True)
                           | models.Q(slab_pct__gte=0)),
                name='partnerslab_pct_non_negative'),
        ]

    def __str__(self):
        return '%s (%s)' % (self.code, self.label)


class RateGridVersion(models.Model):
    """The publish envelope (design 2.2): ONE whole grid - one product for
    one slab for one month - published or superseded ATOMICALLY. The
    resolver reads cells only through the latest ACTIVE version effective
    on-or-before the cycle; a slab with no active version HOLDs (never
    borrows another slab's grid). Cells carry NO effective_month of their
    own: versioning granularity is the GRID (design section 7 fix 6)."""
    product = models.CharField(max_length=20, choices=ProductLine.choices)
    partner_slab = models.ForeignKey(
        PartnerSlab, on_delete=models.PROTECT, related_name='grid_versions')
    effective_month = models.DateField(
        help_text='First day of the month this grid version applies from '
                  '(H1: grid version = calendar month).')
    status = models.CharField(
        max_length=20, choices=GridVersionStatus.choices,
        default=GridVersionStatus.DRAFT,
        help_text='Default DRAFT on purpose: activation is an explicit, '
                  'auditable act (the finance-gated load sprint), never a '
                  'side effect of creation.')
    source_ref = models.CharField(
        max_length=500, blank=True,
        help_text='Provenance: which source sheet / sign-off this grid '
                  'was published from.')
    note = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            # Exactly one ACTIVE grid per (product, slab, month); DRAFT and
            # ARCHIVED history is unconstrained so supersede-by-archive
            # works (same partial-unique technique as RateGrid/CalcConfig).
            models.UniqueConstraint(
                fields=['product', 'partner_slab', 'effective_month'],
                condition=models.Q(status=GridVersionStatus.ACTIVE),
                name='uniq_active_rategridversion_key'),
            models.CheckConstraint(
                condition=models.Q(status__in=GridVersionStatus.values),
                name='rategridversion_status_valid'),
        ]

    def save(self, *args, **kwargs):
        require_first_of_month(self.effective_month, 'RateGridVersion')
        super().save(*args, **kwargs)

    def __str__(self):
        return '%s/slab %s @%s [%s]' % (
            self.product, self.partner_slab_id, self.effective_month,
            self.status)


class RateDimension(models.Model):
    """Per-product dimension catalog (design 2.3): the DIMENSION SET itself
    is data, so ONE cell table + ONE resolver serve all five products.
    match_kind says HOW a policy's token is derived; source_ref names the
    input. A REQUIRED dimension that cannot be derived HOLDs the policy
    outright; a non-required underivable dimension blocks only the cells
    that actually key on it (design section 7 fix 2 - the SA-band-less PA
    row must not trip a NULL-SA hold)."""
    product = models.CharField(max_length=20, choices=ProductLine.choices)
    name = models.CharField(
        max_length=50,
        help_text='Dimension key used inside RateGridCell.key, e.g. '
                  'business_type, sa_band, rate_row, insurer_scope.')
    match_kind = models.CharField(
        max_length=20, choices=DimensionMatchKind.choices)
    source_ref = models.CharField(
        max_length=200, blank=True,
        help_text='EXACT: a Policy field name or product_attributes.<key>. '
                  'MEMBERSHIP / SCOPE: the MembershipTable name (SCOPE '
                  'additionally reads the policy insurer as the concrete '
                  'token). BAND: blank - the BandScheme is keyed by this '
                  'dimension name.')
    token_vocabulary = models.JSONField(
        default=list, blank=True,
        help_text='The CLOSED list of legal tokens for this dimension '
                  '(EXACT dims, e.g. FRESH/PORTABILITY/RENEWAL). A '
                  'derived policy value outside it is UNRECOGNISED -> '
                  'underivable -> HOLD when the dimension matters '
                  '(design section 5 DIMENSION row - never resolve an '
                  'unrecognised token against a broader cell); a CELL '
                  'token outside it is refused on save. Empty = open '
                  'vocabulary (BAND/MEMBERSHIP tokens are already closed '
                  'by their scheme/table).')
    specificity_weight = models.IntegerField(
        help_text='How much a CONCRETE match on this axis adds to cell '
                  'precedence (design 5c). Must be >= 1: a 0-weight '
                  'concrete match would be indistinguishable from ANY.')
    group_specificity_weight = models.IntegerField(
        null=True, blank=True,
        help_text='SCOPE only: the (lower) weight when a cell matched the '
                  'GROUP token rather than the concrete one - concrete-'
                  'insurer scope > category scope > ANY (design 5c). NULL '
                  'for non-SCOPE kinds.')
    is_required = models.BooleanField(
        default=False,
        help_text='Required-and-underivable -> HOLD outright (e.g. Health '
                  'business_type: a blank must never default to Fresh).')
    ordering = models.IntegerField(default=0)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['product', 'ordering', 'name']
        constraints = [
            models.UniqueConstraint(
                fields=['product', 'name'],
                condition=models.Q(is_active=True),
                name='uniq_active_ratedimension_name'),
            models.CheckConstraint(
                condition=models.Q(specificity_weight__gte=1),
                name='ratedimension_weight_positive'),
            # SCOPE requires a group weight strictly below the concrete
            # weight; non-SCOPE kinds must not carry one (a stray value
            # would silently never be read). Every branch tests isnull
            # explicitly: SQL three-valued logic would otherwise let
            # SCOPE + NULL evaluate UNKNOWN and slip past the CHECK.
            models.CheckConstraint(
                condition=(
                    (~models.Q(match_kind=DimensionMatchKind.SCOPE)
                     & models.Q(group_specificity_weight__isnull=True))
                    | (models.Q(match_kind=DimensionMatchKind.SCOPE)
                       & models.Q(group_specificity_weight__isnull=False)
                       & models.Q(group_specificity_weight__gte=1)
                       & models.Q(group_specificity_weight__lt=models.F(
                           'specificity_weight')))
                ),
                name='ratedimension_scope_group_weight'),
            models.CheckConstraint(
                condition=models.Q(
                    match_kind__in=DimensionMatchKind.values),
                name='ratedimension_match_kind_valid'),
        ]

    def __str__(self):
        return '%s.%s [%s]' % (self.product, self.name, self.match_kind)


class RateGridCell(models.Model):
    """One multi-dimensional rate cell (design 2.4). key holds ONLY the
    dimensions this cell constrains ({dimension_name: token}); an OMITTED
    dimension is ANY ('applies to all'). An explicit rate of 0 is a REAL
    0.00 payout (Portability, Pure-Term PPT-0); a source dash is NO CELL
    AT ALL, never a 0-cell - 0% and MISSING stay distinguishable
    (session-21 fact)."""
    version = models.ForeignKey(
        RateGridVersion, on_delete=models.PROTECT, related_name='cells')
    key = models.JSONField(
        default=dict, blank=True,
        help_text='{dimension_name: token}; omit a dimension for ANY. '
                  'Every name must exist in the product\'s active '
                  'dimension catalog (validated on save).')
    key_signature = models.CharField(
        max_length=500, blank=True,
        help_text='grid_key_signature(key) - canonical serialization; '
                  'carries the unique index (JSON is not portably '
                  'unique-indexable). BOUNDED: an unbounded text unique '
                  'index can exceed the Postgres btree row limit; the '
                  'save() guard enforces the bound on SQLite too. '
                  'Computed on save.')
    rate = models.DecimalField(
        max_digits=9, decimal_places=4,
        help_text='FINAL rate for this slab, PERCENT units (tier baked '
                  'in). An explicit 0 is a real 0.00 payout, never a '
                  'stand-in for a missing cell.')
    basis = models.CharField(
        max_length=10, choices=RateBasis.choices, default=RateBasis.NET,
        help_text='Which premium component the rate multiplies (motor '
                  'OD/TP, design 6.3). The arithmetic stays in the '
                  'engine (seam (a)).')
    specificity = models.IntegerField(
        default=0,
        help_text='Cached sum of this key\'s dimension weights - display/'
                  'audit metadata ONLY. The resolver recomputes '
                  'specificity LIVE from RateDimension (a stale cache '
                  'must never decide precedence). Computed on save.')
    is_archived = models.BooleanField(default=False)
    note = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    objects = RateGridCellQuerySet.as_manager()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['version', 'key_signature'],
                condition=models.Q(is_archived=False),
                name='uniq_active_rategridcell_key'),
            models.CheckConstraint(
                condition=models.Q(rate__gte=0),
                name='rategridcell_rate_non_negative'),
            # basis picks WHICH premium component money multiplies - an
            # invalid value would silently compare unequal to OD and
            # fall through to net (a wrong-basis payout).
            models.CheckConstraint(
                condition=models.Q(basis__in=RateBasis.values),
                name='rategridcell_basis_valid'),
        ]

    def save(self, *args, **kwargs):
        # Derived, never hand-set (Partner.normalized_key precedent): the
        # signature and cached specificity are recomputed on every save so
        # they can never drift from the key. Unknown dimension names are
        # REFUSED loudly - a typo must not mint an unmatchable cell that
        # silently never resolves.
        self.key_signature = grid_key_signature(self.key)
        if self.key:
            dims = {d.name: d for d in RateDimension.objects.filter(
                product=self.version.product, is_active=True,
                name__in=list(self.key))}
            missing = sorted(set(self.key) - set(dims))
            if missing:
                raise ValueError(
                    'cell key uses dimension(s) %s not in the active %s '
                    'dimension catalog' % (missing, self.version.product))
            for name, token in self.key.items():
                vocab = dims[name].token_vocabulary or []
                if vocab and token not in vocab:
                    raise ValueError(
                        'cell token %r is not in the %s vocabulary %s - '
                        'a typo would mint a never-matching cell that '
                        'silently reroutes policies to a broader cell'
                        % (token, name, vocab))
            self.specificity = sum(
                d.specificity_weight for d in dims.values())
        else:
            self.specificity = 0
        if len(self.key_signature) > 500:
            raise ValueError(
                'key_signature exceeds 500 chars - SQLite ignores '
                'varchar bounds, so enforce the Postgres-safe bound '
                'here (split the grid or shorten tokens)')
        super().save(*args, **kwargs)

    def __str__(self):
        return 'cell %s = %s [v%s]' % (
            self.key_signature, self.rate, self.version_id)


class BandScheme(models.Model):
    """Numeric field -> discrete band label as VERSIONED data (design
    2.5): the threshold AND its inclusivity are data, never constants.
    Bands may be NON-CONTIGUOUS: a value in no interval is underivable
    and HOLDs when the band is actually needed (the Life PPT 1-4 gap had
    this shape until Pooja's 2026-08-07 answer widened PPT_5 to [1,5] -
    LIFE-PPT-1, s107; the unconfirmed SA==10L side stays unloadable
    until pinned). The SOLE writer of is_archived is
    grid_loader.supersede_band_scheme (audited, reason required)."""
    product = models.CharField(max_length=20, choices=ProductLine.choices)
    dimension_name = models.CharField(
        max_length=50,
        help_text='The BAND RateDimension this scheme feeds (sa_band, '
                  'age_band, ppt_band, quarterly_premium_band).')
    source_field = models.CharField(
        max_length=100,
        help_text='Policy field or product_attributes.<key> holding the '
                  'numeric value to bin.')
    effective_month = models.DateField()
    is_archived = models.BooleanField(default=False)
    note = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['product', 'dimension_name', 'effective_month'],
                condition=models.Q(is_archived=False),
                name='uniq_active_bandscheme_key'),
        ]

    def save(self, *args, **kwargs):
        require_first_of_month(self.effective_month, 'BandScheme')
        super().save(*args, **kwargs)

    def __str__(self):
        return '%s.%s bands @%s' % (
            self.product, self.dimension_name, self.effective_month)


class BandInterval(models.Model):
    """One interval of a BandScheme. NULL lower/upper = unbounded on that
    side; inclusivity is per-edge data. Intervals may leave gaps
    (underivable -> HOLD when needed); one value hitting intervals with
    DIFFERENT labels is ambiguous and HOLDs - a surfaced data error,
    never an arbitrary pick."""
    scheme = models.ForeignKey(
        BandScheme, on_delete=models.CASCADE, related_name='intervals')
    label = models.CharField(
        max_length=100,
        help_text='The band token cells key on, e.g. SA_GTE_10L. The same '
                  'label on several intervals expresses a non-contiguous '
                  'band (a union), which is legal.')
    lower = models.DecimalField(
        max_digits=16, decimal_places=2, null=True, blank=True)
    lower_inclusive = models.BooleanField(default=True)
    upper = models.DecimalField(
        max_digits=16, decimal_places=2, null=True, blank=True)
    upper_inclusive = models.BooleanField(default=False)
    ordering = models.IntegerField(default=0)

    class Meta:
        ordering = ['scheme_id', 'ordering', 'id']

    def contains(self, value):
        """Pure interval test (Decimal in, bool out)."""
        if self.lower is not None:
            if value < self.lower:
                return False
            if value == self.lower and not self.lower_inclusive:
                return False
        if self.upper is not None:
            if value > self.upper:
                return False
            if value == self.upper and not self.upper_inclusive:
                return False
        return True

    def __str__(self):
        lo = '%s%s' % ('[' if self.lower_inclusive else '(',
                       self.lower if self.lower is not None else '-inf')
        hi = '%s%s' % (self.upper if self.upper is not None else '+inf',
                       ']' if self.upper_inclusive else ')')
        return '%s: %s, %s' % (self.label, lo, hi)


class MembershipTable(models.Model):
    """Canonical token -> group token map, versioned (design 2.6): the
    Motor/SME Cat A|B assignment, Health rate-row clusters, plan aliases,
    allowlists. PER-PRODUCT and PER-MONTH on purpose (session-21 fact:
    the same insurer is Cat B in Motor and Cat A in SME within one month,
    so category is a grid dimension, never an Insurer attribute)."""
    product = models.CharField(max_length=20, choices=ProductLine.choices)
    name = models.CharField(
        max_length=100,
        help_text='Referenced by RateDimension.source_ref, e.g. '
                  'health_rate_row, motor_insurer_category.')
    source_field = models.CharField(
        max_length=100,
        help_text='Policy field or product_attributes.<key> the source '
                  'token comes from (usually the canonical insurer '
                  'string).')
    effective_month = models.DateField()
    is_archived = models.BooleanField(default=False)
    note = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['product', 'name', 'effective_month'],
                condition=models.Q(is_archived=False),
                name='uniq_active_membershiptable_key'),
        ]

    def save(self, *args, **kwargs):
        require_first_of_month(self.effective_month, 'MembershipTable')
        super().save(*args, **kwargs)

    def __str__(self):
        return '%s.%s @%s' % (self.product, self.name, self.effective_month)


class MembershipEntry(models.Model):
    """One membership mapping. source_key matches the table's source_field
    value; match_attrs adds ANDed equality conditions over
    product_attributes (the HDFC {plan_family, preferred, deductible}
    variant triplet). A source token with NO entry is underivable -> HOLD
    when the group is actually needed (never a silent group-default); two
    entries resolving one policy to DIFFERENT groups is ambiguous -> HOLD."""
    table = models.ForeignKey(
        MembershipTable, on_delete=models.CASCADE, related_name='entries')
    source_key = models.CharField(
        max_length=200,
        help_text='Token matched against the table source_field value.')
    match_attrs = models.JSONField(
        default=dict, blank=True,
        help_text='Extra ANDed equality conditions over '
                  'product_attributes; {} = source_key alone decides.')
    member_value = models.CharField(
        max_length=100,
        help_text='The group token cells key on, e.g. CAT_A.')
    # s101: ONE entry may denote a SET of member values (the HDFC shape: one
    # insurer, five rate rows, nothing on the policy picking one). The
    # resolver prices such a policy only when every candidate reading agrees
    # on rate + basis, else it HOLDs naming each reading. Lives on the entry
    # rather than as N entries because the signature below is ONE statement
    # per (source_key, match_attrs) by design - see migration 0031.
    alternatives = models.JSONField(
        default=list, blank=True,
        help_text='Additional member values this entry may equally denote '
                  '(a CANDIDATE SET with member_value). The resolver prices '
                  'a policy on such an entry only when every candidate '
                  'reading resolves to the same rate and basis; otherwise '
                  'it HOLDs naming each reading. [] = the entry means '
                  'member_value alone.')
    entry_signature = models.CharField(
        max_length=500, blank=True,
        help_text='source_key + canonical match_attrs JSON; carries the '
                  'unique index (BOUNDED for the Postgres btree row '
                  'limit; the save() guard enforces it on SQLite too). '
                  'Computed on save.')
    created_at = models.DateTimeField(auto_now_add=True)

    objects = MembershipEntryQuerySet.as_manager()

    class Meta:
        verbose_name_plural = 'membership entries'
        constraints = [
            models.UniqueConstraint(
                fields=['table', 'entry_signature'],
                name='uniq_membershipentry_signature'),
        ]

    def save(self, *args, **kwargs):
        attrs = self.match_attrs if self.match_attrs is not None else {}
        if not isinstance(attrs, dict):
            raise ValueError('match_attrs must be a dict of ANDed equality '
                             'conditions (got %s)' % type(attrs).__name__)
        self.entry_signature = '%s|%s' % (
            self.source_key,
            json.dumps(attrs, sort_keys=True, separators=(',', ':')))
        if len(self.entry_signature) > 500:
            raise ValueError(
                'entry_signature exceeds 500 chars - SQLite ignores '
                'varchar bounds, so enforce the Postgres-safe bound '
                'here (shorten source_key / match_attrs)')
        super().save(*args, **kwargs)

    def member_values(self):
        """The SET of member values this entry denotes: member_value plus
        any alternatives, de-duplicated, sorted. The ONE reading of a
        candidate set - the resolver, the alias service and the operator
        listing all go through here."""
        values = {self.member_value}
        for value in (self.alternatives or []):
            if value:
                values.add(str(value))
        return tuple(sorted(values))

    def __str__(self):
        return '%s -> %s [table %s]' % (
            self.source_key, self.member_value, self.table_id)


class RateRule(models.Model):
    """One cross-cutting override / gate / modifier ABOVE the base grid
    (design 2.7 + section 4): terrorism / declined / code-change = NIL,
    Individual-PA / Care-60+ flat rates, the SME >=10L manual gate, EMI
    -5pp, the Life FRESH quarterly additive. Versioned like CalcConfig:
    rule identity is (product, code); supersede by archiving + inserting
    a new effective month.

    condition is a dict of ANDed predicates over policy fields + derived
    tokens ({} = applies to every policy of the product); DISJUNCTIONS are
    expressed as separate rules (the SME >=10L gate is TWO rules - net and
    gross - so the unconfirmed basis can never leak a computed payout,
    design section 7 fix 3). required_inputs lists inputs that must be
    derivable to DECIDE the rule; if the rule could apply but one is
    missing the resolver HOLDs (OVERRIDE_INPUT) - decline/terrorism flags
    HOLD-UNTIL-PRESENT (section 7 fix 4), never auto-pay."""
    product = models.CharField(max_length=20, choices=ProductLine.choices)
    code = models.CharField(
        max_length=64,
        help_text='Stable rule identity, e.g. SME_TERRORISM_NIL. The '
                  'version chain for one rule shares this code.')
    priority = models.IntegerField(
        help_text='Ascending evaluation order; the FIRST matching '
                  'terminal rule wins. Matching terminal rules TIED on '
                  'priority HOLD (never an arbitrary pick).')
    condition = models.JSONField(
        default=dict, blank=True,
        help_text='ANDed predicates: {input: token} for equality or '
                  '{input: {op: value}} with ops eq/ne/in/gt/gte/lt/lte.')
    required_inputs = models.JSONField(
        default=list, blank=True,
        help_text='Inputs that must be derivable to DECIDE (every '
                  'conditioned input is always required too). Missing '
                  'while the rule could apply -> HOLD.')
    outcome_type = models.CharField(
        max_length=20, choices=RateRuleOutcome.choices)
    outcome_value = models.DecimalField(
        max_digits=9, decimal_places=4, null=True, blank=True,
        help_text='FORCE_RATE: the replacement rate (>= 0). RATE_DELTA: '
                  'the signed percentage-point delta (EMI is -5). NULL '
                  'for FORCE_HOLD / FORCE_NIL.')
    is_terminal = models.BooleanField(
        help_text='Explicit but constraint-tied to outcome_type: FORCE_* '
                  'terminate resolution, RATE_DELTA never does.')
    reason = models.CharField(
        max_length=500,
        help_text='Human explanation surfaced on HOLD / in provenance.')
    effective_month = models.DateField()
    is_archived = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['product', 'priority', 'code']
        constraints = [
            models.UniqueConstraint(
                fields=['product', 'code', 'effective_month'],
                condition=models.Q(is_archived=False),
                name='uniq_active_raterule_version_key'),
            # Outcome/value shape. Every branch tests isnull explicitly:
            # SQL three-valued logic would otherwise let a NULL comparison
            # evaluate UNKNOWN and slip past the CHECK.
            models.CheckConstraint(
                condition=(
                    (models.Q(outcome_type__in=(
                        RateRuleOutcome.FORCE_HOLD,
                        RateRuleOutcome.FORCE_NIL))
                     & models.Q(outcome_value__isnull=True))
                    | (models.Q(outcome_type=RateRuleOutcome.FORCE_RATE)
                       & models.Q(outcome_value__isnull=False)
                       & models.Q(outcome_value__gte=0))
                    | (models.Q(outcome_type=RateRuleOutcome.RATE_DELTA)
                       & models.Q(outcome_value__isnull=False))
                ),
                name='raterule_outcome_value_shape'),
            models.CheckConstraint(
                condition=(
                    (models.Q(outcome_type__in=TERMINAL_RULE_OUTCOMES)
                     & models.Q(is_terminal=True))
                    | (models.Q(outcome_type=RateRuleOutcome.RATE_DELTA)
                       & models.Q(is_terminal=False))
                ),
                name='raterule_terminal_consistent'),
        ]

    def save(self, *args, **kwargs):
        require_first_of_month(self.effective_month, 'RateRule')
        super().save(*args, **kwargs)

    def __str__(self):
        return '%s.%s p%s %s @%s' % (
            self.product, self.code, self.priority, self.outcome_type,
            self.effective_month)

# ---------------------------------------------------------------------------
# Motor OD/TP basis matrix (S-2, pre-bless groundwork) - versioned CONFIG.
#
# Pinned in writing: finance reply 2026-07-11 item 1.3 (approved 2026-07-13):
#   PVT CAR -> OD Amount for Bundle / OD / Package-Comprehensive; Net for TP.
#   Two Wheeler / Commercial Vehicle / MISD-PCV -> Net Premium for ALL types.
# CONFIG NOT CODE: the matrix lives as MotorBasisRule DATA rows (versioned,
# AuditLog-audited on load/supersede), consumed via
# core.motor_basis.resolve_motor_basis by the D2 loader lint now and by the
# resolver/engine basis gate in the finance-gated bless sprint. An unknown
# vehicle/policy type or missing cell resolves to None and the CONSUMER
# HOLDs (BASIS category) - never a guessed basis (a wrong basis is a wrong
# payout). s107 RELEASED motor: the engine reads the matrix at its
# bless sprint flips the switch.
#
# FULL-CHAIN single sources: MotorVehicleType + MotorPolicyType (import,
# never redeclare - loader specs, lint, seed command, future UI/serializers
# all key on these).
# ---------------------------------------------------------------------------

class MotorVehicleType(models.TextChoices):
    # The four vehicle-type axes of the finance 1.3 matrix, VERBATIM. The
    # mapping from raw Policy.vehicle_type tokens to these is grid
    # vocabulary maps - DECLARED in motor_vehicle_rows (single-source code
    # data, s107 release), reviewed like grid_name_maps.PAIRS.
    PVT_CAR = 'PVT_CAR', 'Private Car (PVT CAR)'
    TWO_WHEELER = 'TWO_WHEELER', 'Two Wheeler'
    COMMERCIAL_VEHICLE = 'COMMERCIAL_VEHICLE', 'Commercial Vehicle'
    MISD_PCV = 'MISD_PCV', 'MISD / PCV'


class MotorPolicyType(models.TextChoices):
    # The four policy-type axes of the finance 1.3 matrix, VERBATIM.
    BUNDLE = 'BUNDLE', 'Bundle Policy'
    OD = 'OD', 'OD Policy'
    PACKAGE_COMPREHENSIVE = ('PACKAGE_COMPREHENSIVE',
                             'Package / Comprehensive Policy')
    TP = 'TP', 'TP Policy'


class MotorBasisRule(models.Model):
    """One cell of the motor OD/TP basis matrix as versioned config
    (finance 1.3). Versioning mirrors CalcConfig: supersede by archiving +
    inserting a new effective month, never edit in place; partial-unique
    keeps exactly one active cell per key. A missing cell resolves to None
    and the consumer HOLDs - never a defaulted basis."""
    vehicle_type = models.CharField(
        max_length=32, choices=MotorVehicleType.choices)
    policy_type = models.CharField(
        max_length=32, choices=MotorPolicyType.choices)
    basis = models.CharField(
        max_length=10, choices=RateBasis.choices,
        help_text='Which premium component the motor rate multiplies for '
                  'this (vehicle, policy-type) cell - the 1.3 matrix '
                  'value. The money arithmetic stays in engine.py '
                  '(seam (a), bless sprint).')
    effective_month = models.DateField(
        help_text='First day of the month this matrix cell applies from '
                  '(the version key).')
    is_archived = models.BooleanField(default=False)
    source_ref = models.CharField(
        max_length=500, blank=True,
        help_text='Provenance: which written finance answer / sign-off '
                  'this cell was loaded from.')
    note = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['vehicle_type', 'policy_type', 'effective_month'],
                condition=models.Q(is_archived=False),
                name='uniq_active_motorbasisrule_key'),
            # An invalid member would silently never match a lookup token
            # (choices are not DB-enforced by Django) - a wrong-basis
            # payout waiting to happen. Belt at the source.
            models.CheckConstraint(
                condition=models.Q(
                    vehicle_type__in=MotorVehicleType.values),
                name='motorbasisrule_vehicle_type_valid'),
            models.CheckConstraint(
                condition=models.Q(policy_type__in=MotorPolicyType.values),
                name='motorbasisrule_policy_type_valid'),
            models.CheckConstraint(
                condition=models.Q(basis__in=RateBasis.values),
                name='motorbasisrule_basis_valid'),
        ]

    def save(self, *args, **kwargs):
        require_first_of_month(self.effective_month, 'MotorBasisRule')
        super().save(*args, **kwargs)

    def __str__(self):
        return '%s/%s -> %s @%s%s' % (
            self.vehicle_type, self.policy_type, self.basis,
            self.effective_month, ' [archived]' if self.is_archived else '')


# ---------------------------------------------------------------------------
# Effective-dated partner slab assignment (S-6, pre-bless groundwork).
#
# Pinned in writing: finance 1.1 (approved 2026-07-13) - partner types are
# DYNAMIC: more may come, and a partner can move between the 70 and 85
# slabs. So WHICH slab a partner reads is effective-dated DATA. When a
# partner has ANY active assignment rows they are AUTHORITATIVE for every
# as_of date (core.partner_slabs.slab_for - a partner in the dated world
# with no row effective on-or-before as_of HOLDs, never falls back); the
# Partner.partner_slab FK remains the legacy pointer for partners with no
# assignment rows. REAL partners are NOT assigned this sprint (the Partner
# Data sheet + the SAAS-at-0% 0/70/85 disposition are still owed) -
# synthetic fixtures only.
# ---------------------------------------------------------------------------

class PartnerSlabAssignment(models.Model):
    """One effective-dated slab assignment for one partner (finance 1.1:
    dynamic slabs). Supersede by archiving + inserting, never edit in
    place; moving a partner = INSERT a new effective month. Writes are
    audited via AuditLog by the assignment service (partner_slabs)."""
    partner = models.ForeignKey(
        Partner, on_delete=models.PROTECT,
        related_name='slab_assignments')
    slab = models.ForeignKey(
        PartnerSlab, on_delete=models.PROTECT,
        related_name='assignments')
    effective_month = models.DateField(
        help_text='First day of the month this assignment applies from. '
                  'The latest active row on-or-before the calc as_of '
                  'date wins (effective-dated history is retained).')
    is_archived = models.BooleanField(default=False)
    note = models.CharField(
        max_length=200, blank=True,
        help_text='Provenance / sign-off reference for this assignment.')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['partner', 'effective_month'],
                condition=models.Q(is_archived=False),
                name='uniq_active_partnerslabassignment_key'),
        ]

    def save(self, *args, **kwargs):
        require_first_of_month(self.effective_month,
                               'PartnerSlabAssignment')
        super().save(*args, **kwargs)

    def __str__(self):
        return 'partner %s -> %s @%s%s' % (
            self.partner_id, self.slab_id, self.effective_month,
            ' [archived]' if self.is_archived else '')

# ---------------------------------------------------------------------------
# Notifications (U-8, spec UI_STRUCTURE screen 11, M8). An in-app feed + send
# log over platform events: reconciliation mismatches, payout-hold releases,
# business-closure batch success/failure, and approval-routing decisions.
# SEAM (b) BY CONSTRUCTION: every row is STAGED - there is NO dispatch path (no
# SMTP, no send action, no template render). Email delivery lands with a future
# gated-sends sprint; until then recipient_emails / recipient_hint record who a
# message WOULD reach, never who it was sent to. Money-neutral: this model
# carries no blessed figure and no path here computes one (engine untouched).
# ---------------------------------------------------------------------------

class NotificationKind(models.TextChoices):
    RECON_MISMATCH = 'RECON_MISMATCH', 'Reconciliation mismatch'
    RECON_HOLD_RELEASED = 'RECON_HOLD_RELEASED', 'Payout hold released'
    INGEST_CONSOLIDATED = 'INGEST_CONSOLIDATED', 'Business closure consolidated'
    INGEST_FAILED = 'INGEST_FAILED', 'Business closure upload failed'
    APPROVAL_ADVANCED = 'APPROVAL_ADVANCED', 'Approval advanced'
    APPROVAL_APPROVED = 'APPROVAL_APPROVED', 'Record approved'
    APPROVAL_REJECTED = 'APPROVAL_REJECTED', 'Record rejected'
    APPROVAL_SENT_BACK = 'APPROVAL_SENT_BACK', 'Record sent back'
    # DR-1 (RECON-SLA): a payout hold has been open past the configured
    # hold-aging SLA (recon_config.HOLD_SLA_DAYS) and was escalated. STAGED
    # only by the escalate_aged_holds sweep (seam (b): no dispatch path).
    RECON_HOLD_AGED = 'RECON_HOLD_AGED', 'Reconciliation hold aged past SLA'


class NotificationSeverity(models.TextChoices):
    INFO = 'INFO', 'Info'
    WARNING = 'WARNING', 'Warning'
    CRITICAL = 'CRITICAL', 'Critical'


class NotificationStatus(models.TextChoices):
    # STAGED is the ONLY state the platform writes today: an event captured for
    # the feed / send log, nothing dispatched (seam (b)). SENT / FAILED are the
    # dispatch-outcome states a FUTURE gated-sends sprint will write once a real
    # delivery path exists - declared here so the send log's status vocabulary
    # is single-sourced, never reached by current code (no false provenance).
    STAGED = 'STAGED', 'Staged'
    SENT = 'SENT', 'Sent'
    FAILED = 'FAILED', 'Failed'


class Notification(models.Model):
    """One platform notification (U-8). An emitter (recon / ingestion /
    approvals) creates it STAGED; the in-app feed + send log read these. NO
    dispatch path exists (seam (b)) - recipient_emails / recipient_hint state who
    a future send WOULD reach. read_at backs the feed's read/unread state: a
    platform-level acknowledgement (not per-user - the ops team shares one
    queue). Nothing here computes or stores a blessed money figure."""
    kind = models.CharField(max_length=40, choices=NotificationKind.choices)
    severity = models.CharField(
        max_length=12, choices=NotificationSeverity.choices,
        default=NotificationSeverity.INFO)
    status = models.CharField(
        max_length=12, choices=NotificationStatus.choices,
        default=NotificationStatus.STAGED)
    title = models.CharField(max_length=200)
    body = models.TextField(blank=True)
    # Provenance of the originating event (display only, e.g. entity_type
    # 'ReconciliationRun' + entity_id '3'). Mirrors the AuditLog idiom.
    entity_type = models.CharField(max_length=100, blank=True)
    entity_id = models.CharField(max_length=100, blank=True)
    # A money record the feed row deep-links to (the shared PayoutDrawer), when
    # the event concerns one. SET_NULL: deleting a record must not erase the
    # notification history.
    commission_record = models.ForeignKey(
        'CommissionRecord', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='notifications')
    # Who a dispatch WOULD reach (staged; never sent). emails = concrete
    # addresses; hint = a human audience label ('Finance', 'Next: Review step').
    recipient_emails = models.JSONField(default=list, blank=True)
    recipient_hint = models.CharField(max_length=200, blank=True)
    # Who triggered the originating event (None = system-initiated).
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='notifications')
    read_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at', '-id']
        indexes = [
            models.Index(fields=['status']),
            models.Index(fields=['kind']),
            models.Index(fields=['read_at']),
        ]

    @property
    def is_read(self):
        return self.read_at is not None

    def __str__(self):
        return '%s %s (%s)' % (self.created_at, self.kind, self.status)


# ---------------------------------------------------------------------------
# Vendor / Partner sync (DR-3) - staged vendor payloads vs the Partner master
# ---------------------------------------------------------------------------
# The real-data on-ramp: a vendor payload (the client's /api/vendors/list
# export - the A-1 sample is still OWED, so the FIELD MAPPING is PROVISIONAL
# and lives in core/vendor_sync.py, single source) is parsed + STAGED here and
# classified against the canonical Partner master. A HUMAN reviews; a
# Finance/Admin commit applies ONLY the additive, non-conflicting outcomes
# (create a NEW partner / fill a NULL partner_code / add a PartnerAlias). A
# changed code / gst / type / tds is a CONFLICT and is NEVER silently applied
# - partner identity steers rating, so NO SILENT WRONG PAYOUT extends to the
# partner master. FULL-CHAIN: these choice sets are single sources -
# vendor_sync.py, serializers, admin and the DR-3b review screen import them,
# never redeclare.


class VendorSyncBatchStatus(models.TextChoices):
    # DR-3 lifecycle: one staged vendor payload per batch.
    STAGED = 'STAGED', 'Staged / classified'
    COMMITTED = 'COMMITTED', 'Committed to the partner master'
    FAILED = 'FAILED', 'Failed (payload could not be parsed)'


class VendorRowStatus(models.TextChoices):
    # Per-row classification vs the canonical Partner master (DR-3). Every
    # non-clean row states WHY in `reason`; a CONFLICT or ERROR row is
    # surfaced and stays put at commit - never silently applied, updated,
    # or dropped (the ingestion staging discipline, applied to partners).
    NEW = 'NEW', 'New vendor (no matching partner)'
    MATCHED = 'MATCHED', 'Matches an existing partner'
    CONFLICT = 'CONFLICT', 'Conflicts with the partner master'
    ERROR = 'ERROR', 'Unusable row (missing / unrecognised field)'
    COMMITTED = 'COMMITTED', 'Committed (applied to the partner master)'


class VendorSyncBatch(models.Model):
    """One staged vendor-payload sync run (DR-3). Mirrors IngestionBatch:
    counts are DERIVED from the rows, never a stored drift-prone snapshot.
    Staging writes staging rows only; the COMMIT is the sensitive act when
    pointed at REAL vendor data (seam (c)) - Finance/Admin-gated
    (vendor_sync.VENDOR_COMMIT_ROLES) and audited."""
    source_label = models.CharField(
        max_length=200,
        help_text="Where the payload came from (e.g. 'file:vendors.json'; "
                  "a live /api/vendors/list pull once A-1 approves one).")
    original_filename = models.CharField(max_length=500, blank=True)
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True,
        blank=True, related_name='vendor_sync_batches')
    status = models.CharField(
        max_length=20, choices=VendorSyncBatchStatus.choices,
        default=VendorSyncBatchStatus.STAGED)
    notes = models.CharField(max_length=500, blank=True)
    committed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True,
        blank=True, related_name='vendor_sync_commits')
    committed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = 'vendor sync batches'

    def counts(self):
        """Per-status row counts + total, derived live from the staged rows
        (the review panel's numbers - always current, never stale)."""
        out = {s: 0 for s in VendorRowStatus.values}
        for row in (self.rows.values('status').order_by()
                    .annotate(n=models.Count('id'))):
            out[row['status']] = row['n']
        out['total'] = sum(out[s] for s in VendorRowStatus.values)
        return out

    def __str__(self):
        return 'vendor sync %s [%s]' % (self.pk, self.status)


class VendorRow(models.Model):
    """One staged vendor-payload entry (DR-3). Carries the RAW payload item
    (provenance - unknown keys survive the PROVISIONAL mapping verbatim), the
    parsed candidate fields, the classification outcome vs the Partner
    master, and - once committed - the Partner it created or matched. Every
    non-clean row states WHY in `reason`; an unrecognised enum token is an
    ERROR, never guessed into a member (the TRANSACTION_TYPES discipline)."""
    batch = models.ForeignKey(
        VendorSyncBatch, on_delete=models.CASCADE, related_name='rows')
    source_index = models.IntegerField(
        help_text='0-based position in the source payload list (for review '
                  'back-reference).')
    raw = models.JSONField(
        default=dict, blank=True,
        help_text='The raw payload item - full provenance; keys outside the '
                  'PROVISIONAL mapping are preserved here untouched.')
    vendor_code = models.CharField(max_length=50, blank=True)
    name = models.CharField(max_length=200, blank=True)
    partner_type = models.CharField(
        max_length=20, blank=True,
        help_text='Mapped PartnerType value; blank = not supplied (an '
                  'unrecognised token is an ERROR row, never a guess).')
    gst_registered = models.BooleanField(
        null=True, blank=True,
        help_text='Tri-state: NULL = not supplied by the payload.')
    tds_basis = models.CharField(
        max_length=20, blank=True,
        help_text='Mapped TdsBasis value; blank = not supplied.')
    email = models.CharField(max_length=254, blank=True)
    gstin = models.CharField(
        max_length=15, blank=True,
        help_text="The partner's GSTIN as the payload sends it. A token "
                  'that is not EXACTLY 15 chars (the statutory shape) is '
                  'NEVER stored - left blank = "not on record" + the row '
                  'NOTED at review (never stored malformed / truncated / '
                  'guessed; the raw item keeps the original). Commit sets '
                  'it on CREATE and additively fills a BLANK '
                  'Partner.gstin; a DIFFERING gstin is a CONFLICT, never '
                  'applied (s63 partner-load S-1).')
    # PARTNER-DOCS-SYNC-1: the two document fields, staged like the GSTIN.
    pan = models.CharField(
        max_length=10, blank=True,
        help_text="The partner's PAN, upper-cased. Anything not in the PAN "
                  'shape is NEVER stored - left blank + the row NOTED at '
                  'review. Commit sets it on CREATE and additively fills a '
                  'BLANK Partner.pan; a DIFFERING PAN is a CONFLICT.')
    registered_address = models.CharField(
        max_length=500, blank=True,
        help_text='The partner address on one line. Too long = left blank + '
                  'NOTED, never truncated. Commit sets it on CREATE and '
                  'additively fills a BLANK Partner.registered_address; a '
                  'different address is NOTED and left alone.')
    rm = models.CharField(max_length=200, blank=True)
    state = models.CharField(
        max_length=100, blank=True,
        help_text='Partner STATE as the vendor API sends it (a name, e.g. '
                  '"Maharashtra"); mapped to Partner.state_code (IndianState) '
                  'on commit when the partner has none - feeding the '
                  'place-of-supply / IGST split. Blank = not supplied. A name '
                  'not on the statutory list is kept here but leaves '
                  'state_code unset (never guessed - a wrong code flips the '
                  'payout advice CGST/SGST-vs-IGST split).')
    status = models.CharField(
        max_length=20, choices=VendorRowStatus.choices,
        default=VendorRowStatus.ERROR)
    reason = models.CharField(max_length=500, blank=True)
    commit_blocked_reason = models.CharField(
        max_length=300, blank=True,
        help_text='Non-empty = a NEW row the commit must SKIP (loudly), '
                  'e.g. required-for-create fields the payload did not '
                  'carry - awaiting the Partner Data sheet / A-1 schema.')
    match_basis = models.CharField(
        max_length=10, blank=True,
        help_text="How the match landed: 'code' (partner_code), 'name' "
                  "(canonical normalized_key) or 'alias'. Code is matched "
                  "FIRST (the stable backend key).")
    matched_partner = models.ForeignKey(
        Partner, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='vendor_rows',
        help_text='The matched (or, after commit of a NEW row, the created) '
                  'canonical Partner. SET_NULL: deleting a partner must not '
                  'erase the staged provenance.')
    diff = models.JSONField(
        default=dict, blank=True,
        help_text="CONFLICT: {field: {'current': x, 'vendor': y}} per "
                  "differing material field. MATCHED: {'proposals': "
                  "{'code_fill': ..., 'alias_add': ...}} - the ONLY changes "
                  "a commit may apply, both strictly additive.")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['batch', 'source_index']
        constraints = [
            models.UniqueConstraint(
                fields=['batch', 'source_index'],
                name='uniq_vendor_row_batch_index'),
        ]

    def __str__(self):
        return 'vendor row %s/%s [%s] %s' % (
            self.batch_id, self.source_index, self.status, self.name)
class LedgerPaymentStatus(models.TextChoices):
    # E5 accounting-ledger PAYMENT lifecycle (a recorded fact, never an
    # executed NEFT - seam (b) uncrossed). PARTIAL is a v1 single-status
    # tranche marker; multi-tranche rows are a later refinement. Single
    # source: the ledger service + serializer/dicts + admin + (later) the
    # mockup-gated screen import these; nothing redeclares them.
    PENDING = 'PENDING', 'Pending'
    PAID = 'PAID', 'Paid'
    PARTIAL = 'PARTIAL', 'Partially paid'


class TdsDepositStatus(models.TextChoices):
    # E5: whether the TDS we DEDUCTED has been deposited to the government.
    # NA = the batch carries no TDS to deposit.
    PENDING = 'PENDING', 'Pending'
    DEPOSITED = 'DEPOSITED', 'Deposited'
    NA = 'NA', 'Not applicable'


class GstDepositStatus(models.TextChoices):
    # E5: whether the GST-REGISTERED partner has deposited THEIR GST - a
    # compliance flag ops sets from the partner's filing. NA by construction
    # for a non-GST partner (a DB CheckConstraint on the snapshotted flag);
    # a GST partner AWAITS then DEPOSITS, never NA.
    NA = 'NA', 'Not applicable (non-GST partner)'
    AWAITING = 'AWAITING', 'Awaiting partner deposit'
    DEPOSITED = 'DEPOSITED', 'Deposited by partner'


# Payment statuses that assert a real paid figure: amount_paid MUST be present
# (never a fake 0). PENDING is exempt (nothing paid yet -> NULL amount). Single
# source: the ledgerentry_paid_amount_present CheckConstraint AND the ledger
# service import this; nothing redeclares the set (mirrors MONEY_REQUIRED_STATUSES).
LEDGER_PAID_STATUSES = (
    LedgerPaymentStatus.PAID,
    LedgerPaymentStatus.PARTIAL,
)


class PaymentLedgerEntry(models.Model):
    """E5 accounting ledger: one entry per PayoutBatch (the settlement unit).
    RECORDS what happened to a partner payout AFTER approval - was it paid, was
    the TDS we deducted deposited to the government, did the GST-registered
    partner deposit their GST - so finance has a defensible, auditable
    close-the-loop record. It RECORDS facts that happen ELSEWHERE: it computes
    NO commission (all money is READ from the batch at record time, never
    recomputed - engine.py untouched, seam (a)) and EXECUTES no payment (a
    manual 'mark paid' with a typed reference, never an NEFT - the Phase-2
    direct-payout epic stays seam (b)). Every mutating write -> an AuditLog row."""
    batch = models.OneToOneField(
        PayoutBatch, on_delete=models.PROTECT, related_name='ledger_entry')
    # Payment (recorded, never executed).
    payment_status = models.CharField(
        max_length=20, choices=LedgerPaymentStatus.choices,
        default=LedgerPaymentStatus.PENDING)
    amount_paid = models.DecimalField(
        max_digits=16, decimal_places=2, null=True, blank=True,
        help_text='NULL until a payment is recorded - never a fake 0. Present '
                  'once the status is PAID / PARTIAL (a DB CheckConstraint, '
                  'mirroring the GAP-S1c money-shape guard).')
    paid_on = models.DateField(null=True, blank=True)
    payment_reference = models.CharField(
        max_length=100, blank=True,
        help_text='The UTR / NEFT reference finance TYPES IN - recorded, never '
                  'generated by the platform (it executes no payment).')
    # TDS (we deduct + deposit to the government).
    tds_deposit_status = models.CharField(
        max_length=20, choices=TdsDepositStatus.choices,
        default=TdsDepositStatus.PENDING)
    tds_deposited_on = models.DateField(null=True, blank=True)
    tds_challan_ref = models.CharField(max_length=100, blank=True)
    # GST (the GST-registered partner deposits THEIRS - a compliance flag).
    gst_registered = models.BooleanField(
        help_text='Snapshotted from Partner.gst_registered at record time, so '
                  'the NA-only-for-non-GST rule is a LOCAL DB CheckConstraint '
                  '(a cross-relation check is impossible) and the compliance '
                  'basis is frozen as it stood when the entry was created.')
    gst_deposit_status = models.CharField(
        max_length=20, choices=GstDepositStatus.choices,
        default=GstDepositStatus.NA)
    gst_period = models.CharField(
        max_length=20, blank=True,
        help_text='The GST return period the partner deposited for (e.g. '
                  '2026-07); recorded, informational.')
    notes = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = 'payment ledger entries'
        constraints = [
            # amount_paid is asserted when the payment status claims money was
            # paid (PAID / PARTIAL) - never NULL, never a fake 0. PENDING is
            # exempt (nothing paid yet). Mirrors the CommissionRecord GAP-S1c
            # money-present guard (present-when-required).
            models.CheckConstraint(
                condition=(
                    ~models.Q(payment_status__in=LEDGER_PAID_STATUSES)
                    | models.Q(amount_paid__isnull=False)),
                name='ledgerentry_paid_amount_present'),
            # PAY-11 / AUD-P5-001: and the DATE, for exactly the same reason
            # one line above. A PAID row with no paid_on cannot be aged, so
            # the statutory clocks that start on the payment date - the TDS
            # deposit deadline and the GST return period - have no anchor to
            # count from. The date is not decoration on a payment record.
            models.CheckConstraint(
                condition=(
                    ~models.Q(payment_status__in=LEDGER_PAID_STATUSES)
                    | models.Q(paid_on__isnull=False)),
                name='ledgerentry_paid_date_present'),
            # NA-only-for-non-GST: gst_deposit_status is NA exactly when the
            # partner was non-GST at record time (the snapshotted flag), and is
            # a real compliance state (AWAITING / DEPOSITED) exactly when
            # GST-registered. A cross-relation check (entry -> batch -> partner)
            # is impossible in a CheckConstraint, so gst_registered is
            # snapshotted locally. Biconditional, machine-enforced.
            models.CheckConstraint(
                condition=(
                    (models.Q(gst_registered=False)
                     & models.Q(gst_deposit_status=GstDepositStatus.NA))
                    | (models.Q(gst_registered=True)
                       & ~models.Q(gst_deposit_status=GstDepositStatus.NA))),
                name='ledgerentry_gst_na_iff_non_gst'),
        ]

    def __str__(self):
        return 'ledger %s [pay=%s tds=%s gst=%s]' % (
            self.batch_id, self.payment_status, self.tds_deposit_status,
            self.gst_deposit_status)


# ---------------------------------------------------------------------------
# Document store (E2 - the first durable byte store; SPRINT_E2_PLAN.md)
# ---------------------------------------------------------------------------

class DocumentKind(models.TextChoices):
    # E2: what a stored Document IS - the two OUTBOUND artifacts frozen at
    # generate time, plus the one INBOUND artifact the platform accepts:
    # the partner-SIGNED copy of the payout advice (SIGNED-INVOICE-1, the
    # E3 enforcement point this member was reserved for - Tanish's demo
    # feedback 2026-09-21). E4 (KYC_*) adds members when its enforcement
    # point lands; declare what is produced, never a kind no code path can
    # create (no false surface). Single source: core.documents + the admin
    # import this, never redeclare.
    PAYOUT_ADVICE = 'PAYOUT_ADVICE', 'Payout advice'
    PARTNER_MIS = 'PARTNER_MIS', 'Partner MIS'
    PARTNER_INVOICE = 'PARTNER_INVOICE', 'Signed partner invoice'


class DocumentStorageBackend(models.TextChoices):
    # E2: WHERE a Document's bytes physically live. Selected per row so a mixed
    # store stays coherent and a later migration never strands old rows.
    #   DB         - Document.blob (Postgres bytea / SQLite BLOB). Durable on
    #                Render-free (ephemeral disk); the default.
    #   FILESYSTEM - default_storage at a content-addressed key; blob empty.
    # A future S3 value swaps default_storage via STORAGES - no model change.
    # Single source: core.documents reads settings.CONCORD_DOCUMENT_STORAGE
    # against these; nothing redeclares them.
    DB = 'DB', 'Database (bytea)'
    FILESYSTEM = 'FILESYSTEM', 'Local filesystem'


class Document(models.Model):
    """E2 durable document store: the FIRST model to persist real bytes.

    Holds a frozen artifact (today: the partner payout advice + partner MIS,
    rendered once at generate time) with its identity metadata (content type,
    byte size, sha256) and a per-row storage backend. RECORDS bytes; computes
    NO money and does not relate to engine.py (seam (a)). Storing an artifact is
    NOT dispatching it - there is no send path (seam (b)); all rows are
    synthetic/dev (seam (c)). Written only by the audited core.documents.store.

    Write-once: a stored artifact's bytes are frozen - save-as-update raises
    (mirrors AuditLog's append-only guard). A re-generate SUPERSEDES by deleting
    the batch's prior same-kind rows and storing fresh, so growth stays bounded
    (delete stays open for that + a future retention policy).
    """
    kind = models.CharField(max_length=30, choices=DocumentKind.choices)
    original_filename = models.CharField(max_length=500)
    content_type = models.CharField(
        max_length=120,
        help_text='The stored bytes MIME type (e.g. the xlsx content type).')
    byte_size = models.PositiveIntegerField()
    sha256 = models.CharField(
        max_length=64,
        help_text='Hex SHA-256 of the stored bytes - proves file identity in '
                  'the audit trail (the content hash the parse-and-discard '
                  'uploads never captured).')
    storage_backend = models.CharField(
        max_length=20, choices=DocumentStorageBackend.choices,
        default=DocumentStorageBackend.DB,
        help_text='WHERE these bytes live - recorded per row so a mixed store '
                  'stays coherent.')
    storage_key = models.CharField(
        max_length=500, blank=True,
        help_text='The default_storage key for a FILESYSTEM/S3 row; blank for a '
                  'DB row (the bytes are in `blob`).')
    blob = models.BinaryField(
        null=True, blank=True, editable=False,
        help_text='The raw bytes for a DB-backed row (Postgres bytea / SQLite '
                  'BLOB); NULL for a FILESYSTEM/S3 row.')
    # Provenance / linkage. SET_NULL so a stored document survives the deletion
    # of its owning batch / partner (the provenance rule the SET_NULL FKs use).
    payout_batch = models.ForeignKey(
        'PayoutBatch', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='documents')
    partner = models.ForeignKey(
        'Partner', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='documents')
    generated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        null=True, blank=True, related_name='generated_documents',
        help_text='NULL = system-generated (e.g. the seed).')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=['payout_batch', 'kind']),
        ]
        ordering = ['-id']
        constraints = [
            # Bytes are ALWAYS locatable: a DB row carries its blob; a
            # FILESYSTEM/S3 row carries a non-empty storage_key. Machine-
            # enforced (mirrors the ledger biconditional constraints).
            models.CheckConstraint(
                condition=(
                    (models.Q(storage_backend=DocumentStorageBackend.DB)
                     & models.Q(blob__isnull=False))
                    | (~models.Q(storage_backend=DocumentStorageBackend.DB)
                       & ~models.Q(storage_key=''))),
                name='document_bytes_locatable'),
        ]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise TypeError(
                'Document is write-once: a stored artifact cannot be modified '
                '(supersede by deleting + storing fresh).')
        kwargs.setdefault('force_insert', True)
        super().save(*args, **kwargs)

    def __str__(self):
        return 'document %s [%s] %s' % (self.pk, self.kind,
                                        self.original_filename)


class GridLoadStatus(models.TextChoices):
    # OPERABILITY-1 slice C: the lifecycle of ONE staged month load. Every
    # transition is an explicit, audited act by a human. The grid tables are
    # touched only at DRAFTED (grid_loader.persist_draft) and ACTIVATED
    # (grid_loader.activate_version) - the loader's own two acts, surfaced,
    # never changed. Single source: grid_month_load imports this; the
    # screen mirrors the labels.
    LINTED = 'LINTED', 'Linted - awaiting review'
    REFUSED = 'REFUSED', 'Refused by lint'
    DRAFTED = 'DRAFTED', 'Loaded as DRAFT - awaiting activation'
    ACTIVATED = 'ACTIVATED', 'Activated'
    ABANDONED = 'ABANDONED', 'Abandoned'


class GridLoadBatch(models.Model):
    """One staged 'load a month' act (OPERABILITY-1 slice C, s107 follow-on
    22). Pins the EXACT bytes that were linted (`book_blob` + `book_md5`) so
    the DRAFT step re-parses the same file the reviewer approved - never a
    re-upload - and keeps the lint report the reviewer saw. The SHAPE is
    declared code (grid_parse_specs.DECLARED_SHAPES); the PROVENANCE (file,
    md5, month, note, who did what when) is this row, and every version it
    persists names it in source_ref. Bytes live in the row on purpose: the
    hosted disk is ephemeral and a book is ~60 KB."""
    shape_code = models.CharField(max_length=32)
    shape_label = models.CharField(max_length=200)
    shape_fingerprint = models.CharField(
        max_length=32, blank=True,
        help_text='md5 of the declared shape as linted; the DRAFT step '
                  'refuses if the shape in code moved since the review.')
    slab = models.ForeignKey(
        PartnerSlab, on_delete=models.PROTECT, related_name='grid_loads',
        help_text='The slab the shape loads (declared on the shape, never '
                  'typed).')
    effective_month = models.DateField()
    original_filename = models.CharField(max_length=500, blank=True)
    book_md5 = models.CharField(max_length=32)
    book_size = models.IntegerField()
    book_blob = models.BinaryField(
        help_text='The exact workbook bytes that were linted; the DRAFT step '
                  're-parses these and refuses if their md5 moved.')
    note = models.CharField(
        max_length=500, blank=True,
        help_text="The operator's reason / sign-off reference; rides every "
                  "persisted version's source_ref.")
    status = models.CharField(
        max_length=20, choices=GridLoadStatus.choices)
    lint_report = models.JSONField(
        default=dict, blank=True,
        help_text='What the reviewer saw: book + per-block findings, stats, '
                  'the already-loaded keys and the membership carry check.')
    version_ids = models.JSONField(
        default=list, blank=True,
        help_text='RateGridVersion ids this batch persisted (DRAFT step).')
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True,
        blank=True, related_name='grid_loads_created')
    created_at = models.DateTimeField(auto_now_add=True)
    drafted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True,
        blank=True, related_name='grid_loads_drafted')
    drafted_at = models.DateTimeField(null=True, blank=True)
    activated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True,
        blank=True, related_name='grid_loads_activated')
    activated_at = models.DateTimeField(null=True, blank=True)
    closed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True,
        blank=True, related_name='grid_loads_closed')
    closed_at = models.DateTimeField(null=True, blank=True)
    close_reason = models.CharField(max_length=500, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = 'grid load batches'

    def __str__(self):
        return 'grid load %s %s/%s@%s [%s]' % (
            self.pk, self.shape_code, self.slab_id, self.effective_month,
            self.status)


class GridLoadBook(models.Model):
    """A FURTHER workbook of one grid load (VOLUME-GRIDS-1, 2026-12-15).
    Some grids are read from more than one file - the volume health grid's
    fresh rates are in the slab book, its portability and renewal rates in
    the volume health book - and the load pins every file it linted. The
    FIRST file stays on GridLoadBatch (book_blob / book_md5); files 2 and
    on are rows here, in the order the shape declares its parts. Same
    rules as the batch's own bytes: the DRAFT step re-parses exactly these
    and refuses a moved md5; a REFUSED or ABANDONED load keeps no bytes."""
    batch = models.ForeignKey(
        GridLoadBatch, on_delete=models.CASCADE, related_name='extra_books')
    part = models.PositiveSmallIntegerField(
        help_text='Position among the shape\'s files, from 2.')
    part_key = models.CharField(max_length=64)
    original_filename = models.CharField(max_length=500, blank=True)
    book_md5 = models.CharField(max_length=32)
    book_size = models.IntegerField()
    book_blob = models.BinaryField()

    class Meta:
        ordering = ['batch_id', 'part']
        constraints = [
            models.UniqueConstraint(fields=['batch', 'part'],
                                    name='grid_load_book_one_per_part'),
        ]

    def __str__(self):
        return 'grid load %s file %s' % (self.batch_id, self.part)


# ---------------------------------------------------------------------------
# GAP-S5a R1 (D-61): cancellations and recoveries - the data home the
# Recovery Amount Report and the recovery dashboard never had. The fact and
# its money consequence are TWO objects on purpose: a cancellation is
# immutable evidence (who told us, when, reference); a Recovery has a
# lifecycle. Every cancellation gets exactly one Recovery, so the report has
# one row per cancellation whatever happened to the money.
# FULL-CHAIN: both choice sets are single sources - serializers / the report
# / the dashboard / the future screen IMPORT them (PROPAGATION_MAP).
# ---------------------------------------------------------------------------

class CancellationSource(models.TextChoices):
    # WHO told us the policy was cancelled. What STARTS a recovery was never
    # answered by the client (D-35 remainder) and no file she has sent
    # carries a cancellation signal, so the source is STATED at recording,
    # never inferred from a column.
    INSURER_STATEMENT = 'INSURER_STATEMENT', 'Insurer statement'
    CLOSURE_SHEET = 'CLOSURE_SHEET', 'Closure sheet'
    PARTNER = 'PARTNER', 'Partner / customer'
    OTHER = 'OTHER', 'Other (stated in the note)'


class RecoveryStatus(models.TextChoices):
    # The record had NOT been paid when the cancellation arrived: it is HELD
    # out of every payout (core.cancellation_guard) and there is nothing to
    # recover. Money fields are NULL by constraint.
    NOTHING_PAID = 'NOTHING_PAID', 'Nothing paid - record held'
    # The record HAD been paid: the paid figures are copied here and the
    # recovery nets against the partner's next payout (R2, gated).
    OPEN = 'OPEN', 'Open - nets against the next payout'
    # R2: netted in a generated payout batch (applied_batch set).
    APPLIED = 'APPLIED', 'Applied in a payout'
    # D-35: recovered OUTSIDE a payout, Finance records the reference.
    RECOVERED_DIRECT = 'RECOVERED_DIRECT', 'Recovered directly'
    # Finance decided not to recover it; the note is the record.
    WRITTEN_OFF = 'WRITTEN_OFF', 'Written off'


class PolicyCancellation(models.Model):
    """The FACT that a policy was cancelled - one per policy, recorded by a
    human with the source stated, never edited (a wrong one is corrected
    through Finance on the Recovery, never by a second cancellation)."""
    policy = models.OneToOneField(
        Policy, on_delete=models.PROTECT, related_name='cancellation')
    commission_record = models.ForeignKey(
        CommissionRecord, on_delete=models.PROTECT, null=True, blank=True,
        related_name='cancellations',
        help_text='The record at recording time (NULL if the policy had no '
                  'record yet).')
    cancelled_on = models.DateField()
    source = models.CharField(max_length=24, choices=CancellationSource.choices)
    reference = models.CharField(
        max_length=200, blank=True,
        help_text='Statement / endorsement / cancellation reference.')
    note = models.CharField(max_length=500, blank=True)
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True,
        blank=True, related_name='cancellations_recorded')
    recorded_at = models.DateTimeField(auto_now_add=True)
    record_status_at_recording = models.CharField(max_length=20, blank=True)
    paid_at_recording = models.BooleanField(
        default=False,
        help_text='True when the record was in a non-DRAFT payout batch when '
                  'the cancellation was recorded - money had left.')
    insurer_recovered_amount = models.DecimalField(
        max_digits=14, decimal_places=2, null=True, blank=True,
        help_text='The INSURER leg (BRD: "amounts recovered by insurers"): '
                  'what the insurer took back from BeyondSure, STATED from '
                  'the statement when known, never derived. NULL = not '
                  'stated.')

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(source__in=[c for c, _l in
                                               CancellationSource.choices]),
                name='cancellation_source_valid'),
            models.CheckConstraint(
                condition=(models.Q(insurer_recovered_amount__isnull=True)
                           | models.Q(insurer_recovered_amount__gte=0)),
                name='cancellation_insurer_amount_nonnegative'),
        ]

    def __str__(self):
        return 'cancellation %s on %s' % (self.policy_id, self.cancelled_on)


class Recovery(models.Model):
    """What comes back after a cancellation. The PARTNER leg: the figures the
    platform PAID on the record, copied as stored at recording - never
    re-priced, never pro-rated (the only non-inventing reading of "go by the
    grid rule"). NULL when nothing had been paid."""
    cancellation = models.OneToOneField(
        PolicyCancellation, on_delete=models.PROTECT, related_name='recovery')
    partner = models.ForeignKey(
        Partner, on_delete=models.PROTECT, related_name='recoveries',
        help_text='Denormalised from the policy so R2 can find a partner\'s '
                  'open recoveries when it generates their next batch.')
    recovery_cycle = models.DateField(
        help_text='D-46: the first day of the month AFTER the cancellation - '
                  'the cycle this nets in.')
    status = models.CharField(
        max_length=20, choices=RecoveryStatus.choices,
        default=RecoveryStatus.OPEN)
    gross_referral = models.DecimalField(
        max_digits=14, decimal_places=2, null=True, blank=True)
    gst_amount = models.DecimalField(
        max_digits=14, decimal_places=2, null=True, blank=True)
    tds_amount = models.DecimalField(
        max_digits=14, decimal_places=2, null=True, blank=True)
    net_payable = models.DecimalField(
        max_digits=14, decimal_places=2, null=True, blank=True,
        help_text='The net the partner was paid on this record, as stored. '
                  'What comes back.')
    cycles_carried = models.IntegerField(
        default=0,
        help_text='R2: cycles this recovery could not be netted because the '
                  'partner had no payable business (D-35: two in a row -> '
                  'recovered directly).')
    applied_batch = models.ForeignKey(
        PayoutBatch, on_delete=models.PROTECT, null=True, blank=True,
        related_name='recoveries_applied')
    settled_on = models.DateField(null=True, blank=True)
    settled_reference = models.CharField(max_length=200, blank=True)
    settled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True,
        blank=True, related_name='recoveries_settled')
    settled_note = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = 'recoveries'
        constraints = [
            models.CheckConstraint(
                condition=models.Q(status__in=[c for c, _l in
                                               RecoveryStatus.choices]),
                name='recovery_status_valid'),
            # NOTHING_PAID carries no money; every other state carries the
            # paid net (the GAP-S1c / GAP-S5b shape: a state that asserts
            # money must carry it, one that does not may not).
            models.CheckConstraint(
                condition=(
                    (models.Q(status=RecoveryStatus.NOTHING_PAID)
                     & models.Q(net_payable__isnull=True))
                    | (~models.Q(status=RecoveryStatus.NOTHING_PAID)
                       & models.Q(net_payable__isnull=False))),
                name='recovery_money_matches_status'),
            # A direct recovery is a payment fact: reference + date, always.
            models.CheckConstraint(
                condition=(
                    ~models.Q(status=RecoveryStatus.RECOVERED_DIRECT)
                    | (models.Q(settled_on__isnull=False)
                       & ~models.Q(settled_reference=''))),
                name='recovery_direct_has_reference_and_date'),
            # A write-off carries its reason.
            models.CheckConstraint(
                condition=(~models.Q(status=RecoveryStatus.WRITTEN_OFF)
                           | ~models.Q(settled_note='')),
                name='recovery_written_off_has_note'),
        ]

    def __str__(self):
        return 'recovery %s [%s] %s' % (self.pk, self.status,
                                        self.recovery_cycle)


# ---------------------------------------------------------------------------
# ADJ-1 (D-39): partner adjustments - an amount owed to a partner that
# belongs to NO policy row. Single-source choice sets; every downstream
# surface imports them (docs/PROPAGATION_MAP.md).
# ---------------------------------------------------------------------------

class TicketStatus(models.TextChoices):
    # PARTNER-PORTAL-1: a partner's adjustment REQUEST lifecycle. A ticket
    # asks in words; it never edits money - ops answers it, and an amount
    # actually owed rides the audited AdjustmentEntry chain as ever.
    OPEN = 'OPEN', 'Open'
    RESOLVED = 'RESOLVED', 'Resolved'
    DECLINED = 'DECLINED', 'Declined'


class AdjustmentTicket(models.Model):
    """PARTNER-PORTAL-1: a partner's own adjustment request, raised from
    the portal. Ops reads it on the Adjustments screen and ANSWERS it in
    words (audited); the answer moves no money. Written only by the
    core.portal service."""
    partner = models.ForeignKey(
        Partner, on_delete=models.PROTECT, related_name='adjustment_tickets')
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        related_name='adjustment_tickets')
    subject = models.CharField(max_length=200)
    body = models.CharField(
        max_length=1000,
        help_text='The partner\'s own words - what happened and what they '
                  'believe is owed or wrong.')
    linked_policy_no = models.CharField(max_length=100, blank=True, default='')
    status = models.CharField(
        max_length=20, choices=TicketStatus.choices,
        default=TicketStatus.OPEN)
    resolution_note = models.CharField(
        max_length=500, blank=True, default='',
        help_text='The answer the partner reads verbatim; required the '
                  'moment the ticket leaves OPEN (DB constraint).')
    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True,
        blank=True, related_name='resolved_adjustment_tickets')
    resolved_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-id']
        constraints = [
            models.CheckConstraint(
                condition=models.Q(status__in=TicketStatus.values),
                name='ticket_status_valid'),
            # An answered ticket CARRIES its answer and its answerer; an
            # open one carries neither. Biconditional, machine-enforced.
            models.CheckConstraint(
                condition=(
                    models.Q(status='OPEN', resolution_note='',
                             resolved_by__isnull=True,
                             resolved_at__isnull=True)
                    | (~models.Q(status='OPEN')
                       & ~models.Q(resolution_note='')
                       & models.Q(resolved_by__isnull=False,
                                  resolved_at__isnull=False))),
                name='ticket_resolution_biconditional'),
        ]

    def __str__(self):
        return 'Ticket %s (%s) - %s' % (self.pk, self.status, self.subject)


class AdjustmentKind(models.TextChoices):
    REWARD = 'REWARD', 'Reward'
    CORRECTION = 'CORRECTION', 'Correction'
    OTHER = 'OTHER', 'Other'
    # REL-1: the held half of a renewal-only partner's referral, released
    # by Finance. Written ONLY by core.hold_release.release - never offered
    # on the raise form (adjustments.RAISABLE_KINDS leaves it out).
    HOLD_RELEASE = 'HOLD_RELEASE', 'Renewal hold release'


class AdjustmentStatus(models.TextChoices):
    DRAFT = 'DRAFT', 'Draft'
    IN_CHAIN = 'IN_CHAIN', 'In chain'
    RELEASED = 'RELEASED', 'Released'
    REJECTED = 'REJECTED', 'Rejected'
    ARCHIVED = 'ARCHIVED', 'Archived'


class AdjustmentEntry(models.Model):
    """One adjustment = one amount owed to a partner outside any policy row
    (D-39: "make provision for such cases to add the amount later"). The
    ex-GST GROSS is what finance enters - the "Gross Referral fee" of their
    own sheet; GST, the final referral, TDS and the net are DERIVED by the
    blessed back-half through calc_runs.adjustment_figures and stored with
    their percentages as snapshots, so the figure is explainable as it
    stood. Approval runs the SAME chain as a commission record
    (APPROVAL_CHAIN; AdjustmentDecision rows). Every write is audited by the
    core.adjustments service, the only writer."""
    cycle_month = models.DateField(
        help_text='The payout cycle the adjustment belongs to (first of month).')
    partner = models.ForeignKey(
        Partner, on_delete=models.PROTECT, related_name='adjustments')
    kind = models.CharField(max_length=20, choices=AdjustmentKind.choices)
    gross_amount = models.DecimalField(
        max_digits=14, decimal_places=2,
        help_text='The ex-GST gross referral finance enters (rupees and '
                  'paise). Positive; a DB CheckConstraint enforces it.')
    # Derived figures + the snapshots they were derived with (never typed).
    gst_registered = models.BooleanField(
        help_text='Snapshot of Partner.gst_registered at derivation time.')
    # The percentages at CalcConfig.value's own precision (7, 4), so the
    # snapshot IS the value applied and submit's exact re-derivation holds
    # for a config like 18.125 (refuter, s109 follow-on 4).
    gst_pct = models.DecimalField(max_digits=7, decimal_places=4)
    gst_amount = models.DecimalField(max_digits=14, decimal_places=2)
    final_referral = models.DecimalField(max_digits=14, decimal_places=2)
    tds_basis = models.CharField(max_length=20, choices=TdsBasis.choices)
    tds_pct = models.DecimalField(max_digits=7, decimal_places=4)
    tds_amount = models.DecimalField(max_digits=14, decimal_places=2)
    net_payable = models.DecimalField(max_digits=14, decimal_places=2)
    linked_policy = models.ForeignKey(
        Policy, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='adjustments',
        help_text='Informational: set only on an exact policy-number match; '
                  'the typed number below is what is kept.')
    linked_policy_no = models.CharField(max_length=100, blank=True, default='')
    reason = models.CharField(
        max_length=500,
        help_text='Why this amount is owed - required, never blank (DB '
                  'CheckConstraint).')
    evidence_ref = models.CharField(max_length=200, blank=True, default='')
    status = models.CharField(
        max_length=20, choices=AdjustmentStatus.choices,
        default=AdjustmentStatus.DRAFT)
    current_step = models.CharField(
        max_length=20, choices=ApprovalStep.choices, blank=True, default='',
        help_text='The chain step awaiting a signature while IN_CHAIN; blank '
                  'otherwise.')
    raised_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name='adjustments_raised')
    # ADJ-1 build note 4: the payout batch this RELEASED entry was printed
    # on and footed into (invoices.generate_batch links it through
    # adjustment_lines.apply_to_batch; a re-generate unlinks and re-selects).
    # NULL = released but not yet on a generated payout - it prints on the
    # partner's next one on or after its cycle. PROTECT: a batch that
    # carries an adjustment line cannot vanish under it (the recoveries
    # precedent, Recovery.applied_batch).
    payout_batch = models.ForeignKey(
        PayoutBatch, on_delete=models.PROTECT, null=True, blank=True,
        related_name='adjustments_printed',
        help_text='The generated payout batch whose advice prints this '
                  'released entry as its own line (ADJ-1 build note 4). '
                  'Set only by invoices.generate_batch.')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = 'adjustment entries'
        ordering = ['-created_at', '-pk']
        indexes = [models.Index(fields=['cycle_month', 'status'])]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(gross_amount__gt=0),
                name='adjustment_gross_positive'),
            models.CheckConstraint(
                condition=~models.Q(reason=''),
                name='adjustment_reason_present'),
            models.CheckConstraint(
                condition=models.Q(status__in=AdjustmentStatus.values),
                name='adjustment_status_valid'),
            # IN_CHAIN carries the step it waits at; every other status is
            # blank - the two never disagree at the DB.
            models.CheckConstraint(
                condition=(
                    (models.Q(status='IN_CHAIN') & ~models.Q(current_step=''))
                    | (~models.Q(status='IN_CHAIN') & models.Q(current_step=''))),
                name='adjustment_step_iff_in_chain'),
            # A batch link is a fact about RELEASED money only: an entry in
            # any other state names no payout batch (build note 4; the DB
            # repeats what invoices.generate_batch selects on).
            models.CheckConstraint(
                condition=(models.Q(payout_batch__isnull=True)
                           | models.Q(status='RELEASED')),
                name='adjustment_batch_only_when_released'),
        ]

    def __str__(self):
        return 'adjustment %s [%s] %s %s' % (
            self.pk, self.status, self.partner_id, self.net_payable)


class AdjustmentDecision(models.Model):
    """One signature on one adjustment at one chain step (APPROVE / REJECT
    only - no edit and no send-back on an adjustment: a wrong amount is
    rejected and raised again). The latest APPROVE at the prior step is the
    same-actor guard's governing row (adjustments._governing_prior)."""
    entry = models.ForeignKey(
        AdjustmentEntry, on_delete=models.CASCADE, related_name='decisions')
    step = models.CharField(max_length=20, choices=ApprovalStep.choices)
    decision = models.CharField(
        max_length=20, choices=ApprovalDecision.choices)
    decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name='adjustment_decisions')
    note = models.CharField(max_length=500, blank=True, default='')
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['timestamp', 'pk']
        constraints = [
            models.CheckConstraint(
                condition=models.Q(decision__in=['APPROVE', 'REJECT']),
                name='adjustmentdecision_approve_or_reject'),
        ]


# ---------------------------------------------------------------------------
# GRID-API-1 (2026-12-14): the commission-estimate API for the Beyond
# platform. A server-to-server key, never a staff login and never sent to a
# browser. The key itself is shown ONCE at creation and only its SHA-256
# lives here (a 256-bit random key needs no slow hash). Pricing writes
# nothing; the only rows this feature writes are the per-day counters below.
# ---------------------------------------------------------------------------

class ApiClient(models.Model):
    """One outside system allowed to ask for commission estimates."""
    name = models.CharField(max_length=100, unique=True)
    key_prefix = models.CharField(
        max_length=16,
        help_text='The first characters of the key, shown so an admin can '
                  'tell keys apart. Not enough to use the key.')
    key_hash = models.CharField(
        max_length=64, unique=True,
        help_text='SHA-256 hex of the key. The key is never stored.')
    is_active = models.BooleanField(default=True)
    rate_limit_per_min = models.PositiveIntegerField(default=120)
    include_detail = models.BooleanField(
        default=False,
        help_text='When set, a NOT_AVAILABLE answer also carries the '
                  "engine's own reason text. For integration testing; the "
                  'text is internal wording, not for a partner screen.')
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.PROTECT, related_name='api_clients_created')
    created_at = models.DateTimeField(auto_now_add=True)
    revoked_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.PROTECT, related_name='api_clients_revoked')
    revoked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return '%s [%s]' % (self.name,
                            'active' if self.is_active else 'revoked')


class ApiUsageDay(models.Model):
    """Calls and quotes one API client made on one day. Counters only: no
    request body, no partner, no premium is ever stored."""
    client = models.ForeignKey(
        ApiClient, on_delete=models.CASCADE, related_name='usage_days')
    day = models.DateField()
    calls = models.PositiveIntegerField(default=0)
    quotes_ok = models.PositiveIntegerField(default=0)
    quotes_not_available = models.PositiveIntegerField(default=0)
    quotes_invalid = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['-day']
        constraints = [
            models.UniqueConstraint(
                fields=['client', 'day'], name='uniq_api_usage_client_day'),
        ]

    def __str__(self):
        return '%s %s: %d calls' % (self.client_id, self.day, self.calls)


# ---------------------------------------------------------------------------
# HIER-1: the partner's own team and the split of its commission down it.
# BRD v1.0 (2026-11-19), D-92, D-93. BeyondSure pays the PARTNER only; the
# split is worked out and reported, never paid by Concord. Nothing here is
# read by the engine: a split problem holds the split, never the payout.
# ---------------------------------------------------------------------------

class SplitModel(models.TextChoices):
    GENERIC = 'GENERIC', 'One rule for the partner'
    XLNC = 'XLNC', 'A rule per insurer and product'


class SplitUnfilledTo(models.TextChoices):
    """Who gets a level's share when no one in the seller's chain sits at
    that level. Stated on every rule - never assumed."""
    PARTNER = 'PARTNER', 'The partner keeps it'
    SELLER = 'SELLER', 'The member who sold the policy gets it'


class SplitRuleStatus(models.TextChoices):
    DRAFT = 'DRAFT', 'Draft'
    SUBMITTED = 'SUBMITTED', 'Waiting for approval'
    APPROVED = 'APPROVED', 'Approved'
    REJECTED = 'REJECTED', 'Rejected'
    SUPERSEDED = 'SUPERSEDED', 'Replaced'


class SplitStatus(models.TextChoices):
    ESTIMATED = 'ESTIMATED', 'Estimated'
    FINAL = 'FINAL', 'Final'
    HOLD = 'HOLD', 'On hold'
    CANCELLED = 'CANCELLED', 'Policy cancelled'
    REVERSED = 'REVERSED', 'Reversed'


class SplitHoldCode(models.TextChoices):
    NO_SELLER = 'NO_SELLER', 'No seller code on the policy'
    SELLER_UNKNOWN = 'SELLER_UNKNOWN', 'Seller code is not on the team list'
    SELLER_INACTIVE = ('SELLER_INACTIVE',
                       'Seller was not active on the policy date')
    BROKEN_CHAIN = ('BROKEN_CHAIN',
                    'Someone above the seller was not active on the '
                    'policy date')
    NO_RULE = 'NO_RULE', 'No approved split rule covers this policy'
    NO_DATE = 'NO_DATE', 'The policy has no issue date'
    REVERSAL_MISMATCH = ('REVERSAL_MISMATCH',
                         'The recovery is not the full commission')


class SplitLineKind(models.TextChoices):
    SHARE = 'SHARE', 'Level share'
    UNFILLED = 'UNFILLED', 'Share of a level with no one in the chain'
    ROUNDING = 'ROUNDING', 'Rounding remainder'
    REVERSAL = 'REVERSAL', 'Reversal'


class HierarchySetup(models.Model):
    """One per partner that splits its commission: which model it uses."""
    partner = models.OneToOneField(
        Partner, on_delete=models.PROTECT, related_name='hierarchy_setup')
    split_model = models.CharField(
        max_length=20, choices=SplitModel.choices)
    default_partner_share_pct = models.DecimalField(
        max_digits=7, decimal_places=4,
        help_text='The share a NEW draft rule starts the partner on (D-93: '
                  '30). A starting point only - a rule states its own.')
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(
        'User', on_delete=models.PROTECT, null=True, blank=True,
        related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return '%s: %s' % (self.partner.name, self.split_model)


class HierarchyMember(models.Model):
    """A person in a partner's team. Who they report to and at what level
    is DATED and lives on MemberPlacement."""
    partner = models.ForeignKey(
        Partner, on_delete=models.PROTECT, related_name='hierarchy_members')
    code = models.CharField(
        max_length=60, help_text='The member code, as the partner writes it.')
    code_key = models.CharField(
        max_length=60, help_text='The code upper-cased and trimmed: the '
                                 'match key for the seller code on a policy.')
    name = models.CharField(max_length=200)
    designation = models.CharField(max_length=100, blank=True)
    email = models.CharField(max_length=254, blank=True)
    mobile = models.CharField(max_length=20, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['partner_id', 'code_key']
        constraints = [
            models.UniqueConstraint(
                fields=['partner', 'code_key'],
                name='hier_member_code_unique_per_partner'),
        ]

    def __str__(self):
        return '%s %s' % (self.code, self.name)


class MemberPlacement(models.Model):
    """Where a member sits from a date: parent and level. A member is
    active on a day when a placement covers it. effective_to is the first
    day NOT covered; NULL = still running."""
    member = models.ForeignKey(
        HierarchyMember, on_delete=models.PROTECT, related_name='placements')
    parent = models.ForeignKey(
        HierarchyMember, on_delete=models.PROTECT, null=True, blank=True,
        related_name='child_placements',
        help_text='NULL = reports straight to the partner.')
    level = models.PositiveIntegerField(
        help_text='1 = directly under the partner. A child is always at a '
                  'higher number than its parent.')
    effective_from = models.DateField()
    effective_to = models.DateField(null=True, blank=True)
    created_by = models.ForeignKey(
        'User', on_delete=models.PROTECT, null=True, blank=True,
        related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['member_id', 'effective_from']
        constraints = [
            models.CheckConstraint(
                condition=models.Q(level__gte=1),
                name='hier_placement_level_at_least_1'),
        ]

    def __str__(self):
        return '%s L%s from %s' % (self.member_id, self.level,
                                   self.effective_from)


class SplitRule(models.Model):
    """One dated version of how a partner's commission divides by level.
    insurer + product empty = the partner-wide rule. Versioned: an approved
    rule is never edited, a change is a new version."""
    partner = models.ForeignKey(
        Partner, on_delete=models.PROTECT, related_name='split_rules')
    insurer = models.ForeignKey(
        'Insurer', on_delete=models.PROTECT, null=True, blank=True,
        related_name='+')
    product = models.CharField(
        max_length=20, choices=ProductLine.choices, blank=True)
    effective_from = models.DateField()
    version_no = models.PositiveIntegerField()
    status = models.CharField(
        max_length=20, choices=SplitRuleStatus.choices,
        default=SplitRuleStatus.DRAFT)
    unfilled_to = models.CharField(
        max_length=20, choices=SplitUnfilledTo.choices)
    note = models.CharField(max_length=500, blank=True)
    created_by = models.ForeignKey(
        'User', on_delete=models.PROTECT, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)
    submitted_by = models.ForeignKey(
        'User', on_delete=models.PROTECT, null=True, blank=True,
        related_name='+')
    submitted_at = models.DateTimeField(null=True, blank=True)
    decided_by = models.ForeignKey(
        'User', on_delete=models.PROTECT, null=True, blank=True,
        related_name='+')
    decided_at = models.DateTimeField(null=True, blank=True)
    decision_note = models.CharField(max_length=500, blank=True)

    class Meta:
        ordering = ['partner_id', '-effective_from', '-version_no']

    def __str__(self):
        return 'rule %s v%s (%s)' % (self.partner_id, self.version_no,
                                     self.status)


class SplitRuleLine(models.Model):
    """One level's share of the partner's commission. Level 0 is the
    partner itself. The lines of a rule add up to exactly 100."""
    rule = models.ForeignKey(
        SplitRule, on_delete=models.CASCADE, related_name='lines')
    level = models.PositiveIntegerField()
    share_pct = models.DecimalField(max_digits=7, decimal_places=4)

    class Meta:
        ordering = ['rule_id', 'level']
        constraints = [
            models.UniqueConstraint(
                fields=['rule', 'level'],
                name='split_rule_line_one_per_level'),
        ]


class PolicySplit(models.Model):
    """The split of ONE commission record. base_amount is the record's
    commission before GST and TDS (gross_referral, D-92) as read when the
    split was worked out."""
    commission_record = models.OneToOneField(
        CommissionRecord, on_delete=models.PROTECT, related_name='split')
    partner = models.ForeignKey(
        Partner, on_delete=models.PROTECT, related_name='policy_splits')
    cycle_month = models.DateField()
    status = models.CharField(max_length=20, choices=SplitStatus.choices)
    hold_code = models.CharField(
        max_length=30, choices=SplitHoldCode.choices, blank=True)
    hold_detail = models.CharField(max_length=300, blank=True)
    base_amount = models.DecimalField(
        max_digits=14, decimal_places=2, null=True, blank=True)
    rule = models.ForeignKey(
        SplitRule, on_delete=models.PROTECT, null=True, blank=True,
        related_name='splits')
    seller = models.ForeignKey(
        HierarchyMember, on_delete=models.PROTECT, null=True, blank=True,
        related_name='sold_splits')
    seller_code = models.CharField(max_length=60, blank=True)
    chain_as_of = models.DateField(null=True, blank=True)
    chain_frozen_at = models.DateTimeField(null=True, blank=True)
    computed_at = models.DateTimeField(auto_now=True)
    finalized_at = models.DateTimeField(null=True, blank=True)
    reversed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['partner_id', 'cycle_month', 'pk']

    def __str__(self):
        return 'split of record %s (%s)' % (self.commission_record_id,
                                            self.status)


class SplitChainMember(models.Model):
    """The seller's chain as it stood on the policy date, kept on the
    split the first time it is read: a later team change moves no old
    money."""
    split = models.ForeignKey(
        PolicySplit, on_delete=models.CASCADE, related_name='chain')
    member = models.ForeignKey(
        HierarchyMember, on_delete=models.PROTECT, related_name='chain_links')
    level = models.PositiveIntegerField()

    class Meta:
        ordering = ['split_id', 'level']
        constraints = [
            models.UniqueConstraint(
                fields=['split', 'member'],
                name='split_chain_member_once'),
        ]


class SplitLine(models.Model):
    """One amount of one split. member NULL = the partner's own line.
    cycle_month is the cycle the line counts in: the policy's cycle, or the
    recovery cycle for a reversal."""
    split = models.ForeignKey(
        PolicySplit, on_delete=models.CASCADE, related_name='lines')
    member = models.ForeignKey(
        HierarchyMember, on_delete=models.PROTECT, null=True, blank=True,
        related_name='split_lines')
    level = models.PositiveIntegerField()
    share_pct = models.DecimalField(max_digits=7, decimal_places=4)
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    kind = models.CharField(max_length=20, choices=SplitLineKind.choices)
    cycle_month = models.DateField()
    reverses = models.ForeignKey(
        'self', on_delete=models.PROTECT, null=True, blank=True,
        related_name='reversals')

    class Meta:
        ordering = ['split_id', 'kind', 'level', 'pk']


class VolumeConfig(models.Model):
    """VOLUME-GRIDS-1: one versioned, audited volume-grid threshold (a slab's
    rupee floor, a book-mix share, the fresh mix). Mirrors ReconConfig's
    effective-dated, append-only shape. Read ONLY by core.volume_slabs.

    Unlike ReconConfig there is NO code default: these decide which rate a
    volume partner is paid, so an unset key leaves the slab unknown and the
    policy HOLDS. The values come from the client's slab books and are set
    by Finance / Admin on the Volume Slabs screen, never seeded by code."""
    key = models.CharField(max_length=40, choices=VolumeConfigKey.choices)
    value = models.DecimalField(max_digits=14, decimal_places=4)
    effective_month = models.DateField(
        help_text='First day of the month this value takes effect.')
    is_archived = models.BooleanField(default=False)
    note = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['key', '-effective_month', '-id']

    def save(self, *args, **kwargs):
        require_first_of_month(self.effective_month, 'VolumeConfig')
        super().save(*args, **kwargs)

    def __str__(self):
        return '%s=%s @%s' % (self.key, self.value, self.effective_month)
