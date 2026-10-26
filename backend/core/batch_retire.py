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

WHAT IT REFUSES (collected in FULL, so one look tells the whole story). Any
policy in the batch that -
  - carries a CommissionRecord (money has been computed on it);
  - carries an Approval (a human has signed something about it);
  - is a CommissionHold release trigger (it is evidence for a released hold);
  - is matched by an insurer-MIS row (that FK is SET_NULL - deleting would
    silently orphan a reconciliation reference).
So an upload can be withdrawn only while nothing has been done on it. Once
the calculation has run on its policies it is no longer a screen act.

WHO. Finance and Admin (RETIRE_ROLES) may withdraw anyone's upload. The
person who uploaded it may withdraw their own (STMT-WITHDRAW-1, Tanish's
sign-off 2026-10-26 on Pooja's 2026-10-24 item 3) - this relaxes the
2026-10-06 rule ("a second pair of eyes when Operations uploaded the
file"), which was ours, not the client's. The refusals below are
unchanged, so only an upload nothing has been done on can go, and the
audit row says whether the uploader withdrew it.

THE RECORD. The rows are gone afterwards, so the one audit row
(`ingestion_batch_retired`) is the only remaining trace: filename, cycle,
template, counts, every policy number, who, and why.

Nothing here computes money (engine.py is never imported - seam (a)) and
nothing is dispatched (seam (b)).
"""
from django.db import transaction

from core import models

RETIRE_ROLES = (models.Role.FINANCE, models.Role.ADMIN)
AUDIT_ACTION = 'ingestion_batch_retired'     # W-6 vocabulary, unchanged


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


def blockers(policies):
    """Every reason these policies must not be deleted, as operator
    sentences. Collected in FULL (not first-hit)."""
    ids = [p.pk for p in policies]
    found = []

    computed = list(models.CommissionRecord.objects
                    .filter(policy_id__in=ids)
                    .select_related('policy')[:5])
    if computed:
        found.append(
            'commission record(s) exist on %s - money has been computed on '
            'these policies; deleting them would destroy a figure someone '
            'may already have seen or signed.'
            % ', '.join(r.policy.policy_no for r in computed))

    approvals = list(models.Approval.objects
                     .filter(policy_id__in=ids)
                     .select_related('policy')[:5])
    if approvals:
        found.append(
            'approval decision(s) recorded on %s - a human has signed '
            'something about these policies.'
            % ', '.join(a.policy.policy_no for a in approvals))

    triggers = list(models.CommissionHold.objects
                    .filter(released_trigger_id__in=ids)
                    .select_related('released_trigger')[:5])
    if triggers:
        found.append(
            'payout hold(s) were released on the evidence of %s - that '
            'evidence must not disappear.'
            % ', '.join(h.released_trigger.policy_no for h in triggers))

    mis_rows = list(models.InsurerMisRow.objects
                    .filter(matched_policy_id__in=ids)
                    .select_related('matched_policy')[:5])
    if mis_rows:
        found.append(
            'insurer MIS row(s) are matched to %s - that FK is SET_NULL, so '
            'deleting would SILENTLY orphan a reconciliation reference '
            'rather than fail.'
            % ', '.join(r.matched_policy.policy_no for r in mis_rows))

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
        'blockers': blockers(policies),
    }


@transaction.atomic
def retire(batch, actor=None, reason=''):
    """Delete the batch, its staged rows and its policies, with ONE audit
    row carrying the full before-snapshot. Raises RetireRefused - nothing
    written - when any belt fires. Returns the snapshot."""
    policies = policies_of(batch)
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
        'uploaded_by': uploader_name(batch),
        'by_uploader': bool(actor is not None and batch.uploaded_by_id
                            is not None and batch.uploaded_by_id == actor.pk),
    }
    reason = (reason or '').strip()
    if reason:
        before['reason'] = reason[:500]

    # Policies FIRST: Policy.ingestion_batch is PROTECT, so the batch
    # cannot go while they reference it. Staged rows point at the policies
    # with SET_NULL and cascade with the batch.
    for policy in policies:
        policy.delete()
    batch.delete()
    models.AuditLog.objects.create(
        actor=actor, action=AUDIT_ACTION,
        entity_type='IngestionBatch', entity_id=str(before['batch_id']),
        before_values=before, after_values=None)
    return before
