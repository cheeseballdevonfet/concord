# s101 (2026-08-25): a membership entry may denote a SET of member values.
#
# WHY. The health book splits ONE insurer (HDFC ERGO) across five rate rows
# by plan family / preferred / deductible, and nothing on a policy row picks
# one. Until now that meant either a name-only pair pinning every HDFC policy
# to one arbitrary row (a wrong rate) or no pair at all (every HDFC policy
# holds with a reason that names some other insurer's cell). The honest
# statement is "this token could be any of these rows" - and the resolver
# then prices the policy ONLY when every reading agrees, holding otherwise
# with each reading named (rate_resolver._membership_lookup /
# _base_cell_lookup, s101).
#
# WHY A FIELD AND NOT FIVE ENTRIES. MembershipEntry is unique per
# (table, source_key + match_attrs) by design - one statement per condition.
# Five plain entries for one token would collide on that signature, and the
# signature is the thing that makes "one condition, one answer" enforceable.
# So the SET lives on the one entry: member_value + alternatives.
#
# Additive and nullable-by-default (default []): every existing entry keeps
# meaning exactly one value; nothing about existing lookups changes until an
# act writes a non-empty list.
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0030_pay11_paid_date_required'),
    ]

    operations = [
        migrations.AddField(
            model_name='membershipentry',
            name='alternatives',
            field=models.JSONField(
                blank=True, default=list,
                help_text='Additional member values this entry may equally '
                          'denote (a CANDIDATE SET with member_value). The '
                          'resolver prices a policy on such an entry only '
                          'when every candidate reading resolves to the '
                          'same rate and basis; otherwise it HOLDs naming '
                          'each reading. [] = the entry means member_value '
                          'alone.'),
        ),
    ]
