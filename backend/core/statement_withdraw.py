"""STMT-WITHDRAW-1: withdraw ONE statement upload (a ReconciliationRun) -
or a "no statement received" record, which is a run with no rows.

Signed off 2026-10-26 (frontend/design-reference/prototypes/Withdraw Upload
(standalone).html; spec docs/mockup-specs/STMT-WITHDRAW-1-withdraw-upload.md).
Pooja's 2026-10-24 item 3: the person who uploaded data may remove it.

WHAT A RUN CHANGED (recon.reconcile_run), so what withdrawing undoes:
- its statement rows (CASCADE with the run) and one ReconciliationItem per
  record it checked (`run` is PROTECT, so items go first);
- each record's previous OPEN hold was marked SUPERSEDED;
- the insurer's figure was written onto CommissionRecord.incoming_commission
  (recon-owned, never a payout figure - no money moves, seam (a) untouched).

THE UNDO, per record the run checked:
- a later upload of the SAME month checked it again -> only this run's item
  goes; the later result stands;
- otherwise this run's item goes and the record's item immediately before
  it stands again: a SUPERSEDED hold is reopened (OPEN), any other earlier
  result stands as it was, and with none the record is unchecked again (and
  cannot be paid until checked - invoices.REQUIRE_RECONCILED_TO_GENERATE);
- incoming_commission becomes the standing item's figure, or blank.
The item a run superseded is inferred as the record's item immediately
before it: only the latest item is ever superseded (reconcile_run).

WHAT IT REFUSES (collected in FULL, checked again inside the transaction):
a hold of this run that Finance RELEASED; a record it checked that is on a
payout advice; a record a LATER month checked again (a carried verdict
copies this run's rows); an approval decision on its records after the
upload. If I am wrong, it refuses or leaves a record unchecked - it never
makes a payable result of its own.

WHO: Finance / Admin, or the person who uploaded it while they may still
upload statements (recon.MIS_UPLOAD_ROLES).
"""
from django.db import transaction

from core import models, recon

WITHDRAW_ROLES = (models.Role.FINANCE, models.Role.ADMIN)
AUDIT_ACTION = 'recon_run_withdrawn'
NAMES_SHOWN = 5


class WithdrawRefused(ValueError):
    """The upload cannot be withdrawn; `.blockers` says why, in full."""

    def __init__(self, message, blockers=()):
        super().__init__(message)
        self.blockers = list(blockers)


def is_no_statement(run):
    return (run.original_filename.startswith(
        recon.NO_STATEMENT_FILENAME.split('%s')[0])
        and not run.mis_rows.exists())


def can_withdraw(user, run):
    if not getattr(user, 'is_authenticated', False):
        return False
    role = getattr(user, 'role', None)
    if role in WITHDRAW_ROLES:
        return True
    return bool(run.uploaded_by_id is not None
                and run.uploaded_by_id == user.pk
                and role in recon.MIS_UPLOAD_ROLES)


def _who(user):
    return (user.get_full_name() or user.username) if user is not None else ''


def _names(policy_nos):
    shown = list(policy_nos)[:NAMES_SHOWN]
    more = len(policy_nos) - len(shown)
    return ', '.join(shown) + (' and %d more' % more if more > 0 else '')


def _order(item):
    return (item.created_at, item.pk)


def plan(run):
    """What withdrawing `run` would do, per record, and every blocker. A
    READ - `withdraw` re-plans inside its transaction."""
    items = list(run.items.select_related('commission_record__policy'))
    actions, blockers = [], []
    released, on_payout, later_month = [], [], []
    for item in items:
        record = item.commission_record
        if item.hold_state == models.HoldState.RELEASED:
            released.append(record.policy.policy_no)
        if record.payout_batch_id is not None:
            on_payout.append(record.policy.policy_no)
        others = sorted((i for i in record.reconciliations.all()
                         if i.pk != item.pk), key=_order)
        later = [i for i in others if _order(i) > _order(item)]
        if any(i.cycle_month > run.cycle_month for i in later):
            later_month.append(record.policy.policy_no)
        earlier = [i for i in others if _order(i) < _order(item)]
        prior = earlier[-1] if earlier else None
        if later:
            kind, stands = 'later_upload_stands', later[-1]
        elif prior is None:
            kind, stands = 'back_to_unchecked', None
        elif prior.hold_state == models.HoldState.SUPERSEDED:
            kind, stands = 'back_to_earlier_hold', prior
        else:
            kind, stands = 'back_to_earlier_match', prior
        new_incoming = (record.incoming_commission if kind == 'later_upload_stands'
                        else (stands.incoming_commission if stands else None))
        actions.append({'item': item, 'record': record, 'kind': kind,
                        'prior': prior, 'incoming_after': new_incoming})

    if released:
        blockers.append(
            'Finance released the hold on %d of its records (%s) - a payout '
            'was cleared on this upload\'s result.'
            % (len(released), _names(released)))
    if on_payout:
        blockers.append(
            '%d of its records are on a payout advice (%s) - money has been '
            'prepared on this upload\'s result.'
            % (len(on_payout), _names(on_payout)))
    if later_month:
        blockers.append(
            'A later month\'s reconciliation has already checked %d of its '
            'records again (%s) - the result was carried into a later month.'
            % (len(later_month), _names(later_month)))
    policy_ids = [a['record'].policy_id for a in actions]
    signed = list(models.Approval.objects
                  .filter(policy_id__in=policy_ids, timestamp__gt=run.created_at)
                  .select_related('policy').order_by('policy__policy_no'))
    if signed:
        nos = sorted({a.policy.policy_no for a in signed})
        blockers.append(
            'An approval decision was recorded on %d of its records after '
            'this upload (%s) - someone may have signed with this result in '
            'front of them.' % (len(nos), _names(nos)))
    return actions, blockers


def outlook(run, user=None):
    """What the dialog shows: may this user withdraw it, what it removes and
    puts back, or every reason it cannot."""
    actions, blockers = plan(run)
    counts = {k: 0 for k in ('back_to_unchecked', 'back_to_earlier_hold',
                             'back_to_earlier_match', 'later_upload_stands')}
    for a in actions:
        counts[a['kind']] += 1
    files = [f for f in run.original_filename.split('; ') if f.strip()]
    no_stmt = is_no_statement(run)
    return dict(
        counts,
        id=run.pk,
        can=can_withdraw(user, run),
        uploaded_by=_who(run.uploaded_by),
        uploaded_at=run.created_at,
        by_you=bool(user is not None and run.uploaded_by_id is not None
                    and run.uploaded_by_id == getattr(user, 'pk', None)),
        kind='no_statement' if no_stmt else 'statement',
        status=run.status,
        month=run.cycle_month.strftime('%Y-%m'),
        filename=run.original_filename,
        insurer=(run.original_filename[len(recon.NO_STATEMENT_FILENAME.split('%s')[0]):]
                 if no_stmt else ''),
        rows=run.mis_rows.count(),
        files=0 if no_stmt else len(files),
        records=len(actions),
        commission_restored=sum(
            1 for a in actions
            if a['record'].incoming_commission != a['incoming_after']),
        blockers=blockers,
    )


@transaction.atomic
def withdraw(run, actor=None, reason=''):
    """Undo `run` and delete it, with ONE audit row carrying everything it
    touched. Raises WithdrawRefused - nothing written - when a blocker
    applies at this moment. Returns the snapshot."""
    run = models.ReconciliationRun.objects.select_for_update().get(pk=run.pk)
    record_ids = list(run.items.values_list('commission_record_id', flat=True))
    list(models.CommissionRecord.objects.select_for_update()
         .filter(pk__in=record_ids).values_list('pk', flat=True))
    actions, blockers = plan(run)
    if blockers:
        raise WithdrawRefused(
            'Nothing was withdrawn - %d reason(s) it cannot be:\n  ! %s'
            % (len(blockers), '\n  ! '.join(blockers)), blockers)
    row_counts = run.mis_counts()
    touched = []
    for a in actions:
        record, item, prior = a['record'], a['item'], a['prior']
        touched.append({
            'policy_no': record.policy.policy_no, 'record_id': record.pk,
            'removed': item.match_result, 'went_back_to': a['kind'],
            'incoming_before': (str(record.incoming_commission)
                                if record.incoming_commission is not None
                                else None),
            'incoming_after': (str(a['incoming_after'])
                               if a['incoming_after'] is not None else None)})
        item.delete()
        if a['kind'] == 'back_to_earlier_hold':
            prior.hold_state = models.HoldState.OPEN
            prior.save(update_fields=['hold_state'])
        if record.incoming_commission != a['incoming_after']:
            record.incoming_commission = a['incoming_after']
            record.save(update_fields=['incoming_commission', 'updated_at'])
    before = {
        'run_id': run.pk, 'cycle_month': str(run.cycle_month),
        'original_filename': run.original_filename,
        'kind': 'no_statement' if is_no_statement(run) else 'statement',
        'status': run.status, 'notes': run.notes,
        'uploaded_by': _who(run.uploaded_by),
        'uploaded_at': run.created_at.isoformat(),
        'rows': row_counts,
        'records': {k: sum(1 for t in touched if t['went_back_to'] == k)
                    for k in ('back_to_unchecked', 'back_to_earlier_hold',
                              'back_to_earlier_match', 'later_upload_stands')},
        'touched': touched,
        'by_uploader': bool(actor is not None and run.uploaded_by_id
                            is not None and run.uploaded_by_id == actor.pk),
        'reason': (reason or '').strip()[:500],
    }
    run.delete()                          # its statement rows cascade
    models.AuditLog.objects.create(
        actor=actor, action=AUDIT_ACTION, entity_type='ReconciliationRun',
        entity_id=str(before['run_id']), before_values=before,
        after_values=None)
    return before
