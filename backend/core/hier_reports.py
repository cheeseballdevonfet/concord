"""HIER-1 slices 5 and 6: member logins from the team list, the setup change
history, and the Excel downloads. Reports only - no dashboards (BRD 11).

LOGINS. A member's login is made here, by a BeyondSure Admin, from the team
list: role MEMBER, linked to the partner and to that one member. Each comes
with a one-time password that is returned ONCE to the Admin who made it and
is never stored in the clear, logged or audited; the Admin hands it over. A
lost password is replaced the same way (new_password). Making logins shows
figures to people outside BeyondSure, so it is an explicit, audited act and
never automatic.
"""
import datetime
import io
import secrets
from decimal import Decimal

from django.db import transaction

from core import hier_split, hier_team, models

LOGINS_MADE = 'hier_logins_made'
LOGIN_PASSWORD_RESET = 'hier_login_password_reset'
LOGIN_SWITCHED = 'hier_login_switched'
# No 0/O, 1/l/I: a password read aloud or typed from a screenshot.
PASSWORD_ALPHABET = 'ABCDEFGHJKMNPQRSTUVWXYZabcdefghjkmnpqrstuvwxyz23456789'
PASSWORD_LENGTH = 12


def _new_password():
    return ''.join(secrets.choice(PASSWORD_ALPHABET)
                   for _ in range(PASSWORD_LENGTH))
HIER_ACTION_PREFIX = 'hier_'

XLSX = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'


# ---------------------------------------------------------------- logins

def _username(partner, member):
    prefix = (partner.partner_code or 'p%d' % partner.pk)
    raw = '%s.%s' % (prefix, member.code_key)
    return '-'.join(raw.lower().split())[:150]


def login_rows(partner, day=None):
    """Every active member and whether a login exists for them."""
    day = day or datetime.date.today()
    index = hier_team.PlacementIndex(partner)
    logins = {u.member_id: u for u in
              models.User.objects.filter(member__partner=partner)}
    rows = []
    for member in index.members.values():
        place = index.on(member.pk, day)
        account = logins.get(member.pk)
        if place is None and account is None:
            continue
        rows.append({
            'member_id': member.pk, 'code': member.code, 'name': member.name,
            'email': member.email, 'level': place.level if place else None,
            'active_member': place is not None,
            'username': account.username if account else None,
            'login_active': account.is_active if account else None,
            'has_password': (account.has_usable_password()
                             if account else None),
            'last_login': (account.last_login.isoformat()
                           if account and account.last_login else None),
        })
    rows.sort(key=lambda r: (r['level'] if r['level'] is not None else 999,
                             r['code'].upper()))
    return rows


@transaction.atomic
def make_logins(partner, actor, member_ids=None):
    """Make a MEMBER login for each active member that has none (all of
    them, or just `member_ids`). Admin only. Returns what was made and what
    was skipped, with the reason."""
    if not hier_team.can_admin(actor):
        raise PermissionError('Only a BeyondSure Admin makes member logins.')
    if member_ids is not None:
        if (not isinstance(member_ids, (list, tuple))
                or any(isinstance(i, bool) or not isinstance(i, int)
                       for i in member_ids)):
            raise hier_team.TeamError('member_ids must be a list of ids.')
    today = datetime.date.today()
    index = hier_team.PlacementIndex(partner)
    have = set(models.User.objects.filter(member__partner=partner)
               .values_list('member_id', flat=True))
    wanted = (list(index.members) if member_ids is None
              else list(member_ids))
    made, skipped = [], []
    for member_id in wanted:
        member = index.members.get(member_id)
        if member is None:
            skipped.append({'member_id': member_id,
                            'reason': 'Not on this team.'})
            continue
        if member.pk in have:
            if member_ids is not None:
                skipped.append({'code': member.code,
                                'reason': 'Already has a login.'})
            continue
        if index.on(member.pk, today) is None:
            if member_ids is not None:
                skipped.append({'code': member.code,
                                'reason': 'Not active today.'})
            continue
        username = _username(partner, member)
        if models.User.objects.filter(username=username).exists():
            skipped.append({'code': member.code,
                            'reason': 'The login name %s is taken.'
                                      % username})
            continue
        account = models.User(
            username=username, role=models.Role.MEMBER, partner=partner,
            member=member, email=member.email[:254], is_active=True,
            first_name=member.name[:150])
        password = _new_password()
        account.set_password(password)
        account.save()
        made.append({'code': member.code, 'name': member.name,
                     'username': username, 'email': member.email,
                     'password': password})
    if made:
        models.AuditLog.objects.create(
            actor=actor, action=LOGINS_MADE, entity_type='Partner',
            entity_id=str(partner.pk), before_values=None,
            after_values={'partner': partner.name, 'made': len(made),
                          'skipped': len(skipped),
                          'usernames': [m['username'] for m in made][:200]})
    return {'made': made, 'skipped': skipped}


def _login_of(partner, member_id):
    account = (models.User.objects.select_related('member')
               .filter(member_id=member_id, member__partner=partner).first())
    if account is None:
        raise KeyError(member_id)
    return account


@transaction.atomic
def new_password(partner, actor, member_id):
    """Replace one member login's password. Admin only. The new one is
    returned once."""
    if not hier_team.can_admin(actor):
        raise PermissionError('Only a BeyondSure Admin resets a member '
                              'login.')
    account = _login_of(partner, member_id)
    password = _new_password()
    account.set_password(password)
    account.save(update_fields=['password'])
    models.AuditLog.objects.create(
        actor=actor, action=LOGIN_PASSWORD_RESET, entity_type='Partner',
        entity_id=str(partner.pk), before_values=None,
        after_values={'partner': partner.name, 'username': account.username})
    return {'code': account.member.code, 'name': account.member.name,
            'username': account.username, 'password': password}


@transaction.atomic
def set_login_active(partner, actor, member_id, is_active):
    """Switch one member login off or back on. Admin only."""
    if not hier_team.can_admin(actor):
        raise PermissionError('Only a BeyondSure Admin switches a member '
                              'login.')
    if not isinstance(is_active, bool):
        raise hier_team.TeamError('is_active must be true or false.')
    account = _login_of(partner, member_id)
    if account.is_active != is_active:
        models.AuditLog.objects.create(
            actor=actor, action=LOGIN_SWITCHED, entity_type='Partner',
            entity_id=str(partner.pk),
            before_values={'username': account.username,
                           'is_active': account.is_active},
            after_values={'partner': partner.name,
                          'username': account.username,
                          'is_active': is_active})
        account.is_active = is_active
        account.save(update_fields=['is_active'])
    return {'username': account.username, 'is_active': account.is_active}


# ---------------------------------------------------------------- history

def history(partner, limit=300):
    """The team and rule changes of one partner, newest first: who, when,
    what it was, what it became (RPT-010)."""
    member_ids = {str(pk) for pk in models.HierarchyMember.objects
                  .filter(partner=partner).values_list('pk', flat=True)}
    setup = hier_team.get_setup(partner)
    setup_id = str(setup.pk) if setup is not None else None
    rows = (models.AuditLog.objects
            .filter(action__startswith=HIER_ACTION_PREFIX)
            .select_related('actor').order_by('-timestamp', '-pk'))
    out = []
    for row in rows.iterator():
        kind = row.entity_type
        values = row.after_values or row.before_values or {}
        if kind == 'Partner':
            mine = row.entity_id == str(partner.pk)
        elif kind == 'HierarchyMember':
            mine = row.entity_id in member_ids
        elif kind == 'HierarchySetup':
            mine = row.entity_id == setup_id
        elif kind == 'SplitRule':
            mine = values.get('partner') == partner.name
        else:
            mine = False
        if not mine:
            continue
        out.append({
            'when': row.timestamp.isoformat(),
            'who': ((row.actor.get_full_name() or row.actor.username)
                    if row.actor_id else None),
            'action': row.action,
            'action_label': ACTION_LABELS.get(row.action, row.action),
            'entity': kind, 'entity_id': row.entity_id,
            'before': row.before_values, 'after': row.after_values,
        })
        if len(out) >= limit:
            break
    return out


ACTION_LABELS = {
    'hier_model_set': 'Split model set',
    'hier_member_added': 'Member added',
    'hier_member_edited': 'Member details changed',
    'hier_member_moved': 'Member moved',
    'hier_member_deactivated': 'Member switched off',
    'hier_team_uploaded': 'Team list uploaded',
    'hier_rule_drafted': 'Rule drafted',
    'hier_rule_edited': 'Rule edited',
    'hier_rule_submitted': 'Rule sent for approval',
    'hier_rule_approved': 'Rule approved',
    'hier_rule_rejected': 'Rule rejected',
    'hier_rule_discarded': 'Rule discarded',
    'hier_split_run': 'Split worked out',
    'hier_logins_made': 'Member logins made',
    'hier_login_password_reset': 'Member password replaced',
    'hier_login_switched': 'Member login switched on or off',
}


# ---------------------------------------------------------------- Excel

def _book(sheets):
    """sheets: [(title, headers, rows, money_columns)] -> xlsx bytes."""
    import openpyxl
    from openpyxl.styles import Font
    book = openpyxl.Workbook()
    book.remove(book.active)
    for title, headers, rows, money in sheets:
        sheet = book.create_sheet(title[:31])
        sheet.append(list(headers))
        for cell in sheet[1]:
            cell.font = Font(bold=True)
        for row in rows:
            sheet.append([_cell(v) for v in row])
        for pos, header in enumerate(headers, start=1):
            letter = openpyxl.utils.get_column_letter(pos)
            sheet.column_dimensions[letter].width = max(12, len(header) + 4)
            if pos - 1 in money:
                for cell in sheet[letter][1:]:
                    cell.number_format = '#,##0.00'
        sheet.freeze_panes = 'A2'
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()


def _cell(value):
    if isinstance(value, Decimal):
        return float(value)
    return value


def _dec(text):
    return None if text is None else Decimal(text)


def _cycle_name(cycle):
    return cycle.strftime('%Y-%m')


def splits_workbook(partner, cycle):
    """RPT-005: the policy-wise split, one sheet of policies and one of
    lines."""
    rows = hier_split.cycle_rows(partner, cycle)
    policies = [[
        r['policy_no'], r['insurer'], r['product_label'], r['issue_date'],
        _dec(r['net_premium']), _dec(r['base_amount']),
        r['seller_code'], r['seller']['name'] if r['seller'] else None,
        r['status_label'], r['hold_label'], r['hold_detail'],
        ('v%d from %s' % (r['rule']['version_no'], r['rule']['effective_from'])
         if r['rule'] else None),
        _dec(r['to_partner']), _dec(r['to_team'])] for r in rows]
    lines = []
    for r in rows:
        for ln in r['lines']:
            lines.append([
                r['policy_no'], r['status_label'], ln['level'],
                ln['member']['code'] if ln['member'] else 'PARTNER',
                ln['member']['name'] if ln['member'] else partner.name,
                ln['kind_label'], _dec(ln['share_pct']), _dec(ln['amount']),
                ln['cycle'][:7]])
    data = _book([
        ('Policies',
         ['Policy no', 'Insurer', 'Product', 'Issue date', 'Net premium',
          'Commission before GST and TDS', 'Seller code', 'Seller',
          'Split status', 'Hold reason', 'Hold detail', 'Rule',
          'Partner keeps', 'Team gets'], policies, {4, 5, 12, 13}),
        ('Lines',
         ['Policy no', 'Split status', 'Level', 'Code', 'Name', 'Line',
          'Share %', 'Amount', 'Counts in'], lines, {7}),
    ])
    return data, 'split-%s-%s.xlsx' % (_slug(partner), _cycle_name(cycle))


def statement_workbook(partner, cycle):
    """RPT-003 / RPT-008: what each member is owed for the cycle and what
    the partner keeps."""
    st = hier_split.partner_statement(partner, cycle)
    rows = [[r['member']['code'], r['member']['name'], r['level'],
             r['policies'], _dec(r['estimated']), _dec(r['final']),
             _dec(r['reversed']), _dec(r['total'])] for r in st['members']]
    keeps = st['partner_keeps']
    rows.append(['PARTNER', partner.name, 0, None, _dec(keeps['estimated']),
                 _dec(keeps['final']), _dec(keeps['reversed']),
                 _dec(keeps['total'])])
    data = _book([(
        'Statement',
        ['Code', 'Name', 'Level', 'Policies', 'Estimated', 'Final',
         'Reversed', 'Total'], rows, {4, 5, 6, 7})])
    return data, 'team-statement-%s-%s.xlsx' % (_slug(partner),
                                               _cycle_name(cycle))


def member_statement_workbook(member, cycle=None, scope='own'):
    """RPT-004: one member's lines, or their team's."""
    st = hier_split.member_statement(member, cycle=cycle, scope=scope)
    rows = [[r['cycle'][:7], r['policy_no'], r['insurer'],
             r['product_label'], r['issue_date'], _dec(r['net_premium']),
             r['member']['code'], r['member']['name'], r['member_level'],
             _dec(r['share_pct']), _dec(r['amount']), r['state_label']]
            for r in st['rows']]
    data = _book([(
        'My statement' if scope == 'own' else 'My team',
        ['Cycle', 'Policy no', 'Insurer', 'Product', 'Issue date',
         'Net premium', 'Code', 'Name', 'Level', 'Share %', 'Amount',
         'Status'], rows, {5, 10})])
    tag = _cycle_name(cycle) if cycle is not None else 'all'
    return data, '%s-%s-%s.xlsx' % (
        'statement' if scope == 'own' else 'team',
        '-'.join(member.code_key.lower().split()), tag)


def team_workbook(partner, day=None):
    """The team as it stands, in the same columns an upload reads - so the
    download can be corrected and uploaded back."""
    rows = [[r['code'], r['name'], r['parent_code'], r['level'],
             r['designation'], r['email'], r['mobile'],
             'Active' if r['active'] else 'Switched off', r['since']]
            for r in hier_team.team_rows(partner, day)]
    data = _book([(
        'Team', list(hier_team.TEMPLATE_HEADERS) + ['Status', 'Since'],
        rows, set())])
    return data, 'team-%s.xlsx' % _slug(partner)


def history_workbook(partner):
    """RPT-010: the setup change history."""
    import json
    rows = [[h['when'][:19].replace('T', ' '), h['who'], h['action_label'],
             json.dumps(h['before'], sort_keys=True) if h['before'] else None,
             json.dumps(h['after'], sort_keys=True) if h['after'] else None]
            for h in history(partner, limit=5000)]
    data = _book([('Changes', ['When', 'Who', 'What', 'Before', 'After'],
                   rows, set())])
    return data, 'team-changes-%s.xlsx' % _slug(partner)


def _slug(partner):
    text = (partner.partner_code or partner.name or 'partner').lower()
    return ''.join(c if c.isalnum() else '-' for c in text).strip('-')[:40]
