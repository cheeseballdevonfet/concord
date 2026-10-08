"""ADJ-1 (D-39, s109 follow-on 4, 2026-09-14): partner ADJUSTMENTS - an
amount owed to a partner that belongs to NO policy row in the cycle.

Pooja, 2026-08-26 item 4, verbatim: "There are additional adjustment amounts
for the previous policy, Reward. make provision for such cases to add the
amount later." Her July sheet carries three such rows at its foot (segment
"Adjustment"): one names a partner, a rate and a full fee breakdown but no
policy number; one names a partner and only a net payable; one names a
partner and nothing else. They stay ERROR at staging (no policy number) -
loud, and right: this module is the provision, entered by hand.

WHAT AN ENTRY IS. One AdjustmentEntry per amount: who raised it, when, why,
for which partner, optionally against which earlier policy, with the SAME
GST / TDS treatment as a commission figure - derived, never typed - and the
SAME approval chain (Operations check -> Review -> Approve -> Finance
release; one distinct person per consecutive step; the raiser never signs
the final step). Every write is an AuditLog row.

THE MONEY, AND THE SEAMS.
- The figures come from ONE place: `calc_runs.adjustment_figures`, the
  production run site, which calls the blessed engine's pure back-half
  (`engine.compute_from_gross`) on the ex-GST gross finance gives, with the
  GST % and TDS % that are CONFIG effective for the cycle. This module never
  imports engine.py (seam (a): calc_runs is the only importer) and never
  re-derives a formula; the amount finance enters is the ex-GST GROSS
  referral - the "Gross Referral fee" column of her own sheet - and GST,
  the final referral, TDS and the net follow from it exactly as a policy's
  would. Round-at-end (D-06) is the engine's, not ours.
- RELEASE IS GATED ON THE ADVICE. A Released entry is money the payout
  advice prints as ITS OWN line ('Adjustment - <kind>', advice_line_label)
  and foots into the batch's amount payable - invoices.py does that since
  build note 4 (s109 follow-on 7), so ADVICE_PRINTS_ADJUSTMENTS is True and
  the final step signs. The gate stays a named constant: were the line ever
  removed, one flip closes release again and the final step refuses by
  name (the PAY-12 pattern: the last machine-checkable moment before money
  leaves is where the gate is).
- WHERE IT PRINTS (core.adjustment_lines, engine-free; re-exported here). A
  released entry with no payout_batch yet prints on the partner's NEXT
  generated payout on or after its own cycle (select_for - the recoveries
  R2 shape, so a release that misses its own cycle's batch carries instead
  of stranding): invoices.generate_batch links it (apply_to_batch, row-
  locked) and FOOTS its stored gross / GST / TDS / net into the batch's
  four totals - an adjustment IS additional referral fee, so its GST and
  TDS are inside the document's GST and TDS and the ledger's TDS due, its
  gross is taxable value, its net is inside the net payable (the batch also
  records the adjustments' net as total_adjustments, informational); a
  re-generate unlinks and re-selects (unapply_from_batch); a release that
  lands AFTER a batch was footed is DRIFT on that batch (unapplied_for),
  surfaced and refused at staging while a re-generate is still possible -
  past that (sent / paid / settled) it CARRIES to the next payout.
- Nothing here sends anything (seam (b)); nothing here executes a payment.

ROLES (single source Role; the step map is approvals.STEP_ROLE_POLICY):
raise / edit a draft = Operations, Finance, Admin; SUBMIT = the raiser
alone (submitting IS their Operations-check signature - the s109 follow-on 4
refuters showed that letting Finance / Admin submit someone else's draft
put the SUBMITTER's name on the first signature and freed the raiser to
sign Review on their own entry); after submission the raiser signs NOTHING
- not Review, not Approve, not Release; every other step = the step's role
per the chain policy (Admin universal as a ROLE, never as an identity
bypass); archive = Admin.
"""
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from django.db import transaction
from django.db.models import Q, Sum

from core import adjustment_lines, approvals, calc_runs, models
# Build note 4: where a RELEASED entry prints lives in the engine-free
# adjustment_lines module (the payout builders import THAT); the names are
# re-exported here so the adjustments API stays one.
from core.adjustment_lines import (  # noqa: F401 - re-exported
    LINE_AUDIT_ACTIONS, adjustments_total, advice_line_label, applied_by_batch,
    applied_on, apply_to_batch, lock_for, open_by_partner, select_for,
    unapplied_for, unapply_from_batch)
from core.models import (AdjustmentKind, AdjustmentStatus, ApprovalDecision,
                         ApprovalStep, Role)

APPROVAL_CHAIN = models.APPROVAL_CHAIN

# Who may RAISE (create / edit / submit a draft). Finance raises too - the
# three July rows came from finance's own sheet.
ADJUSTMENT_RAISE_ROLES = (Role.OPERATIONS, Role.FINANCE, Role.ADMIN)
ADJUSTMENT_ARCHIVE_ROLES = (Role.ADMIN,)

# Every AuditLog action this module writes - the single source the audit.py
# SCOPE docstring is pinned against (tests_audit_coverage), the recoveries
# precedent. The last two are written on behalf of invoices.generate_batch.
ADJUSTMENT_AUDIT_ACTIONS = ('adjustment_created', 'adjustment_updated',
                            'adjustment_submitted', 'adjustment_decided',
                            'adjustment_archived') + LINE_AUDIT_ACTIONS

# The release gate (module docstring). OPEN since s109 follow-on 7: invoices
# prints a Released entry as its own advice line and foots it into the batch
# (tests_invoices.AdjustmentLineTests is the proof, red-proved). Set False
# and the final step refuses by name again - that mechanism is still tested
# under a patch, so the gate cannot rot into a comment.
ADVICE_PRINTS_ADJUSTMENTS = True

# Per-entry ceiling (spec section 9): a larger amount is split or escalated,
# never typed in one go. Not a money RULE - a fat-finger guard.
PER_ENTRY_LIMIT = Decimal('1000000.00')
REASON_MIN, REASON_MAX = 10, 500
EVIDENCE_MAX = 200
POLICY_NO_MAX = 100          # AdjustmentEntry.linked_policy_no.max_length
NOTE_MIN_ON_REJECT = 10
NOTE_MAX = 500               # AdjustmentDecision.note.max_length
PAISE = Decimal('0.01')


class AdjustmentError(ValueError):
    """A refused adjustment write - the message says exactly why."""


class NotAuthorized(AdjustmentError):
    """The actor's role or identity may not perform this action."""


def can_raise(user):
    return bool(user) and getattr(user, 'role', None) in ADJUSTMENT_RAISE_ROLES


def can_archive(user):
    return bool(user) and getattr(user, 'role', None) in ADJUSTMENT_ARCHIVE_ROLES


# ---------------------------------------------------------------------------
# Validation (LOUD at entry; the DB constraints are the backstop)
# ---------------------------------------------------------------------------

def _text(value, label):
    """Every free-text input passes here: None -> '', a non-string is a
    LOUD refusal (a list or dict in a JSON body was a 500 before the s109
    follow-on 4 refuters), and the result is stripped."""
    if value is None:
        return ''
    if not isinstance(value, str):
        raise AdjustmentError('%s must be text, got %r.' % (label, value))
    return value.strip()


def _gross(value):
    """Finite FIRST (NaN / Infinity construct fine and then blow up in a
    comparison or a quantize - the refuters' 500), then sign, then the
    ceiling BEFORE the paise quantize (a 1e30 quantize raises), then paise."""
    try:
        gross = Decimal(str(value).strip())
    except (InvalidOperation, AttributeError, TypeError):
        raise AdjustmentError('Gross amount must be a number, got %r.' % (value,))
    if not gross.is_finite():
        raise AdjustmentError('Gross amount must be a finite number, got %r '
                              '(NaN / Infinity are not money).' % (value,))
    if gross <= 0:
        raise AdjustmentError('Gross amount must be greater than zero.')
    if gross > PER_ENTRY_LIMIT:
        raise AdjustmentError(
            'Gross amount %s is above the per-entry limit of %s; split it '
            'or ask Finance.' % (gross, PER_ENTRY_LIMIT))
    # D-06 / D-1: HALF_UP everywhere money is rounded (the audit gate
    # refuses a bare quantize in the money layer); here it is an EXACTNESS
    # test - a third decimal is refused, never rounded away.
    if gross != gross.quantize(PAISE, rounding=ROUND_HALF_UP):
        raise AdjustmentError('Gross amount must be in rupees and paise '
                              '(at most two decimals), got %s.' % gross)
    return gross.quantize(PAISE, rounding=ROUND_HALF_UP)


# The kinds a person may RAISE. HOLD_RELEASE is not one: it is written only
# by create_hold_release below, for core.hold_release (REL-1).
RAISABLE_KINDS = (AdjustmentKind.REWARD, AdjustmentKind.CORRECTION,
                  AdjustmentKind.OTHER)


def _kind(value):
    if value not in RAISABLE_KINDS:
        raise AdjustmentError('Kind must be one of %s, got %r.'
                              % (', '.join(str(k) for k in RAISABLE_KINDS),
                                 value))
    return value


def _reason(value):
    text = _text(value, 'Reason')
    if len(text) < REASON_MIN:
        raise AdjustmentError('Say why in at least %d characters.' % REASON_MIN)
    if len(text) > REASON_MAX:
        raise AdjustmentError('Reason is longer than %d characters.' % REASON_MAX)
    return text


def _evidence(value):
    text = _text(value, 'Evidence reference')
    if len(text) > EVIDENCE_MAX:
        raise AdjustmentError('Evidence reference is longer than %d characters.'
                              % EVIDENCE_MAX)
    return text


def _cycle(value):
    from datetime import date
    if isinstance(value, date):
        return value.replace(day=1)
    text = (str(value) if value is not None else '').strip()
    for fmt in ('%Y-%m-%d', '%Y-%m'):
        try:
            from datetime import datetime
            return datetime.strptime(text, fmt).date().replace(day=1)
        except ValueError:
            continue
    raise AdjustmentError('Cycle must be YYYY-MM or YYYY-MM-01, got %r.' % (value,))


def _pid(value, label='Partner'):
    """A partner id is a positive integer inside the DB's range - a bool,
    a fraction, text, or 10**20 is refused here (a pk lookup on 10**20 is
    an OverflowError, i.e. a 500, not a 404)."""
    if isinstance(value, bool) or (isinstance(value, float)
                                   and not value.is_integer()):
        raise AdjustmentError('%s must be a whole number, got %r.' % (label, value))
    try:
        pid = int(str(value).strip())
    except (ValueError, TypeError, AttributeError):
        raise AdjustmentError('%s must be a whole number, got %r.' % (label, value))
    if not 0 < pid < 2 ** 63:
        raise AdjustmentError('%s %s is out of range.' % (label, pid))
    return pid


def _partner(partner_id):
    try:
        partner = models.Partner.objects.get(pk=_pid(partner_id))
    except models.Partner.DoesNotExist:
        raise AdjustmentError('No such partner: %r.' % (partner_id,))
    if not partner.is_payable:
        raise AdjustmentError(
            'Partner %s is marked non-payable: %s'
            % (partner.name, partner.non_payable_reason or '(no reason recorded)'))
    return partner


def _linked_policy(policy_no):
    """The typed number is KEPT as typed; the FK is informational and set only
    on an exact match (newest issue date wins if the number repeats)."""
    text = _text(policy_no, 'Linked policy number')
    if not text:
        return None, ''
    if len(text) > POLICY_NO_MAX:
        raise AdjustmentError('Linked policy number is longer than %d '
                              'characters.' % POLICY_NO_MAX)
    policy = (models.Policy.objects.filter(policy_no=text)
              .order_by('-issue_date', '-pk').first())
    return policy, text


def _figures(entry_or_partner, gross, cycle):
    partner = getattr(entry_or_partner, 'partner', entry_or_partner)
    try:
        return calc_runs.adjustment_figures(
            gross, partner.gst_registered, partner.tds_basis, cycle)
    except ValueError as exc:
        raise AdjustmentError(str(exc))


def _apply_figures(entry, figures):
    entry.gst_registered = figures['gst_registered']
    entry.tds_basis = figures['tds_basis']
    entry.gst_pct = figures['gst_pct']
    entry.gst_amount = figures['gst_amount']
    entry.final_referral = figures['final_referral']
    entry.tds_pct = figures['tds_pct']
    entry.tds_amount = figures['tds_amount']
    entry.net_payable = figures['net_payable']


# ---------------------------------------------------------------------------
# Audit + snapshot
# ---------------------------------------------------------------------------

# The audit snapshot shape and writer are shared with adjustment_lines (the
# two link writers audit in the same shape) - ONE definition, there.
_SNAPSHOT_FIELDS = adjustment_lines.SNAPSHOT_FIELDS
_snapshot = adjustment_lines.snapshot
_audit = adjustment_lines.audit_row


# ---------------------------------------------------------------------------
# Writes
# ---------------------------------------------------------------------------

def create_draft(actor, partner_id, cycle_month, kind, gross_amount, reason,
                 linked_policy_no='', evidence_ref=''):
    if not can_raise(actor):
        raise NotAuthorized('Only Operations, Finance and Admin may raise an '
                            'adjustment.')
    partner = _partner(partner_id)
    cycle = _cycle(cycle_month)
    gross = _gross(gross_amount)
    figures = _figures(partner, gross, cycle)
    policy, policy_no = _linked_policy(linked_policy_no)
    with transaction.atomic():
        entry = models.AdjustmentEntry(
            cycle_month=cycle, partner=partner, kind=_kind(kind),
            gross_amount=gross, linked_policy=policy, linked_policy_no=policy_no,
            reason=_reason(reason), evidence_ref=_evidence(evidence_ref),
            status=AdjustmentStatus.DRAFT, current_step='', raised_by=actor)
        _apply_figures(entry, figures)
        entry.save()
        _audit(actor, 'adjustment_created', entry, None, _snapshot(entry))
    return entry


def create_hold_release(actor, partner, cycle_month, gross_amount, reason):
    """REL-1: the released half of a renewal hold, as ONE adjustment line
    born RELEASED. Called only by core.hold_release.release, inside its
    transaction and after its own role gate and re-test.

    WHY IT SKIPS THE CHAIN. An adjustment a person raises is NEW money and
    runs the approval chain. This is not new money: it is half of figures
    that already went through that chain record by record, withheld at the
    payout and now released by Finance on the client's own test. The
    control is the release act itself (role, note, server re-test, audit).

    The figures are derived exactly as every adjustment's are - GST and TDS
    on the gross being paid, as of the cycle (calc_runs.adjustment_figures)
    - and stored with their snapshots. The line then prints on the
    partner's next payout like any released entry."""
    cycle = _cycle(cycle_month)
    gross = Decimal(str(gross_amount))
    if gross <= 0 or gross != gross.quantize(PAISE, rounding=ROUND_HALF_UP):
        raise AdjustmentError('A released hold must be a positive amount in '
                              'rupees and paise, got %s.' % gross)
    figures = _figures(partner, gross, cycle)
    entry = models.AdjustmentEntry(
        cycle_month=cycle, partner=partner,
        kind=AdjustmentKind.HOLD_RELEASE, gross_amount=gross,
        reason=_reason(reason), status=AdjustmentStatus.RELEASED,
        current_step='', raised_by=actor)
    _apply_figures(entry, figures)
    entry.save()
    _audit(actor, 'adjustment_created', entry, None, _snapshot(entry))
    return entry


def _locked(entry_id):
    try:
        return (models.AdjustmentEntry.objects.select_for_update()
                .select_related('partner').get(pk=entry_id))
    except (models.AdjustmentEntry.DoesNotExist, ValueError, TypeError):
        raise KeyError(entry_id)


def _may_edit(entry, actor):
    if not can_raise(actor):
        return False
    role = getattr(actor, 'role', None)
    return (role in (Role.FINANCE, Role.ADMIN)
            or (entry.raised_by_id is not None
                and entry.raised_by_id == getattr(actor, 'pk', None)))


def update_draft(entry_id, actor, **fields):
    """Edit a DRAFT (the raiser, or Finance / Admin). The figures are
    RE-DERIVED from the new gross on every edit - never carried over."""
    with transaction.atomic():
        entry = _locked(entry_id)
        if entry.status != AdjustmentStatus.DRAFT:
            raise AdjustmentError('Only a DRAFT can be edited; this entry is %s.'
                                  % entry.status)
        if not _may_edit(entry, actor):
            raise NotAuthorized('Only the raiser, Finance or Admin may edit '
                                'this draft.')
        before = _snapshot(entry)
        if 'partner_id' in fields:
            entry.partner = _partner(fields['partner_id'])
        if 'cycle_month' in fields:
            entry.cycle_month = _cycle(fields['cycle_month'])
        if 'kind' in fields:
            entry.kind = _kind(fields['kind'])
        if 'gross_amount' in fields:
            entry.gross_amount = _gross(fields['gross_amount'])
        if 'reason' in fields:
            entry.reason = _reason(fields['reason'])
        if 'evidence_ref' in fields:
            entry.evidence_ref = _evidence(fields['evidence_ref'])
        if 'linked_policy_no' in fields:
            entry.linked_policy, entry.linked_policy_no = _linked_policy(
                fields['linked_policy_no'])
        _apply_figures(entry, _figures(entry, entry.gross_amount, entry.cycle_month))
        entry.save()
        _audit(actor, 'adjustment_updated', entry, before, _snapshot(entry))
    return entry


def submit(entry_id, actor, note=''):
    """DRAFT -> IN_CHAIN. Submitting IS the Operations-check signature by
    the RAISER - only the raiser may submit, so the first signature always
    carries the raiser's name and the raiser is then barred from every later
    step (decide). Finance / Admin may EDIT another's draft but not submit
    it; a draft whose raiser is gone is archived and raised again. The
    figures are re-derived and must equal what is stored (config moved
    under a draft = edit it, do not sign it)."""
    note = _text(note, 'Note')
    if len(note) > NOTE_MAX:
        raise AdjustmentError('Note is longer than %d characters.' % NOTE_MAX)
    with transaction.atomic():
        entry = _locked(entry_id)
        if entry.status != AdjustmentStatus.DRAFT:
            raise AdjustmentError('Only a DRAFT can be submitted; this entry is %s.'
                                  % entry.status)
        if (not can_raise(actor) or entry.raised_by_id is None
                or entry.raised_by_id != getattr(actor, 'pk', None)):
            raise NotAuthorized(
                'Only the person who raised this adjustment may submit it - '
                'submitting is their Operations-check signature; a different '
                'person signs the next step.')
        fresh = _figures(entry, entry.gross_amount, entry.cycle_month)
        for key in ('gst_amount', 'tds_amount', 'net_payable', 'gst_pct', 'tds_pct'):
            if fresh[key] != getattr(entry, key):
                raise AdjustmentError(
                    'The stored figures no longer follow from the config '
                    'effective for %s (%s is %s, would be %s). Edit the draft '
                    'to refresh them, then submit.'
                    % (entry.cycle_month, key, getattr(entry, key), fresh[key]))
        before = _snapshot(entry)
        models.AdjustmentDecision.objects.create(
            entry=entry, step=ApprovalStep.OPERATIONS,
            decision=ApprovalDecision.APPROVE, decided_by=actor,
            note=note or 'submitted to the chain')
        entry.status = AdjustmentStatus.IN_CHAIN
        entry.current_step = APPROVAL_CHAIN[1]
        entry.save(update_fields=['status', 'current_step', 'updated_at'])
        _audit(actor, 'adjustment_submitted', entry, before, _snapshot(entry))
    return entry


def _governing_prior(entry):
    """The latest APPROVE at the step before current_step (the D-10 same-actor
    guard's single source for adjustments)."""
    idx = approvals._step_index(entry.current_step)
    if idx <= 0:
        return None
    prior = APPROVAL_CHAIN[idx - 1]
    return (entry.decisions.filter(step=prior, decision=ApprovalDecision.APPROVE)
            .order_by('-timestamp', '-pk').first())


def decide(entry_id, actor, decision, note=''):
    """Sign the CURRENT step: APPROVE advances (or RELEASES at the last step,
    behind the fail-closed gate); REJECT ends the entry with a note."""
    if decision not in (ApprovalDecision.APPROVE, ApprovalDecision.REJECT):
        raise AdjustmentError('Decision must be APPROVE or REJECT, got %r.'
                              % (decision,))
    note = _text(note, 'Note')
    if len(note) > NOTE_MAX:
        raise AdjustmentError('Note is longer than %d characters.' % NOTE_MAX)
    with transaction.atomic():
        entry = _locked(entry_id)
        if entry.status != AdjustmentStatus.IN_CHAIN:
            raise AdjustmentError('Only an IN_CHAIN entry can be decided; this '
                                  'entry is %s.' % entry.status)
        step = entry.current_step
        role = getattr(actor, 'role', None)
        if not approvals.can_act(role, step):
            raise NotAuthorized('Role %s may not sign the %s step.' % (role, step))
        prior = _governing_prior(entry)
        if (decision == ApprovalDecision.APPROVE and prior is not None
                and prior.decided_by_id == getattr(actor, 'pk', None)):
            # The same-actor guard is on APPROVAL (D-10, the approvals.py
            # precedent): a REJECT advances no money, and any signing role
            # may stop an entry - the spec's section 5 and the mockup's
            # same-person state say so (refuter, s109 follow-on 6).
            raise NotAuthorized(
                'You signed the previous step (%s); a different person must '
                'sign %s.' % (prior.step, step))
        if (entry.raised_by_id is not None
                and entry.raised_by_id == getattr(actor, 'pk', None)):
            raise NotAuthorized('The person who raised an adjustment signs '
                                'nothing after its submission; a different '
                                'person must sign %s.' % step)
        if decision == ApprovalDecision.REJECT and len(note) < NOTE_MIN_ON_REJECT:
            raise AdjustmentError('A rejection needs a note of at least %d '
                                  'characters.' % NOTE_MIN_ON_REJECT)
        if (decision == ApprovalDecision.APPROVE and step == ApprovalStep.RELEASE
                and not ADVICE_PRINTS_ADJUSTMENTS):
            raise AdjustmentError(
                'RELEASE IS NOT OPEN: the payout advice does not print an '
                'adjustment as its own line (adjustments.ADVICE_PRINTS_'
                'ADJUSTMENTS is False). An entry cannot be released into a '
                'document that would not show it. The entry stays IN CHAIN '
                'at %s; nothing was signed.' % step)
        before = _snapshot(entry)
        models.AdjustmentDecision.objects.create(
            entry=entry, step=step, decision=decision, decided_by=actor,
            note=note)
        if decision == ApprovalDecision.REJECT:
            entry.status = AdjustmentStatus.REJECTED
            entry.current_step = ''
        else:
            idx = approvals._step_index(step)
            if idx == len(APPROVAL_CHAIN) - 1:
                entry.status = AdjustmentStatus.RELEASED
                entry.current_step = ''
            else:
                entry.current_step = APPROVAL_CHAIN[idx + 1]
        entry.save(update_fields=['status', 'current_step', 'updated_at'])
        _audit(actor, 'adjustment_decided', entry, before,
               dict(_snapshot(entry), decision=decision, step=step, note=note))
    return entry


def archive(entry_id, actor):
    if not can_archive(actor):
        raise NotAuthorized('Only Admin may archive an adjustment.')
    with transaction.atomic():
        entry = _locked(entry_id)
        if entry.status not in (AdjustmentStatus.DRAFT, AdjustmentStatus.REJECTED):
            raise AdjustmentError('Only a DRAFT or REJECTED entry can be '
                                  'archived; this entry is %s.' % entry.status)
        before = _snapshot(entry)
        entry.status = AdjustmentStatus.ARCHIVED
        entry.current_step = ''
        entry.save(update_fields=['status', 'current_step', 'updated_at'])
        _audit(actor, 'adjustment_archived', entry, before, _snapshot(entry))
    return entry


# ---------------------------------------------------------------------------
# Read projections (the /adjustments payload; every figure with provenance)
# ---------------------------------------------------------------------------

def _batch_ref(entry):
    """The payout batch a RELEASED entry printed on, or None (not yet on a
    generated payout - it prints on the partner's next one)."""
    b = entry.payout_batch
    if b is None:
        return None
    return {'id': b.pk, 'month': b.month.isoformat(), 'run_no': b.run_no,
            'status': b.status,
            'status_label': models.PayoutBatchStatus(b.status).label}


def _pct(v):
    """A percentage for prose: 18.0000 -> '18', 2.0750 -> '2.075'."""
    if v is None:
        return '-'
    text = format(Decimal(v).normalize(), 'f')
    return text if text else '0'


def _money(v):
    if v is None:
        return None
    if isinstance(v, Decimal):
        # display of an already-2dp stored figure (or a Sum of them):
        # HALF_UP for the gate's sake, no value can actually move.
        v = v.quantize(PAISE, rounding=ROUND_HALF_UP)
    return str(v)


def _user(u):
    if u is None:
        return None
    role = getattr(u, 'role', None)
    return {'id': u.pk, 'username': u.username, 'role': role,
            'role_label': Role(role).label if role in Role.values else ''}


def _pct_str(v):
    """The percentage snapshot on the wire EXACTLY as stored, trailing
    zeros dropped ('18.1250' -> '18.125', '2.0000' -> '2'); null for none -
    never through the money quantizer (a refuter caught 18.125 leaving as
    18.13)."""
    return None if v is None else _pct(v)


def _step_label(step):
    return ApprovalStep(step).label if step in ApprovalStep.values else ''


def _step_view(step):
    """One chain step in the chain's own words: its label and the roles
    that may sign it (approvals.STEP_ROLE_POLICY) - the UI never keeps a
    copy of either."""
    roles = sorted(approvals.STEP_ROLE_POLICY.get(step, set()))
    return {'step': step, 'step_label': _step_label(step), 'roles': roles,
            'role_labels': [Role(r).label for r in roles if r in Role.values]}


def _next_step_role(entry):
    if entry.status != AdjustmentStatus.IN_CHAIN:
        return None
    return _step_view(entry.current_step)


def actions_for(entry, user):
    """Which write controls this user gets on this entry - the UI mirrors
    this, the service re-enforces it."""
    role = getattr(user, 'role', None)
    uid = getattr(user, 'pk', None)
    out = {'edit': False, 'submit': False, 'approve': False, 'reject': False,
           'archive': False, 'raise_again': False, 'blocked_reason': ''}
    if entry.status == AdjustmentStatus.DRAFT:
        out['edit'] = _may_edit(entry, user)
        out['submit'] = (can_raise(user) and entry.raised_by_id is not None
                         and entry.raised_by_id == uid)
        out['archive'] = can_archive(user)
    elif entry.status == AdjustmentStatus.REJECTED:
        out['archive'] = can_archive(user)
        # whoever may raise may copy a rejected entry into a fresh draft
        out['raise_again'] = can_raise(user)
    elif entry.status == AdjustmentStatus.IN_CHAIN:
        step = entry.current_step
        if approvals.can_act(role, step):
            prior = _governing_prior(entry)
            # the raiser guard first - it is the stricter one (nothing),
            # and the raiser is also the prior signer at the first step
            if entry.raised_by_id is not None and entry.raised_by_id == uid:
                out['blocked_reason'] = ('You raised this adjustment; you sign '
                                         'nothing after its submission.')
            elif prior is not None and prior.decided_by_id == uid:
                # Approve is withheld; Reject stays (decide() lets it through)
                out['reject'] = True
                out['blocked_reason'] = ('You signed the previous step; a '
                                         'different person must sign this one.')
            else:
                out['reject'] = True
                out['approve'] = not (step == ApprovalStep.RELEASE
                                      and not ADVICE_PRINTS_ADJUSTMENTS)
                if step == ApprovalStep.RELEASE and not ADVICE_PRINTS_ADJUSTMENTS:
                    out['blocked_reason'] = (
                        'Release is not open: the payout advice does not '
                        'print adjustments (adjustments.ADVICE_PRINTS_'
                        'ADJUSTMENTS is False).')
    return out


def _row(entry):
    p = entry.partner
    return {
        'id': entry.pk,
        'cycle_month': entry.cycle_month.isoformat(),
        'partner': {'id': p.pk, 'name': p.name, 'gst_registered': p.gst_registered,
                    'tds_basis': p.tds_basis, 'is_payable': p.is_payable,
                    'non_payable_reason': p.non_payable_reason},
        'kind': entry.kind, 'kind_label': AdjustmentKind(entry.kind).label,
        'gross_amount': _money(entry.gross_amount),
        'gst_registered': entry.gst_registered,
        'gst_pct': _pct_str(entry.gst_pct), 'gst_amount': _money(entry.gst_amount),
        'final_referral': _money(entry.final_referral),
        'tds_basis': entry.tds_basis, 'tds_pct': _pct_str(entry.tds_pct),
        'tds_amount': _money(entry.tds_amount),
        'net_payable': _money(entry.net_payable),
        'provenance': {
            'gst': ('GST %s%% - partner GST-registered (config effective for %s)'
                    % (_pct(entry.gst_pct), entry.cycle_month.isoformat())
                    if entry.gst_registered else
                    'No GST - partner is not GST-registered'),
            'tds': 'TDS %s%% - %s (config effective for %s)' % (
                _pct(entry.tds_pct), models.TdsBasis(entry.tds_basis).label.lower()
                if entry.tds_basis in models.TdsBasis.values else entry.tds_basis,
                entry.cycle_month.isoformat()),
            'formula': 'engine.compute_from_gross via calc_runs.adjustment_figures '
                       '(round-at-end, D-06)',
        },
        'linked_policy_no': entry.linked_policy_no,
        'linked_policy': (None if entry.linked_policy_id is None else {
            'id': entry.linked_policy_id,
            'policy_no': entry.linked_policy.policy_no,
            'insurer': entry.linked_policy.insurer,
            'issue_date': (entry.linked_policy.issue_date.isoformat()
                           if entry.linked_policy.issue_date else None),
            # the policy's own commission net, if a record exists (the
            # mockup's "commission net" line) - read, never computed here
            'commission_net': _money(getattr(
                getattr(entry.linked_policy, 'commission_record', None),
                'net_payable', None))}),
        'reason': entry.reason, 'evidence_ref': entry.evidence_ref,
        'status': entry.status, 'status_label': AdjustmentStatus(entry.status).label,
        'current_step': entry.current_step or None,
        'current_step_label': _step_label(entry.current_step) or None,
        'next': _next_step_role(entry),
        # the step a submission signs and the step it goes to - so the
        # drawer's awaiting line and the submit confirm read the chain, not
        # a client constant
        'first_step': _step_view(APPROVAL_CHAIN[0]),
        'after_submit': (_step_view(APPROVAL_CHAIN[1])
                         if entry.status == AdjustmentStatus.DRAFT else None),
        'raised_by': _user(entry.raised_by),
        'raised_at': entry.created_at.isoformat(),
        'updated_at': entry.updated_at.isoformat(),
        # RELEASED money prints on the partner's next generated payout (or
        # has printed) whatever the release GATE says - the gate decides
        # whether an entry can still be released, never whether released
        # money prints (refuter, s109 follow-on 7).
        'prints_on_advice': entry.status == AdjustmentStatus.RELEASED,
        # build note 4: the line the advice prints (the server's words, the
        # screen renders it) - named for the cycle it PRINTED on once linked
        # (a carried entry reads 'Adjustment - Reward (for June 2026)' on
        # the July advice, so the drawer says the same) - and the payout
        # batch it printed on, None while it awaits the next generated payout
        'advice_line_label': advice_line_label(
            entry, entry.payout_batch.month if entry.payout_batch_id else None),
        'payout_batch': _batch_ref(entry),
    }


def detail(entry_id, user=None):
    try:
        entry = (models.AdjustmentEntry.objects
                 .select_related('partner', 'linked_policy', 'raised_by',
                                 'payout_batch')
                 .get(pk=entry_id))
    except (models.AdjustmentEntry.DoesNotExist, ValueError, TypeError):
        raise KeyError(entry_id)
    row = _row(entry)
    row['timeline'] = [{
        'step': d.step, 'step_label': _step_label(d.step),
        'decision': d.decision, 'decided_by': _user(d.decided_by),
        'decided_at': d.timestamp.isoformat(), 'note': d.note}
        for d in entry.decisions.select_related('decided_by').order_by('timestamp', 'pk')]
    row['actions'] = actions_for(entry, user)
    return row


def index(cycle, user=None, status=None, partner_id=None, q='', mine=False):
    cycle = _cycle(cycle)
    qs = (models.AdjustmentEntry.objects.filter(cycle_month=cycle)
          .select_related('partner', 'linked_policy', 'raised_by',
                          'payout_batch'))
    summary = {}
    for s in (AdjustmentStatus.DRAFT, AdjustmentStatus.IN_CHAIN,
              AdjustmentStatus.RELEASED, AdjustmentStatus.REJECTED):
        agg = qs.filter(status=s).aggregate(total=Sum('net_payable'))
        summary[s] = {'count': qs.filter(status=s).count(),
                      'net_payable': _money(agg['total'] or Decimal('0.00'))}
    if status:
        if status not in AdjustmentStatus.values:
            raise AdjustmentError('Unknown status filter %r.' % (status,))
        qs = qs.filter(status=status)
    # No status filter = every entry of the cycle, ARCHIVED included (the
    # spec's "Archived ... shown only under All"); the strip above counts
    # the four live statuses only.
    if partner_id not in (None, ''):
        qs = qs.filter(partner_id=_pid(partner_id, 'Partner filter'))
    if q:
        qs = qs.filter(Q(partner__name__icontains=q) | Q(reason__icontains=q)
                       | Q(linked_policy_no__icontains=q))
    if mine and user is not None:
        qs = qs.filter(raised_by=user)
    rows = [_row(e) for e in qs.order_by('-created_at', '-pk')]
    return {'cycle': cycle.isoformat(), 'summary': summary, 'rows': rows,
            # the kind vocabulary with its labels - the dialog's select
            # renders this, never a client list
            'kinds': [{'value': str(k), 'label': k.label}
                      for k in RAISABLE_KINDS],
            'can_raise': can_raise(user), 'can_archive': can_archive(user),
            'release_open': ADVICE_PRINTS_ADJUSTMENTS}
