"""UPLOAD-WITHDRAW-1 (2026-10-06) - withdraw ONE upload: the batch, its
staged rows and the policies it created.

WHY IT IS A SERVICE NOW. Until today the only route was the
`retire_ingestion_batch` management command (W-6), which needs a developer
and a shell. On 2026-10-06 finance loaded a month's file under the wrong
month and consolidated it; undoing it took a database act. The wrong-month
hold (UPLOAD-MONTH-GUARD-1) closes that door, but a wrong FILE loaded under
the right month is still a mistake a person makes - and must be able to
take back on the screen, the same day, before anything is priced.

ONE BODY, TWO CALLERS: the command and the Business Closure screen both
call `retire`; the belts and the audit row cannot drift between them.

THE RULE (UPLOAD-WITHDRAW-2, 2026-12-07). An upload may be withdrawn while
only the MACHINE has worked on its policies; any act of a PERSON on them
keeps it. The calculation is machine work: a payout it made that nobody has
acted on (CALCULATED or HOLD, not sent for approval, on no payout advice)
goes WITH its policy, and the next calculation on the replacement file makes
it again. Until 2026-12-07 any payout at all refused the upload, so once the
calculation had run a month's file could not be replaced from the screen
(Pooja, 2026-12-07: "Not able to withdraw the current data to upload the
updated file").

WHAT IT REFUSES (collected in FULL, so one look tells the whole story). Any
policy in the batch that -
  - has a payout a person has acted on (sent for approval, approved,
    rejected, on a payout advice or with a held part);
  - carries an Approval (a human has signed something about it);
  - is a CommissionHold release trigger (it is evidence for a released hold);
  - has a cancellation recorded on it;
  - carries a fact Finance confirmed (policy_facts.FACTS - a confirmed nil,
    a corrected premium, ...): the replacement would arrive without it;
  - was checked by a statement upload (a ReconciliationItem on its payout,
    or an insurer-MIS row matched to it). Statements are checked only when
    they are uploaded, so the way forward is named: withdraw those
    statement uploads first, then this upload, and upload the statements
    again once the new file is calculated. A statement covers every policy
    of its insurer in the month, so it is never withdrawn from here.
If I am wrong and a link is missed, the PROTECT foreign keys refuse the
delete and the transaction writes nothing; a payout removed here is made
again by the next calculation - nothing is paid by this act.

WHO. Finance and Admin (RETIRE_ROLES) may withdraw anyone's upload. The
person who uploaded it may withdraw their own (STMT-WITHDRAW-1, Tanish's
sign-off 2026-10-26 on Pooja's 2026-10-24 item 3) - this relaxes the
2026-10-06 rule ("a second pair of eyes when Operations uploaded the
file"), which was ours, not the client's. The refusals below are
unchanged, so only an upload nothing has been done on can go, and the
audit row says whether the uploader withdrew it.

THE RECORD. The rows are gone afterwards, so the one audit row
(`ingestion_batch_retired`) is the only remaining trace: filename, cycle,
template, counts, every policy number, every removed payout (policy number,
status, net payable), who, and why.

Nothing here computes money (engine.py is never imported - seam (a)) and
nothing is dispatched (seam (b)).
"""
from django.db import transaction
from django.db.models import Q

from core import models, policy_facts

RETIRE_ROLES = (models.Role.FINANCE, models.Role.ADMIN)
AUDIT_ACTION = 'ingestion_batch_retired'     # W-6 vocabulary, unchanged
NAMES_SHOWN = 5

# A payout in one of these states, out of the approval chain and on no
# payout advice, is the calculation's own work: it goes with its policy.
MACHINE_STATUSES = (models.CommissionStatus.CALCULATED,
                    models.CommissionStatus.HOLD)


class RetireRefused(ValueError):
    """The upload cannot be withdrawn; `.blockers` says why, in full."""

    def __init__(self, message, blockers=()):
        super().__init__(message)
        self.blockers = list(blockers)


def can_retire(user, batch=None):
    """True if `user` may withdraw `batch` from the screen: Finance and
    Admin always; the person who uploaded it, while they are in the closure
    tier. With no batch, the role-level answer (anyone's upload)."""
    if not getattr(user, 'is_authenticated', False):
        return False
    role = getattr(user, 'role', None)
    if role in RETIRE_ROLES:
        return True
    from core import ingestion   # local: keep import-cycle-free
    return bool(batch is not None and batch.uploaded_by_id is not None
                and batch.uploaded_by_id == user.pk
                and role in ingestion.CLOSURE_ROLES)


def uploader_name(batch):
    u = batch.uploaded_by
    return (u.get_full_name() or u.username) if u is not None else ''


def policies_of(batch):
    return list(models.Policy.objects.filter(ingestion_batch=batch)
                .order_by('policy_no', 'pk'))


def _names(policy_nos):
    """'A, B, C, D, E and 12 more' - distinct, in order."""
    seen = list(dict.fromkeys(policy_nos))
    shown = ', '.join(seen[:NAMES_SHOWN])
    rest = len(seen) - NAMES_SHOWN
    return shown + (' and %d more' % rest if rest > 0 else '')


def records_of(policies):
    return models.CommissionRecord.objects.filter(
        policy_id__in=[p.pk for p in policies])


def blockers(policies):
    """Every reason these policies must not be deleted, as operator
    sentences. Collected in FULL (not first-hit). A payout the calculation
    made and nobody has acted on is NOT a reason (UPLOAD-WITHDRAW-2)."""
    ids = [p.pk for p in policies]
    found = []

    acted = (records_of(policies)
             .filter(~Q(status__in=MACHINE_STATUSES) | ~Q(current_step='')
                     | Q(payout_batch__isnull=False)
                     | Q(payout_holds__isnull=False))
             .select_related('policy').order_by('policy__policy_no', 'pk')
             .distinct())
    if acted:
        found.append(
            'the payout on %s has been worked on by a person (sent for '
            'approval, approved, rejected or put on a payout advice) - '
            'those figures must stay.'
            % _names(r.policy.policy_no for r in acted))

    approvals = list(models.Approval.objects
                     .filter(policy_id__in=ids)
                     .select_related('policy').order_by('policy__policy_no'))
    if approvals:
        found.append(
            'approval decision(s) recorded on %s - a human has signed '
            'something about these policies.'
            % _names(a.policy.policy_no for a in approvals))

    triggers = list(models.CommissionHold.objects
                    .filter(released_trigger_id__in=ids)
                    .select_related('released_trigger'))
    if triggers:
        found.append(
            'payout hold(s) were released on the evidence of %s - that '
            'evidence must not disappear.'
            % _names(h.released_trigger.policy_no for h in triggers))

    cancelled = list(models.PolicyCancellation.objects
                     .filter(policy_id__in=ids)
                     .select_related('policy').order_by('policy__policy_no'))
    if cancelled:
        found.append(
            'a cancellation is recorded on %s - it must not disappear.'
            % _names(c.policy.policy_no for c in cancelled))

    confirmed = [p.policy_no for p in policies
                 if any(k in policy_facts.FACTS
                        for k in (p.product_attributes or {}))]
    if confirmed:
        found.append(
            'Finance confirmed something on %s (for example a nil payout '
            'or a corrected premium) - the new file would arrive without '
            'it.' % _names(confirmed))

    # Statement checks. A run is named so the user can withdraw it on the
    # Reconcile screen; an item with no run (none is made today) is still
    # a refusal, in its own words.
    runs = (models.ReconciliationRun.objects
            .filter(Q(items__commission_record__policy_id__in=ids)
                    | Q(mis_rows__matched_policy_id__in=ids))
            .distinct().order_by('cycle_month', 'pk'))
    if runs:
        found.append(
            'statement upload(s) were checked against these policies: %s. '
            'Withdraw them first on Reconcile > Statement uploads, then '
            'this upload. Upload them again once the new file is '
            'calculated.'
            % '; '.join('"%s" (%s)' % (r.original_filename,
                                       r.cycle_month.strftime('%B %Y'))
                        for r in runs))
    loose = (models.ReconciliationItem.objects
             .filter(commission_record__policy_id__in=ids, run__isnull=True)
             .select_related('commission_record__policy'))
    if loose:
        found.append(
            'reconciliation results with no statement upload exist on %s - '
            'they must not disappear.'
            % _names(i.commission_record.policy.policy_no for i in loose))

    return found


def outlook(batch, user=None):
    """What the screen needs to offer (or explain away) the withdraw act:
    may this user do it, how much goes, and what - if anything - stops it.
    A READ; the screen words it and never re-derives a belt."""
    policies = policies_of(batch)
    return {
        'can': can_retire(user, batch),
        'uploaded_by': uploader_name(batch),
        'by_you': bool(user is not None and batch.uploaded_by_id is not None
                       and batch.uploaded_by_id == getattr(user, 'pk', None)),
        'policies': len(policies),
        'staged_rows': batch.rows.count(),
        # UPLOAD-WITHDRAW-2: the calculated payouts that go with them.
        'payouts': records_of(policies).count(),
        'blockers': blockers(policies),
    }


@transaction.atomic
def retire(batch, actor=None, reason=''):
    """Delete the batch, its staged rows, its policies and the payouts the
    calculation made on them, with ONE audit row carrying the full
    before-snapshot. Raises RetireRefused - nothing written - when any belt
    fires. Returns the snapshot."""
    policies = policies_of(batch)
    # Lock the payouts first so an approval cannot slip in between the
    # belts and the delete (a no-op lock on SQLite; real on the server).
    records = list(records_of(policies).select_for_update()
                   .select_related('policy').order_by('policy__policy_no',
                                                      'pk'))
    found = blockers(policies)
    if found:
        raise RetireRefused(
            'REFUSED, nothing written - %d blocker(s):\n  ! %s'
            % (len(found), '\n  ! '.join(found)), found)

    counts = batch.counts()
    before = {
        'batch_id': batch.pk,
        'original_filename': batch.original_filename,
        'cycle_month': str(batch.cycle_month),
        'status': batch.status,
        'template': (batch.source_template.name
                     if batch.source_template_id else None),
        'staged_rows': counts['total'],
        'policies': len(policies),
        'policy_numbers': [p.policy_no for p in policies],
        'payouts': len(records),
        'payouts_removed': [
            {'policy_no': r.policy.policy_no, 'status': r.status,
             'net_payable': (None if r.net_payable is None
                             else str(r.net_payable))}
            for r in records],
        'uploaded_by': uploader_name(batch),
        'by_uploader': bool(actor is not None and batch.uploaded_by_id
                            is not None and batch.uploaded_by_id == actor.pk),
    }
    reason = (reason or '').strip()
    if reason:
        before['reason'] = reason[:500]

    # Payouts FIRST (CommissionRecord.policy is PROTECT), then policies
    # (Policy.ingestion_batch is PROTECT, so the batch cannot go while they
    # reference it). Staged rows point at the policies with SET_NULL and
    # cascade with the batch.
    for record in records:
        record.delete()
    for policy in policies:
        policy.delete()
    batch.delete()
    models.AuditLog.objects.create(
        actor=actor, action=AUDIT_ACTION,
        entity_type='IngestionBatch', entity_id=str(before['batch_id']),
        before_values=before, after_values=None)
    return before
