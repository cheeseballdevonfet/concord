# PAY-2 / AUD-P1-001 + AUD-P1-005 data migration (2026-08-12).
#
# The client's closure book stores policy numbers with a leading Excel TEXT
# marker (a backtick). It is a spreadsheet formatting instruction, not part of
# the identifier - they do not see it in their own cell and no insurer MIS
# carries it. Stored, it made 20 of 35 payable July records NOT_FOUND at
# reconciliation (Rs 60,349.68 of correct money held) and printed on 81 of 129
# partner-facing MIS rows.
#
# The forward fix lives at ingestion (normalize.strip_text_marker, applied by
# _classify_row and by normalize_policy_no). This migration repairs what is
# ALREADY stored: 160 Policy rows across BOTH cycles (74 June + 86 July, not
# the 86 the July framing implied) and their staged IngestionRow twins.
#
# dedup_key IS BUILT FROM THE POLICY NUMBER (ingestion.py at staging,
# models.Policy.save on every save), so it must move in the SAME RunPython or
# a future re-ingest of an existing policy would compute a clean key, miss the
# stored marked one, and consolidate a TWIN policy - a double payout.
#
# TWO REFUSALS, because a silent collapse here would merge two real policies
# into one payout bucket (NO SILENT WRONG PAYOUT):
#   1. Every row's stored key must still contain the number it claims to
#      (4 parts, part 2 == the old normalised number). A row that fails has
#      been hand-edited or the rule has drifted -> abort, change nothing.
#   2. The post-strip Policy keys must be as many as the rows. Measured over
#      all 353 policies on 2026-08-12 the strip yields 0 collisions - but it
#      is RE-MEASURED here at apply time on whatever database this runs
#      against, and aborts rather than trusting that measurement.
import re

from django.core.exceptions import ValidationError
from django.db import migrations

# Frozen copies of the core.normalize rules at PAY-2 time - migrations stay
# self-contained (app code moves on; a migration must not).
_WS = re.compile(r'\s+')
_TEXT_MARKERS = '`\'' + chr(0x2018) + chr(0x2019)


def _strip_marker(value):
    if value is None:
        return ''
    return str(value).strip().lstrip(_TEXT_MARKERS).strip()


def _norm_policy_old(value):
    """normalize_policy_no BEFORE this change (upper + collapse, tick kept)."""
    if value is None:
        return ''
    return _WS.sub(' ', str(value).strip().upper())


def _norm_policy_new(value):
    return _WS.sub(' ', _strip_marker(value).upper())


def _plan(model, label):
    """Rows needing the strip, with their rebuilt keys. Raises rather than
    guessing when a stored key does not describe the row it sits on."""
    planned = []
    for obj in model.objects.all().only(
            'id', 'policy_no', 'dedup_key').iterator():
        cleaned = _strip_marker(obj.policy_no)
        if cleaned == obj.policy_no:
            continue
        if not cleaned:
            raise ValidationError(
                'PAY-2 ABORT: %s id=%s has a policy number made only of text '
                'markers (%r). Refusing to blank an identifier - fix the row '
                'by hand.' % (label, obj.id, obj.policy_no))
        new_key = obj.dedup_key
        if obj.dedup_key:
            parts = obj.dedup_key.split('|')
            if len(parts) != 4 or parts[1] != _norm_policy_old(obj.policy_no):
                raise ValidationError(
                    'PAY-2 ABORT: %s id=%s has a dedup_key that does not '
                    'describe its own policy number (key=%r, number=%r). The '
                    'de-dup rule has drifted or the row was hand-edited; '
                    'nothing was changed.'
                    % (label, obj.id, obj.dedup_key, obj.policy_no))
            parts[1] = _norm_policy_new(obj.policy_no)
            new_key = '|'.join(parts)
        planned.append((obj, cleaned, new_key))
    return planned


def _apply(model, planned, batch_size=500):
    buf = []
    for obj, cleaned, new_key in planned:
        obj.policy_no = cleaned
        obj.dedup_key = new_key
        buf.append(obj)
        if len(buf) >= batch_size:
            model.objects.bulk_update(buf, ['policy_no', 'dedup_key'])
            buf = []
    if buf:
        model.objects.bulk_update(buf, ['policy_no', 'dedup_key'])


def forwards(apps, schema_editor):
    policy = apps.get_model('core', 'Policy')
    row = apps.get_model('core', 'IngestionRow')

    policy_plan = _plan(policy, 'Policy')
    row_plan = _plan(row, 'IngestionRow')

    # Refusal 2 - re-measure the collision risk on THIS database. Policy
    # only: IngestionRow keys are deliberately non-unique (a staged DUPLICATE
    # row shares its original's key, which is how the duplicate was caught).
    changed = {obj.id: key for obj, _c, key in policy_plan}
    keys = {}
    for obj in policy.objects.all().only('id', 'dedup_key').iterator():
        keys[obj.id] = changed.get(obj.id, obj.dedup_key)
    if len(set(keys.values())) != len(keys):
        seen, clashes = {}, []
        for pid, key in keys.items():
            if key in seen:
                clashes.append((seen[key], pid, key))
            seen[key] = pid
        raise ValidationError(
            'PAY-2 ABORT: stripping the text marker would collapse %d policy '
            'identities into a shared key - two real policies would become '
            'one payout bucket. Nothing was changed. First clashes: %r'
            % (len(clashes), clashes[:5]))

    _apply(policy, policy_plan)
    _apply(row, row_plan)


def backwards(apps, schema_editor):
    # Deliberately NOT reversible. Re-marking would mean guessing WHICH rows
    # arrived marked, and restoring a defect that holds real money. Restore
    # from a backup instead (scripts/db_backup.py).
    raise ValidationError(
        'PAY-2 (0029) is not reversible: re-inserting the Excel text marker '
        'would re-break reconciliation for the rows it repaired. Restore from '
        'a backup taken before the migration instead.')


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0028_partner_is_payable_partner_non_payable_reason_and_more'),
    ]

    operations = [
        migrations.RunPython(forwards, backwards),
    ]
