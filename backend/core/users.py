"""U-7 (omnibus): Users & Roles services (spec screen 12, M9 - Admin only).

Two read surfaces + two audited writes behind the /users screen:

  * list_rows()          - the platform user directory (role + status).
  * permission_matrix()  - a READ-ONLY capability x role grid DERIVED from the
                           single-source role gates. It NEVER redeclares a
                           policy: every cell is computed by calling the real
                           imported gate (approvals.can_act / the *_ROLES sets),
                           so if a gate changes, the matrix tracks it. This is
                           the whole point of the screen - it shows, truthfully,
                           what each role can do, straight from the enforcement
                           points.
  * set_active()         - activate / deactivate a user (audited).
  * set_role()           - reassign a user's role (audited).

Money-neutral: this module rates nothing, pays nothing, and does NOT import
engine.py (seam (a) untouched). All writes land on the dev/synthetic User rows
this sprint (seam (c) - no real commission data). Nothing is sent (seam (b)).

The gate + guards live HERE as the single source the HTTP views marshal; the
frontend nav item + route guard MIRROR the gate (a stale UI can never reach a
gated screen because the server re-enforces on every request).

Guardrails (NO SILENT WRONG ADMIN LOCKOUT - a violation is a LOUD ValueError ->
400, never a silent accept):
  * an admin may not deactivate or change the role of THEIR OWN account (a
    self-lockout mid-session; another admin manages them);
  * the LAST active admin may not be deactivated or demoted (that would leave
    the platform with no one who can administer users / act as ADMIN).
Deactivation is effective immediately: Django's ModelBackend.get_user filters
inactive users, so a deactivated user's existing session drops to anonymous on
its next request.
"""
from django.db import transaction

from core import batch_retire
from core import hier_split, hier_team
from core import volume_slabs
from core import hold_confirm
from core import hold_release
from core import (approvals, audit, calc_runs, config_service,
                  document_config, grid_month_load, grids, ingestion,
                  insurers, invoices, template_edits,
                  ledger, models, partners, permissions, portal, recon,
                  recon_config, vendor_sync,
                  recoveries)


# --- single-source role gate (server-enforced; the UI mirrors it) ----------
# Administering users (viewing the directory + the matrix, activating/
# deactivating, reassigning roles) is the most privileged config action - it
# can grant another account money-moving authority - so it is ADMIN only. A
# wrong role is a LOUD 403 BEFORE any row is read or written. Single source; the
# frontend nav visibility + route guard MIRROR this, the server re-enforces.
USER_ADMIN_ROLES = (models.Role.ADMIN,)


def can_admin_users(user):
    """True if `user` may administer users (Admin only)."""
    return bool(getattr(user, 'is_authenticated', False)
                and getattr(user, 'role', None) in USER_ADMIN_ROLES)


# --- the permissions matrix: DERIVED from the real gates, never redeclared ---
# Each capability's `allow` is computed by calling the imported gate for a role,
# so the matrix is a faithful mirror of the enforcement points:
#   - set-based gates (the *_ROLES tuples) -> membership test (ADMIN is an
#     explicit member of each, so this is exact);
#   - approvals -> approvals.can_act(role, step), which special-cases ADMIN as
#     universal (ADMIN is NOT in STEP_ROLE_POLICY's per-step sets), so a plain
#     membership test would be WRONG here - the function is the single source.
# A capability is (group, key, label, note, predicate role->bool).

def _acts_any_step(role):
    """True if `role` may act at ANY approval step (owns the money-override EDIT
    at a record's current step - approvals.can_act is the gate)."""
    return any(approvals.can_act(role, step) for step in models.APPROVAL_CHAIN)


def _capabilities():
    """The ordered capability rows the matrix renders. Every predicate calls an
    IMPORTED gate - nothing here restates a policy (FULL-CHAIN single source)."""
    caps = []

    # Approvals - per chain step (ADMIN universal via can_act; not a set test).
    for step in models.APPROVAL_CHAIN:
        caps.append((
            'Approvals', 'approvals_%s' % step.lower(),
            'Act at %s' % models.ApprovalStep(step).label,
            'Approve / reject / send back a record at this chain step '
            '(STEP_ROLE_POLICY via approvals.can_act).',
            (lambda role, s=step: approvals.can_act(role, s))))
    caps.append((
        'Approvals', 'approvals_money_edit', 'Money-override edit (maker-checker)',
        'Correct a blessed figure during sign-off, at any step the role owns '
        '(the audited EDIT decision - approvals.can_act at the record step).',
        _acts_any_step))

    # Business Closure (the front door: staging + promoting a cycle's rows;
    # re-validate rides the SAME gate - it changes what is about to become
    # Policy rows).
    caps.append((
        'Business Closure', 'closure_write',
        'Upload / consolidate / re-validate a closure batch',
        'Stage a cycle workbook, re-run name resolution over its staged '
        'rows, and promote its valid rows to the Policy records money is '
        'later computed on (ingestion.CLOSURE_ROLES).',
        (lambda role: role in ingestion.CLOSURE_ROLES)))
    caps.append((
        'Business Closure', 'closure_withdraw',
        'Withdraw an upload',
        'Remove an upload - the batch, its staged rows, the policies it '
        'created and their calculated payouts - while no person has acted '
        'on them and no statement upload has checked them; the audit '
        'record keeps every policy number and the reason '
        '(batch_retire.RETIRE_ROLES; the person who uploaded it may also '
        'withdraw their own).',
        (lambda role: role in batch_retire.RETIRE_ROLES)))
    caps.append((
        'Business Closure', 'closure_confirm_distinct',
        'Confirm a policy listed again is a different policy',
        'On a staged row held because its number is already in Concord: '
        "record finance's word that the two are different policies, so the "
        'row loads and is priced; the reason is kept on the earlier policy '
        'and on the audit record (ingestion.DISTINCT_ROLES).',
        (lambda role: role in ingestion.DISTINCT_ROLES)))

    # Reconciliation.
    caps.append((
        'Reconciliation', 'mis_upload', 'Import an insurer MIS',
        'Stage an insurer MIS and reconcile it against the cycle - it cannot '
        'mint a figure but it CAN put records on hold and stop a payout '
        '(recon.MIS_UPLOAD_ROLES).',
        (lambda role: role in recon.MIS_UPLOAD_ROLES)))
    caps.append((
        'Reconciliation', 'recon_release', 'Release a payout hold',
        'Release a held record for payout past a reconciliation discrepancy '
        '(recon.RELEASE_ROLES).',
        (lambda role: role in recon.RELEASE_ROLES)))
    caps.append((
        'Reconciliation', 'recon_mapping_edit', 'Edit insurer MIS column mappings',
        'Create / edit the per-insurer column mappings an import reads '
        '(recon.MAPPING_EDIT_ROLES).',
        (lambda role: role in recon.MAPPING_EDIT_ROLES)))

    # HOLD-CONFIRM-1: the two holds finance clears by stating a fact (a nil
    # on a zero premium; an OD amount above the net premium as the base).
    caps.append((
        'Master Payout', 'payout_confirm_hold',
        'Confirm a nil or an OD base on a held policy',
        'On a policy held for a zero premium or for an OD amount above its '
        "net premium: record finance's word that nothing is due, or that it "
        'pays on that OD, with a reason. The next calculation run prices it '
        '(hold_confirm.CONFIRM_ROLES).',
        (lambda role: role in hold_confirm.CONFIRM_ROLES)))

    # REL-1: the renewal 50% hold's release. Everyone signed in reads the
    # Renewal holds screen; only the Finance tier releases.
    caps.append((
        'Renewal holds', 'renewal_hold_release',
        'Release a held renewal payout',
        'When a partner meets the 30% fresh-business test over the quarter '
        'or the year so far: release its held half, with a note. It becomes '
        "a line on the partner's next payout "
        '(hold_release.RELEASE_ROLES).',
        (lambda role: role in hold_release.RELEASE_ROLES)))

    # Recoveries (GAP-S5a R1 / D-61): a cancellation is recorded by the
    # closure write tier - the person holding the statement or the sheet -
    # and settled outside a payout by the Finance tier. Both sets imported.
    caps.append((
        'Recoveries', 'recovery_record', 'Record a policy cancellation',
        'Record that a policy was cancelled (source stated). Holds an unpaid '
        'record out of every payout; opens a recovery of the paid figures '
        'otherwise (recoveries.RECOVERY_RECORD_ROLES).',
        (lambda role: role in recoveries.RECOVERY_RECORD_ROLES)))
    caps.append((
        'Recoveries', 'recovery_settle', 'Settle / write off a recovery',
        'Record that an open recovery was paid back outside a payout (with a '
        'reference), or write it off with a reason '
        '(recoveries.RECOVERY_SETTLE_ROLES).',
        (lambda role: role in recoveries.RECOVERY_SETTLE_ROLES)))

    # Calculation config.
    caps.append((
        'Calculation Config', 'config_edit', 'Append a calc-config version',
        'Add a new effective-dated GST / TDS value the engine reads '
        '(config_service.CONFIG_EDIT_ROLES).',
        (lambda role: role in config_service.CONFIG_EDIT_ROLES)))

    # Reconciliation thresholds + document presentation config (OPERABILITY-1
    # slice A, s107 follow-on 20): the two config stores whose audited
    # services had NO write surface above them until then.
    caps.append((
        'Calculation Config', 'recon_config_edit',
        'Append a reconciliation threshold version',
        'Set the premium-match tolerance / hold-aging SLA reconciliation '
        'applies (recon_config.RECON_CONFIG_EDIT_ROLES; append-only, audited; '
        'never recomputes a payout).',
        (lambda role: role in recon_config.RECON_CONFIG_EDIT_ROLES)))
    caps.append((
        'Volume Slabs', 'volume_config_edit',
        'Set a volume slab setting',
        'Set a slab floor or a qualifying share the commitment slab grids '
        'are read with (volume_slabs.VOLUME_CONFIG_EDIT_ROLES; append-only, '
        'audited).',
        (lambda role: role in volume_slabs.VOLUME_CONFIG_EDIT_ROLES)))
    caps.append((
        'Calculation Config', 'document_config_edit',
        'Append a document-config version',
        'Set what outbound documents PRINT - the raising entity, its GST '
        'state, the SAC, payment terms (document_config.'
        'DOCUMENT_CONFIG_EDIT_ROLES; append-only, audited).',
        (lambda role: role in document_config.DOCUMENT_CONFIG_EDIT_ROLES)))

    # Rate grids (a money-steering config write, peer to calc config).
    caps.append((
        'Rate Grids', 'grid_upload', 'Upload / version a rate grid',
        'Upload a referral-rate grid the engine resolves on the money path '
        '(grids.GRID_UPLOAD_ROLES; archive-and-supersede, audited).',
        (lambda role: role in grids.GRID_UPLOAD_ROLES)))
    # OPERABILITY-1 slice C: the month load as a staged surface. Two gates,
    # PROPOSAL RBAC: Operations uploads / loads, Finance activates.
    caps.append((
        'Rate Grids', 'grid_load_stage',
        'Stage, DRAFT-load or abandon a month load',
        "Upload a month's rate book against a declared shape and lint it, "
        'load it as DRAFT versions, or abandon it - nothing prices until '
        'activation (grid_month_load.GRID_LOAD_STAGE_ROLES).',
        (lambda role: role in grid_month_load.GRID_LOAD_STAGE_ROLES)))
    caps.append((
        'Rate Grids', 'grid_load_activate', 'Activate a drafted month load',
        'Turn a reviewed DRAFT month load ACTIVE - the act that changes what '
        'the engine prices from; motor needs its second explicit key '
        '(grid_month_load.GRID_LOAD_ACTIVATE_ROLES).',
        (lambda role: role in grid_month_load.GRID_LOAD_ACTIVATE_ROLES)))
    # OPERABILITY-1 slice D: the inbound column layout as a reviewed act.
    # Propose is the operational-write tier; applying steers what the engine
    # prices from, so it sits with calc config (Finance/Admin).
    caps.append((
        'Business Closure', 'template_propose',
        'Propose a source-template change',
        'Stage a new or edited inbound column layout with its diff, linted '
        'against a real file - nothing is written to the template until it '
        'is applied (template_edits.TEMPLATE_PROPOSE_ROLES).',
        (lambda role: role in template_edits.TEMPLATE_PROPOSE_ROLES)))
    caps.append((
        'Business Closure', 'template_apply', 'Apply a template proposal',
        'Write a reviewed layout to the template row - a column map decides '
        'which figure the engine prices from, and a silent re-point '
        'mis-prices a whole book (template_edits.TEMPLATE_APPLY_ROLES).',
        (lambda role: role in template_edits.TEMPLATE_APPLY_ROLES)))

    # Partners.
    caps.append((
        'Partners', 'partner_create', 'Create a partner',
        'Onboard a canonical partner - the three money fields '
        '(partner_type / gst_registered / tds_basis) are mandatory, never '
        'defaulted or inferred (partners.PARTNER_EDIT_ROLES; '
        'vendor_sync.REQUIRED_FOR_CREATE).',
        (lambda role: role in partners.PARTNER_EDIT_ROLES)))
    caps.append((
        'Partners', 'partner_commercials_edit',
        'Correct a partner\'s commercial fields',
        'Correct partner_type / gst_registered / tds_basis / state_code / '
        'gstin on an EXISTING partner (partners.update_partner_commercials; '
        'PARTNER_EDIT_ROLES). Audited before -> after; a money-steering '
        'change warns that already-computed records were not re-derived.',
        (lambda role: role in partners.PARTNER_EDIT_ROLES)))
    caps.append((
        'Partners', 'partner_alias_edit', 'Add / remove partner aliases',
        'Maintain the raw-spelling -> canonical-partner mappings '
        '(partners.PARTNER_EDIT_ROLES).',
        (lambda role: role in partners.PARTNER_EDIT_ROLES)))
    caps.append((
        'Partners', 'partner_slab_assign', 'Assign a partner rate slab',
        'Steer which grid slab a partner reads '
        '(partners.SLAB_ASSIGN_ROLES).',
        (lambda role: role in partners.SLAB_ASSIGN_ROLES)))

    # Insurers (master onboarding: create + alias-map an insurer).
    caps.append((
        'Insurers', 'insurer_edit', 'Add an insurer / map an alias',
        'Create a canonical insurer or map a raw spelling to an existing '
        'one (insurers.INSURER_EDIT_ROLES; audited - a picker never '
        'auto-creates, an unknown spelling is HELD).',
        (lambda role: role in insurers.INSURER_EDIT_ROLES)))

    # Master Payout - the calculation run (RUN-SITE s64).
    caps.append((
        'Master Payout', 'calc_run', 'Run the commission calculation',
        'Compute the cycle\'s commission records with the blessed engine '
        '(calc_runs.CALC_RUN_ROLES); approved, in-chain, batched and '
        'verified-reconciled records are never touched.',
        (lambda role: role in calc_runs.CALC_RUN_ROLES)))

    # Payout invoices.
    caps.append((
        'Payout Invoices', 'invoice_generate',
        'Generate / stage a partner payout',
        'Build a partner payout MIS + tax invoice and stage it for send '
        '(invoices.INVOICE_GENERATE_ROLES; STAGED only, no dispatch - seam b).',
        (lambda role: role in invoices.INVOICE_GENERATE_ROLES)))

    # Vendor sync (DR-3; import gate s87, AUD-E3-002).
    caps.append((
        'Vendor Sync', 'vendor_import', 'Stage a vendor payload for review',
        'Import a vendor payload into the staging queue (classified against '
        'the master, which is untouched until a separate commit) '
        '(vendor_sync.VENDOR_IMPORT_ROLES).',
        (lambda role: role in vendor_sync.VENDOR_IMPORT_ROLES)))
    caps.append((
        'Vendor Sync', 'vendor_commit', 'Commit a vendor sync batch',
        'Apply a reviewed vendor payload to the canonical Partner master - '
        'create / code-fill / alias only; conflicts are never applied '
        '(vendor_sync.VENDOR_COMMIT_ROLES).',
        (lambda role: role in vendor_sync.VENDOR_COMMIT_ROLES)))

    # Payment ledger (E5).
    caps.append((
        'Payment Ledger', 'ledger_edit', 'Record a payment / TDS / GST fact',
        'Record a payment, a TDS deposit, or a GST deposit against a partner '
        'payout batch (ledger.LEDGER_EDIT_ROLES) - records a fact, executes '
        'no payment (seam b).',
        (lambda role: role in ledger.LEDGER_EDIT_ROLES)))

    # Audit log.
    caps.append((
        'Audit Log', 'audit_view', 'View the audit log',
        'Read the append-only compliance trail (audit.VIEW_ROLES).',
        (lambda role: role in audit.VIEW_ROLES)))

    # Partner portal (PARTNER-PORTAL-1): the fence, stated on the matrix.
    caps.append((
        'Partner Portal', 'portal_access', 'Sign in to the partner portal',
        'A PARTNER login sees ONLY its own linked partner\'s data on '
        '/portal (core.permissions.PORTAL_ROLES) and is refused on every '
        'internal surface by the project default '
        '(core.permissions.InternalSurface).',
        (lambda role: role == models.Role.PARTNER)))
    caps.append((
        'Partner Portal', 'ticket_resolve', 'Answer partner requests',
        'Answer a partner\'s adjustment request in words (the partner '
        'reads it verbatim); money, if owed, rides the AdjustmentEntry '
        'chain (portal.TICKET_RESOLVE_ROLES).',
        (lambda role: role in portal.TICKET_RESOLVE_ROLES)))

    # HIER-1: a partner's own team and the split of its commission.
    caps.append((
        'Team Split', 'hier_edit', 'Set up a team and its split rules',
        'Add, move and switch off members, upload the team list, write and '
        'submit split rules (hier_team.HIER_EDIT_ROLES). A PARTNER login '
        'does the same for its OWN team only.',
        (lambda role: role in hier_team.HIER_EDIT_ROLES)))
    caps.append((
        'Team Split', 'hier_admin',
        'Assign the model, approve rules, make member logins',
        'Assign a partner its split model, approve or reject a submitted '
        'rule (never one you wrote), and make team-member logins '
        '(hier_team.HIER_ADMIN_ROLES).',
        (lambda role: role in hier_team.HIER_ADMIN_ROLES)))
    caps.append((
        'Team Split', 'hier_run', 'Work out a cycle split',
        'Split a partner\'s priced records down its team for a cycle '
        '(hier_split.SPLIT_RUN_ROLES). Reads stored records; prices and '
        'pays nothing.',
        (lambda role: role in hier_split.SPLIT_RUN_ROLES)))
    caps.append((
        'Team Split', 'member_access', 'Sign in as a team member',
        'A MEMBER login sees ONLY its own split lines and the lines of the '
        'people under it (core.permissions.MemberSurface), and is refused '
        'everywhere else.',
        (lambda role: role == models.Role.MEMBER)))

    # Users & roles (this module's own gate).
    caps.append((
        'Users & Roles', 'user_admin', 'Administer users & roles',
        'View this screen, activate / deactivate, and reassign roles '
        '(users.USER_ADMIN_ROLES).',
        (lambda role: role in USER_ADMIN_ROLES)))

    return caps


def permission_matrix():
    """The READ-ONLY capability x role matrix, grouped, every cell derived from
    the imported gate for that role (never a restated policy). `roles` is the
    column order (models.Role); `default_note` documents the ungated read
    surfaces (dashboards / payout / directory reads) that any signed-in role
    sees under the IsAuthenticated project default - there is no role SET for
    those (the ABSENCE of a gate), so they are stated as the default, not
    implied to be gated."""
    roles = [r for r, _label in models.Role.choices]
    grouped = {}
    order = []
    for group, key, label, note, predicate in _capabilities():
        if group not in grouped:
            grouped[group] = []
            order.append(group)
        grouped[group].append({
            'key': key,
            'label': label,
            'note': note,
            'allow': {role: bool(predicate(role)) for role in roles},
        })
    return {
        'roles': [{'value': r, 'label': label} for r, label in models.Role.choices],
        'groups': [{'group': g, 'capabilities': grouped[g]} for g in order],
        'default_note': (
            'Every signed-in STAFF role may VIEW the operational screens '
            '(Dashboard, Master Payout, Business Closure, Reconciliation, '
            'Partners, Rate Grids, Calculation Config) read-only - these '
            'carry no role gate beyond the project default '
            '(core.permissions.InternalSurface), which also refuses every '
            'PARTNER-portal login on all of them. The rows above are the '
            'gated WRITE / restricted-view capabilities.'),
    }


# --- the directory rows ----------------------------------------------------

def _row(user, current_user):
    return {
        'id': user.pk,
        'username': user.username,
        'name': user.get_full_name() or user.username,
        'email': user.email,
        'role': user.role,
        'role_label': user.get_role_display(),
        'is_active': user.is_active,
        'is_superuser': user.is_superuser,
        'partner_id': user.partner_id,
        'partner_name': user.partner.name if user.partner_id else None,
        'member_code': user.member.code if user.member_id else None,
        'is_self': current_user is not None and user.pk == current_user.pk,
        'last_login': user.last_login.isoformat() if user.last_login else None,
        'date_joined': user.date_joined.isoformat() if user.date_joined else None,
    }


def list_rows(current_user):
    """The platform user directory: active users first, then alphabetical. Marks
    the requesting user (is_self) so the UI can disable the self-lockout actions
    the server also refuses."""
    users = (models.User.objects.select_related('partner')
             .order_by('-is_active', 'username'))
    return [_row(u, current_user) for u in users]


# --- writes: audited, guarded ----------------------------------------------

def _active_admin_count(exclude_pk=None):
    """How many ACTIVE admins exist (optionally excluding one pk). The
    last-admin guard reads this - only ACTIVE admins count as administrative
    capability (an inactive admin cannot log in)."""
    qs = models.User.objects.filter(role=models.Role.ADMIN, is_active=True)
    if exclude_pk is not None:
        qs = qs.exclude(pk=exclude_pk)
    return qs.count()


def _lock_active_admins():
    """Row-lock the active-admin set for the rest of the transaction so two
    CONCURRENT last-admin-affecting writes (e.g. admin A deactivates B while B
    deactivates A) cannot both read count==1 and commit - which would drive the
    active-admin count to zero, the exact full-lockout the guard prevents
    (TOCTOU / write-skew). Ordered by pk for a deterministic lock order (no
    deadlock). A real row lock on PostgreSQL (staging/prod); a silent no-op on
    SQLite (local dev), where writes serialise at the database level anyway."""
    list(models.User.objects.select_for_update()
         .filter(role=models.Role.ADMIN, is_active=True).order_by('pk'))


@transaction.atomic
def set_active(target, make_active, actor=None):
    """Activate / deactivate `target`, audited. LOUD ValueError (-> 400) on a
    guard violation; a no-op (already in the requested state) returns without a
    write or an audit row. Guards: no self-deactivate; the last active admin may
    not be deactivated."""
    make_active = bool(make_active)
    if target.is_active == make_active:
        return target  # no change - do not write a noise audit row

    if not make_active:
        if actor is not None and target.pk == actor.pk:
            raise ValueError(
                'You cannot deactivate your own account - ask another admin. '
                '(Deactivating yourself would end your session immediately.)')
        if target.role == models.Role.ADMIN:
            _lock_active_admins()
            if _active_admin_count(exclude_pk=target.pk) == 0:
                raise ValueError(
                    'This is the last active admin - deactivating it would '
                    'leave the platform with no administrator. Assign another '
                    'admin first.')

    before = target.is_active
    target.is_active = make_active
    target.save(update_fields=['is_active'])
    # before/after carry the SAME key set (role is context, unchanged here) so a
    # generic before->after diff renders ONLY the is_active change - an
    # asymmetric key would show a spurious 'role: (none) -> X' on every toggle.
    models.AuditLog.objects.create(
        actor=actor,
        action='user_activated' if make_active else 'user_deactivated',
        entity_type='User', entity_id=str(target.pk),
        before_values={'username': target.username, 'role': target.role,
                       'is_active': before},
        after_values={'username': target.username, 'role': target.role,
                      'is_active': make_active})
    return target


@transaction.atomic
def set_role(target, new_role, actor=None):
    """Reassign `target`'s role, audited. LOUD ValueError (-> 400) on an unknown
    role or a guard violation; a no-op (role unchanged) returns without a write.
    Guards: no self role-change; the last active admin may not be demoted."""
    # str-coerce first: a non-string role (e.g. a JSON number/list) must fail as
    # a LOUD ValueError -> 400, never an uncaught AttributeError -> 500.
    new_role = str(new_role or '').strip()
    if new_role not in models.Role.values:
        raise ValueError('Unknown role %r - expected one of: %s.'
                         % (new_role, ', '.join(models.Role.values)))
    if target.role == new_role:
        return target  # no change - no audit row

    if actor is not None and target.pk == actor.pk:
        raise ValueError(
            'You cannot change your own role - ask another admin. (This '
            'prevents accidentally revoking your own access mid-session.)')
    # PARTNER-PORTAL-1: a partner-LINKED account may only ever be PARTNER.
    # Unlink it first - the belt (core.permissions) would refuse it on
    # internal surfaces anyway, but the directory must not show an outside
    # login wearing a staff role even for a moment.
    if (new_role == models.Role.MEMBER
            or target.role == models.Role.MEMBER
            or getattr(target, 'member_id', None) is not None):
        raise ValueError(
            "A team member's login is made from the partner's team list "
            "(Hierarchy > Logins) and keeps that role. Deactivate it "
            "instead of changing its role.")
    if target.partner_id is not None and new_role != models.Role.PARTNER:
        raise ValueError(
            'This account is linked to partner %r - a linked login is a '
            'PORTAL account and can hold no staff role. Unlink the partner '
            'first.' % target.partner.name)
    if (target.role == models.Role.ADMIN and new_role != models.Role.ADMIN
            and target.is_active):
        _lock_active_admins()
        if _active_admin_count(exclude_pk=target.pk) == 0:
            raise ValueError(
                'This is the last active admin - changing its role would leave '
                'the platform with no administrator. Promote another admin '
                'first.')

    before = target.role
    target.role = new_role
    target.save(update_fields=['role'])
    models.AuditLog.objects.create(
        actor=actor, action='user_role_changed',
        entity_type='User', entity_id=str(target.pk),
        before_values={'username': target.username, 'role': before,
                       'role_label': models.Role(before).label},
        after_values={'username': target.username, 'role': new_role,
                      'role_label': models.Role(new_role).label})
    return target


@transaction.atomic
def set_partner_link(target, partner_id, actor=None):
    """PARTNER-PORTAL-1: link `target` (a PARTNER-role login) to its
    Partner, or unlink it (partner_id None). Audited. LOUD ValueError on a
    guard violation: only a PARTNER-role account may carry a link, and the
    partner must exist. Unlinking leaves a portal login that can reach
    nothing (PortalSurface refuses an unlinked account) - the way station
    while its role is reassigned or the account deactivated."""
    if (target.role == models.Role.MEMBER
            or getattr(target, 'member_id', None) is not None):
        raise ValueError(
            "A team member's login belongs to its partner's team and "
            "cannot be re-linked. Deactivate it instead.")
    if partner_id is None:
        if target.partner_id is None:
            return target                       # no change - no audit row
        before_name = target.partner.name
        target.partner = None
        target.save(update_fields=['partner'])
        models.AuditLog.objects.create(
            actor=actor, action='user_partner_unlinked',
            entity_type='User', entity_id=str(target.pk),
            before_values={'username': target.username,
                           'partner': before_name},
            after_values={'username': target.username, 'partner': None})
        return target
    if target.role != models.Role.PARTNER:
        raise ValueError(
            'Only a PARTNER-role account may be linked to a partner - set '
            'the role to Partner first (a linked login is a portal login).')
    partner = models.Partner.objects.filter(pk=partner_id).first()
    if partner is None:
        raise ValueError('No such partner (id %r).' % partner_id)
    if target.partner_id == partner.pk:
        return target                           # no change - no audit row
    before_name = target.partner.name if target.partner_id else None
    target.partner = partner
    target.save(update_fields=['partner'])
    models.AuditLog.objects.create(
        actor=actor, action='user_partner_linked',
        entity_type='User', entity_id=str(target.pk),
        before_values={'username': target.username, 'partner': before_name},
        after_values={'username': target.username, 'partner': partner.name})
    return target
